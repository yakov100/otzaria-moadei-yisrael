# -*- coding: utf-8 -*-
"""איחוד המועמדים לסיווג: כל יחידת סעיף בספרייה שיש בה סימן כלשהו למועד, עם
המאפיינים שלה ופס ההחלטה שלה.

    python _dev/topicgraph/candidates.py [--only chanuka,purim] [--out _dev/candidates.json]

קלט: `library-scan.json` (סריקה לפי יחידות), `topics-raw.json` (הגרף והפרופילים,
build-topics.py --verdicts '' — בלי שכבת הפסקים, אחרת הפסקים היו הופכים לראיות גרף), `profiles.json` (build-topics.py --dump-profiles), הספרייה
(קריאה בלבד) והאונטולוגיה. פלט: `candidates.json` (עם כותרות בעברית — לא מודפס)
ו-`candidates-report.txt` (מספרים ומזהים בלבד).

מועמד הוא יחידה שאחד מאלה נכון לגביה: ≥ MIN_HITS אזכורי מועד ו-1,500–80,000
תווים; אזכור מועד בכותרת שלה או של אב; מקור גרף/פרופיל ב-topics-out (גם
מתחת לסף התצוגה); או ספר שכולו על מועד (בכותר). ספרים צמודים נרשמים לספירה
בלבד.

פסי ההחלטה (ערכי פתיחה, מכוילים מול סט הזהב):
  out:attached  ספר צמוד / על הסדר — לא דיון (מדיניות)
  out:huge      יחידה של יותר מ-80 אלף תווים (ספר, חלק)
  out:tiny      פחות מ-500 תווים גם אחרי טיפוס
  out:passing   אזכור אגב: בלי גרף, בלי כותרת, דליל ומעורב
  in:graph      הגרף בטוח: ציון גבוה, כמה הפניות, עניין יחיד במועד, בלי יריב
  in:profile    הפרופיל בטוח: דמיון גבוה ויתרון ברור על השני
  llm           כל השאר — לסיווג בסוכני משנה (classify/)
  llm:capped    מעבר לתקרה לספר ולמועד — לא נשלח בסבב הזה

שערי הטקסט (יום טוב, חול המועד, תעניות) אינם נבדקים כאן: הם דורשים קריאת
הטקסט, ונבדקים בחילוץ לסיווג (classify/extract.py), שקורא אותו ממילא.
"""

import argparse
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # _dev
sys.path.insert(0, HERE)
from topicgraph import layers, ontology, profiles, sections, selection  # noqa: E402
from topicgraph.kin import family  # noqa: E402
from topicgraph.library import connect  # noqa: E402
import devload  # noqa: E402
import moed_terms as mt  # noqa: E402

MIN_HITS = 6            # אזכורים ביחידה כדי להיות מועמד מכוח הטקסט בלבד
MIN_HITS_DRUSH = 3      # בספרי דרוש: פחות. בזהב 12 מ-33 לא-מועמדים עם 2–5 אזכורים היו על
                        # המועד, 7 מהם דרוש — פסקה חסידית מזכירה את החג פעמיים ודנה בו.
MIN_CHARS, MAX_CHARS = 1500, 80000
TINY = 500              # פחות מזה גם אחרי טיפוס — אין מה לסווג
PASSING_DENS = 0.8      # אזכורים לאלף תווים
PASSING_SHARE = 0.5     # חלק המועד השולט (עם משפחתו) מכלל האזכורים
PASSING_HITS = 10
GRAPH_SCORE = 0.7
GRAPH_REFS = 2
GRAPH_RIVAL = 1.3       # rival_same מעל פי כך מ-sim → העניין לא בטוח
PROFILE_SIM = 0.25
PROFILE_LEAD = 1.5
MOED_SHARE = 0.25       # מועד עם חלק כזה מהאזכורים נכנס לרשימת המועדים של היחידה
CAP_PER_TOPIC = 2       # תקרה לספר ולמועד: פעמיים מספר העניינים במשפחה
MIN_WORDS = 80          # מילים לפרופיל
MAX_LINES = 600
BATCH = 25


def dominant(counts, kin):
    """(המועד שמשפחתו מחזיקה הכי הרבה אזכורים, חלקה מכלל האזכורים)."""
    total = sum(counts.values())
    if not total:
        return None, 0.0

    def fam(m):
        return sum(counts.get(x, 0) for x in family(m, kin))
    best = max(counts, key=lambda m: (fam(m), counts[m]))
    return best, round(fam(best) / total, 3)


def band_of(u, kin, moed_of):
    """(פס, עניין) — העניין רק ל-in:*."""
    if not u['free'] or u['seder']:
        return 'out:attached', ''
    if u['chars'] > MAX_CHARS:
        return 'out:huge', ''
    if u['chars'] < TINY:
        return 'out:tiny', ''
    total = sum(u['counts'].values())
    heads = bool(u['head_counts'] or u['path_counts'])
    g = u['graph'][0] if u['graph'] else None
    if (not g and not heads and not u['title_moed'] and u['dens'] < PASSING_DENS
            and u['share'] < PASSING_SHARE and total < PASSING_HITS):
        return 'out:passing', ''
    if g:
        moed = moed_of[g['topic']]
        same = {x['topic'] for x in u['graph'] if moed_of[x['topic']] == moed}
        dom = u['dominant']
        dom_ok = dom is None or moed in family(dom, kin) or dom in family(moed, kin)
        if (g['score'] >= GRAPH_SCORE and g.get('refs', 1) >= GRAPH_REFS and len(same) == 1
                and dom_ok and not g.get('ambiguous')
                and g.get('rival_same', 0.0) <= GRAPH_RIVAL * max(g.get('sim', 0.0), 0.01)):
            return 'in:graph', g['topic']
    if u['prof']:
        t1, s1 = u['prof'][0]
        s2 = u['prof'][1][1] if len(u['prof']) > 1 else 0.0
        if s1 >= PROFILE_SIM and s1 >= PROFILE_LEAD * s2 and (not g or moed_of[g['topic']] == moed_of[t1]):
            return 'in:profile', t1
    return 'llm', ''


def batch_moed(u, moed_of):
    """המועד שהיחידה מסווגת באצווה שלו: השולט בטקסט, ואם אין — הראשון ברשימת
    המועדים, ואם אין — מועד העניין שהגרף הציע."""
    if u.get('dominant'):
        return u['dominant']
    if u.get('moeds'):
        return u['moeds'][0]
    if u.get('graph'):
        return moed_of[u['graph'][0]['topic']]
    return None


def moeds_for(u, moed_of):
    """המועדים שהיחידה עשויה להיות שלהם, לפי סדר חשיבות."""
    total = sum(u['counts'].values())
    out = []
    for m, n in sorted(u['counts'].items(), key=lambda kv: -kv[1]):
        if total and n / total >= MOED_SHARE:
            out.append(m)
    for m in list(u['head_counts']) + list(u['path_counts']):
        if m not in out:
            out.append(m)
    for x in u['graph']:
        if moed_of[x['topic']] not in out:
            out.append(moed_of[x['topic']])
    if u['title_moed'] and u['title_moed'] not in out:
        out.append(u['title_moed'])
    return out


def graph_sources(out):
    """מקורות הגרף והפרופילים לכל יחידה, וכותרות מקור הדין (על הסדר) לכל עניין.
    מקור שנולד מפסק (origin llm) אינו ראיה: הפסק לא יעיד על עצמו."""
    graph_of, seder_heads = {}, {}
    for t in out['topics']:
        for s in t['sources']:
            if s['kind'] == 'makor':
                if s.get('head'):
                    seder_heads.setdefault(t['id'], set()).add(s['head'])
                continue
            if s['kind'] != 'free' or not s.get('toc') or s.get('origin') == 'llm':
                continue
            graph_of.setdefault((s['bookId'], s['toc']), []).append({
                'topic': t['id'], 'score': s['score'], 'refs': s.get('refs', 1), 'via': s['via'],
                'sim': s.get('sim', 0.0), 'rival': s.get('rival', 0.0),
                'rival_same': s.get('rival_same', 0.0), 'origin': s.get('origin', 'graph'),
                'ambiguous': s.get('ambiguous', False), 'head': s.get('head', ''),
                'index': s['index']})
    for lst in graph_of.values():
        lst.sort(key=lambda x: -x['score'])
    return graph_of, seder_heads


def cap(units, kin, topics_per_moed):
    """תקרה לכל (ספר, מועד שולט): פעמיים מספר העניינים במשפחה — יותר מזה אי אפשר
    להציג ממילא (עד 2 מקורות מספר לעניין). העודף מסומן llm:capped."""
    groups = {}
    for u in units:
        if u['band'] != 'llm':
            continue
        moed = u.get('batch') or u['dominant'] or (u['moeds'][0] if u['moeds'] else None)
        groups.setdefault((u['book'], moed), []).append(u)
    capped = 0
    for (_, moed), lst in groups.items():
        n = CAP_PER_TOPIC * sum(topics_per_moed.get(m, 0) for m in family(moed, kin)) if moed else 0
        n = max(n, CAP_PER_TOPIC)
        lst.sort(key=lambda u: (-u['dens'], -(u['graph'][0]['score'] if u['graph'] else 0.0)))
        for u in lst[n:]:
            u['band'] = 'llm:capped'
            capped += 1
    return capped


def top_profiles(index, vocab, words, k=3):
    counts = {}
    for w in words:
        if w in vocab:
            counts[w] = counts.get(w, 0) + 1
    norm = math.sqrt(sum(c * c for c in counts.values())) or 1
    sims = {}
    for w, c in counts.items():
        for topic, v in index[w]:
            sims[topic] = sims.get(topic, 0.0) + c * v / norm
    return [(t, round(s, 3)) for t, s in sorted(sims.items(), key=lambda kv: -kv[1])[:k]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='', help='מועדים, מופרדים בפסיק')
    ap.add_argument('--scan', default=os.path.join(HERE, 'library-scan.json'))
    ap.add_argument('--topics', default=os.path.join(HERE, 'topics-raw.json'))
    ap.add_argument('--profiles', default=os.path.join(HERE, 'profiles.json'))
    ap.add_argument('--ontology', default=os.path.join(HERE, 'topics', 'moadim.json'))
    ap.add_argument('--out', default=os.path.join(HERE, 'candidates.json'))
    ap.add_argument('--report', default=os.path.join(HERE, 'candidates-report.txt'))
    a = ap.parse_args()
    t0 = time.time()

    build = devload.load_script('buildlib', 'build-topics.py')
    kin = build.KIN
    con = connect(build.DB)
    onto = ontology.load(a.ontology)
    policy = onto.get('policy', {})
    topics = onto['topics']
    moed_of = {t['id']: t['moed'] for t in topics}
    topics_per_moed = {}
    for t in topics:
        topics_per_moed[t['moed']] = topics_per_moed.get(t['moed'], 0) + 1
    # --only: המועדים המפורשים בלבד (בלי הרחבה למשפחה — ארבע פרשיות היו מושכות את פסח).
    only = {m.strip() for m in a.only.split(',') if m.strip()} if a.only else None

    free = selection.free_books(con, policy.get('open_categories', ()))
    layer_of, path_of = layers.build(con)
    titles = dict(con.execute('SELECT id, title FROM book'))
    gens = dict(con.execute('SELECT bg.bookId, g.name FROM book_generation bg '
                            'JOIN generation g ON g.id = bg.generationId'))
    seder_books = {b for b, t in titles.items()
                   if ontology.policy_match(t, policy.get('systematic', []), policy.get('except', []))}

    scan = json.load(open(a.scan, encoding='utf-8'))
    assert scan.get('units'), 'library-scan.json חייב להיות סריקה לפי יחידות (בלי --legacy)'
    out = json.load(open(a.topics, encoding='utf-8'))
    prof = json.load(open(a.profiles, encoding='utf-8')) if os.path.exists(a.profiles) else {}
    index, vocab = {}, set()
    for topic, p in prof.items():
        for w, v in p.items():
            index.setdefault(w, []).append((topic, v))
            vocab.add(w)

    graph_of, seder_heads = graph_sources(out)

    book_info = {}
    for book in scan['books']:
        bid = book['dbId']
        total = sum(book['hits'].values()) or 1
        book_share = {m: round(n / total, 3) for m, n in
                      sorted(book['hits'].items(), key=lambda kv: -kv[1])[:3]}
        title_moed = next(iter(book['titleHits']), None) if book['titleHits'] else None
        book_info[bid] = (book_share, title_moed, book['category'])

    def new_unit(bid, toc, index, chars, head, path, level, parent, counts, head_counts,
                 path_counts, flag):
        share, title_moed, cat = book_info.get(bid, ({}, None, path_of(bid)))
        total = sum(counts.values())
        dom, dshare = dominant(counts, kin)
        g = graph_of.get((bid, toc), [])
        return {
            'toc': toc, 'book': bid, 'title': titles.get(bid, ''), 'index': index,
            'chars': chars, 'head': head, 'path': path, 'level': level, 'parent': parent,
            'layer': layer_of(bid), 'cat': list(reversed(cat))[:2], 'gen': gens.get(bid, ''),
            'free': bid in free, 'flag': flag,
            'seder': bid in seder_books or any(head in seder_heads.get(x['topic'], ()) for x in g),
            'counts': counts, 'head_counts': head_counts, 'path_counts': path_counts,
            'dens': round(total * 1000.0 / chars, 2) if chars else 0.0,
            'dominant': dom, 'share': dshare, 'book_share': share, 'title_moed': title_moed,
            'graph': g, 'prof': [],
        }

    units = {}
    for book in scan['books']:
        bid = book['dbId']
        _, title_moed, _ = book_info[bid]
        min_hits = MIN_HITS_DRUSH if bid in free and layer_of(bid) == 'drush' else MIN_HITS
        for sec in book['sections']:
            total = sum(sec['hits'].values())
            wanted = ((total >= min_hits and MIN_CHARS <= sec['chars'] <= MAX_CHARS)
                      or sec['headHits'] or sec['pathHits']
                      or (bid, sec['id']) in graph_of
                      or (title_moed and total >= 3))
            if not wanted or sec['line'] < 0:
                continue
            units[(bid, sec['id'])] = new_unit(
                bid, sec['id'], sec['line'], sec['chars'], sec['head'], None, sec['level'],
                sec['parent'], sec['hits'], sec['headHits'], sec['pathHits'], sec['flag'])
    # קטעים שהגרף מצא בסעיפים שהסריקה לא שמרה (פחות משני אזכורים).
    for (bid, toc), g in graph_of.items():
        if (bid, toc) in units or bid not in free:
            continue
        us = sections.book_units(con, bid)
        w = us.get(toc)
        if w is None or w['index'] < 0:
            continue
        _, flag = sections.unit_of(us, toc)
        units[(bid, toc)] = new_unit(
            bid, toc, w['index'], sections.unit_chars(us, toc), w['head'],
            sections.path_of(us, toc), w['level'], w['parent'], {}, mt.count_moadim(w['head']),
            {}, flag)

    for u in units.values():
        u['moeds'] = moeds_for(u, moed_of)
        u['batch'] = batch_moed(u, moed_of)
    if only:
        units = {k: u for k, u in units.items() if u['batch'] in only}
    print('יחידות: %d (%.0f שניות)' % (len(units), time.time() - t0), flush=True)

    # פס ראשוני בלי פרופיל; טקסט נקרא רק למי שנשאר בספק.
    todo = []
    for u in units.values():
        u['band'], u['topic'] = band_of(u, kin, moed_of)
        if u['band'] == 'llm' and index:
            todo.append(u)
    for n, u in enumerate(todo, 1):
        words = [w for _, c in sections.lines(con, u['toc'], MAX_LINES) for w in profiles.tokens(c)]
        if len(words) >= MIN_WORDS:
            u['prof'] = top_profiles(index, vocab, words)
        u['band'], u['topic'] = band_of(u, kin, moed_of)
        if n % 2000 == 0:
            print('פרופילים: %d/%d (%.0f שניות)' % (n, len(todo), time.time() - t0), flush=True)
    for u in units.values():
        if u['path'] is None:
            u['path'] = sections.path_of(sections.book_units(con, u['book']), u['toc'])
    capped = cap(list(units.values()), kin, topics_per_moed)

    rows = sorted(units.values(), key=lambda u: (u['book'], u['index']))
    json.dump({'db': build.DB, 'generated': time.strftime('%Y-%m-%d %H:%M'), 'only': a.only,
               'units': rows}, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    report(rows, capped, a.report, time.time() - t0)


def report(rows, capped, path, secs):
    def count(key):
        c = {}
        for u in rows:
            k = key(u)
            c[k] = c.get(k, 0) + 1
        return sorted(c.items(), key=lambda kv: (-kv[1], str(kv[0])))
    llm = [u for u in rows if u['band'] == 'llm']
    r = ['מועמדים: %d יחידות ב-%d ספרים, %.0f שניות' % (
        len(rows), len({u['book'] for u in rows}), secs), '']
    r += ['== לפי פס'] + ['   %-13s %6d' % kv for kv in count(lambda u: u['band'])] + ['']
    r += ['== llm לפי שכבה']
    lay = {}
    for u in llm:
        lay[u['layer']] = lay.get(u['layer'], 0) + 1
    r += ['   %-13s %6d' % kv for kv in sorted(lay.items(), key=lambda kv: -kv[1])] + ['']
    dom = {}
    for u in llm:
        dom[u['dominant'] or '-'] = dom.get(u['dominant'] or '-', 0) + 1
    r += ['== llm לפי מועד שולט'] + ['   %-22s %6d' % kv for kv in sorted(dom.items(), key=lambda kv: -kv[1])] + ['']
    r += ['== llm: אצוות של %d: %d   (מעבר לתקרה: %d)' % (BATCH, (len(llm) + BATCH - 1) // BATCH, capped), '']
    for band in ('llm', 'in:graph', 'out:passing'):
        per = {}
        for u in rows:
            if u['band'] == band:
                per[u['book']] = per.get(u['book'], 0) + 1
        top = sorted(per.items(), key=lambda kv: -kv[1])[:20]
        titles = {u['book']: u['title'] for u in rows}
        r += ['== %s: 20 הספרים הגדולים' % band]
        r += ['   %5d  ספר %5d  %s' % (n, b, titles[b][:40]) for b, n in top] + ['']
    open(path, 'w', encoding='utf-8', newline='\n').write('\n'.join(r) + '\n')
    print('\n'.join(r[:2] + r[2:2 + 12]))


if __name__ == '__main__':
    main()
