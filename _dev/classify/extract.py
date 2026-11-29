# -*- coding: utf-8 -*-
"""הכנת אצוות לסיווג המועמדים בסוכני משנה.

    python _dev/classify/extract.py [--candidates _dev/candidates.json] [--only pesach,sukkot]
                                    [--band llm] [--size 25] [--tocs ids.txt]
    python _dev/classify/extract.py --scopes        # כותב scopes.json בלבד

לכל יחידה בפס `llm` (או בפס אחר, לפי --band) נכתבת שורה באצווה של המועד השולט
שלה: `in/<moed>-NNN.jsonl`. השורה הראשונה באצווה היא כותרת עם רשימת העניינים
של המועד ומשפחתו (id, group, name, scope), ואחריה עד 25 פריטים:

    {"toc", "book", "cat", "head", "path", "open", "peak", "counts", "gate", "nidon", "hint"}

`open` — פתיחת הסעיף (עד 600 תווים); `peak` — השורה שבה הכי הרבה אזכורי מועד,
כשאינה בפתיחה (עד 300 תווים); `gate` — מועדי שער הטקסט (יום טוב, חול המועד,
תעניות) שהסעיף עומד בהם; `nidon` — שורת הנידון מהמטמון, אם יש; `hint` —
רמזי הגרף (g) והפרופיל (p). כל השדות הטקסטואליים ממוסכים (nidon-extract.mask).

מזהים שכבר במטמון עם גרסת הפרומפט וחתימת העניינים הנוכחיות מדולגים. הסקריפט
מדפיס מספרים בלבד.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402
from topicgraph import library, ontology, sections  # noqa: E402
import moed_terms as mt  # noqa: E402

OPEN_CHARS = 600
PEAK_CHARS = 300
SCOPE_CHARS = 160
MAX_LINES = 600


def scope_of(con, topic, mask, plain):
    """שורת התחום של עניין: nidon של העוגן, או פתיחת השורה הראשונה של העוגן."""
    if topic.get('scope'):
        return mask(topic['scope'])[:SCOPE_CHARS]
    for a in topic.get('anchors', []):
        if a.get('nidon'):
            return mask(a['nidon'])[:SCOPE_CHARS]
    for a in topic.get('anchors', []):
        try:
            bid, lo, hi = ontology.resolve(con, a)
        except ontology.AnchorError:
            continue
        rows = con.execute('SELECT content FROM line WHERE bookId = ? AND lineIndex >= ? '
                           'AND lineIndex < ? ORDER BY lineIndex LIMIT 3', (bid, lo, hi)).fetchall()
        text = ' '.join(plain(r[0]) for r in rows)
        head = ontology.norm_head(a.get('from', ''))
        if head and text.startswith(head):
            text = text[len(head):].strip(' -:.')
        if text:
            return mask(text)[:SCOPE_CHARS]
    return ''


def build_scopes(con, topics, mask, plain):
    return {t['id']: {'name': t['name'], 'moed': t['moed'], 'group': t['group'],
                      'scope': scope_of(con, t, mask, plain)} for t in topics}


def peak_line(lines, opening_text, plain, mask):
    """השורה הצפופה ביותר באזכורי מועד, אם אינה כבר בפתיחה."""
    best, best_n = None, 0
    for _, content in lines:
        text = plain(content)
        n = sum(mt.count_moadim(text).values())
        if n > best_n:
            best, best_n = text, n
    if not best or best_n < 2:
        return ''
    probe = best[:60]
    if probe and probe in opening_text:
        return ''
    return mask(best)[:PEAK_CHARS]


def gates_of(text_norm, gates):
    return [m for m, rx in gates.items() if rx.search(text_norm)]


def item_for(u, lines, nidon, mask, plain, opening, gates):
    """פריט אצווה מיחידה ומשורותיה. כל טקסט ממוסך."""
    raw = [c for _, c in lines]
    open_text = opening(raw, u['head'], OPEN_CHARS)
    item = {
        'toc': u['toc'], 'book': mask(u['title']), 'cat': u['layer'],
        'head': mask(u['head']), 'path': [mask(p) for p in (u.get('path') or [])],
        'open': open_text,
        'peak': peak_line(lines, open_text, plain, mask),
        'counts': u['counts'],
        'gate': gates_of(mt.normalize(' '.join(plain(c) for c in raw)), gates),
        'nidon': mask(nidon) if nidon else None,
        'hint': {'g': [x['topic'] for x in u.get('graph', [])][:3],
                 'p': [t for t, _ in u.get('prof', [])][:3]},
    }
    return item


def header_for(moed, topics, kin, scopes):
    return {'hdr': {'moed': moed, 'kin': [m for m in common.header_moadim(moed, kin) if m != moed],
                    'topics': [{'id': t['id'], 'group': t['group'], 'name': t['name'],
                                'scope': scopes.get(t['id'], {}).get('scope', '')}
                               for t in common.header_topics(moed, topics, kin)]}}


def is_cached(cache, toc, th):
    v = cache.get(str(toc))
    return bool(v) and v.get('v') == common.PROMPT_VERSION and v.get('th') == th


def group_units(units, moed_of):
    """{מועד שולט: [יחידות]} — יחידה בלי ספירות הולכת אחרי המועד הראשון ברשימתה."""
    groups = {}
    for u in units:
        moed = u.get('batch') or u.get('dominant') or (u['moeds'][0] if u.get('moeds') else None)
        if moed is None and u.get('graph'):
            moed = moed_of[u['graph'][0]['topic']]
        if moed is None:
            continue
        groups.setdefault(moed, []).append(u)
    return groups


def out_dir_of(in_dir):
    """classify/in16 → classify/out16 (תיקיית הפסקים שמקבילה לאצוות)."""
    head, name = os.path.split(os.path.normpath(in_dir))
    return os.path.join(head, 'out' + name[2:]) if name.startswith('in') else None


def write_batches(groups, size, topics, kin, scopes, make_item, in_dir, overwrite=False):
    os.makedirs(in_dir, exist_ok=True)
    # תיקייה שכבר יש לה פסקים היא ריצה שהסתיימה: מחיקת האצוות שלה מנתקת את הפסקים מהקלט.
    out = out_dir_of(in_dir)
    if (not overwrite and os.listdir(in_dir) and out and os.path.isdir(out) and os.listdir(out)):
        raise SystemExit('%s: יש כבר אצוות ופסקים (%s) — בחר --in-dir חדש או --overwrite'
                         % (in_dir, out))
    for f in os.listdir(in_dir):
        os.remove(os.path.join(in_dir, f))
    written, per_moed = 0, {}
    for moed, units in sorted(groups.items()):
        header = json.dumps(header_for(moed, topics, kin, scopes), ensure_ascii=False)
        units = sorted(units, key=lambda u: (u['book'], u['index']))
        for i in range(0, len(units), size):
            name = '%s-%03d.jsonl' % (moed, i // size)
            with open(os.path.join(in_dir, name), 'w', encoding='utf-8', newline='\n') as out:
                out.write(header + '\n')
                for u in units[i:i + size]:
                    out.write(json.dumps(make_item(u), ensure_ascii=False) + '\n')
                    written += 1
            per_moed[moed] = per_moed.get(moed, 0) + 1
    return written, per_moed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--candidates', default=os.path.join(common.DEV, 'candidates.json'))
    ap.add_argument('--only', default='')
    ap.add_argument('--band', default='llm')
    ap.add_argument('--size', type=int, default=25)
    ap.add_argument('--tocs', default='', help='קובץ מזהי toc: רק אלה (למשל סבב שני)')
    ap.add_argument('--scopes', action='store_true', help='כותב scopes.json ויוצא')
    ap.add_argument('--in-dir', default=common.IN_DIR)
    ap.add_argument('--overwrite', action='store_true',
                    help='לדרוס תיקיית אצוות שכבר יש לה פסקים בתיקיית out המקבילה')
    ap.add_argument('--no-skip', action='store_true', help='גם מזהים שכבר במטמון (חוות דעת שנייה)')
    ap.add_argument('--bounced', action='store_true',
                    help='סבב שני: פסקים שמועדם לא היה בכותרת, באצווה של המועד שנפסק')
    a = ap.parse_args()

    build = common.load_dev('buildlib', 'build-topics.py')
    nx = common.load_dev('nidonx', 'nidon-extract.py')
    kin, gates = build.KIN, build.TEXT_GATE
    con = library.connect(build.DB)
    onto = ontology.load(common.ONTOLOGY)
    topics = onto['topics']
    moed_of = {t['id']: t['moed'] for t in topics}

    scopes = build_scopes(con, topics, nx.mask, nx.plain)
    common.save_json(common.SCOPES, scopes)
    print('scopes=%d empty=%d' % (len(scopes), sum(1 for s in scopes.values() if not s['scope'])))
    if a.scopes:
        return

    cache = common.load_json(common.CACHE)
    nidon = common.load_json(common.NIDON)
    data = json.load(open(a.candidates, encoding='utf-8'))
    only = set(a.only.split(',')) if a.only else None
    tocs = None
    if a.tocs:
        raw = open(a.tocs, encoding='utf-8').read().split()
        tocs = {int(x) for x in raw}
    bands = set(a.band.split(','))
    units = [u for u in data['units'] if u['band'] in bands and (tocs is None or u['toc'] in tocs)]
    groups = group_units(units, moed_of)
    if a.bounced:
        target = {int(t): v['m'] for t, v in cache.items() if common.bounced(v, kin)}
        by_toc = {u['toc']: u for u in data['units']}
        groups = {}
        for toc, m in target.items():
            if toc in by_toc:
                groups.setdefault(m, []).append(by_toc[toc])
        print('bounced=%d with_unit=%d' % (len(target), sum(len(x) for x in groups.values())))
        # merge לא נותן לפסק sonnet לדרוס פסק opus — מוקפץ של opus נשאר תקוע לעולם
        # אם הסבב השני רץ ב-sonnet (4.10.2026: 204 מוקפצים כאלה, 5 חיוביי זהב).
        opus = sum(1 for t in target if cache[str(t)].get('by') == 'opus')
        if opus:
            print('אזהרה: %d מהמוקפצים פסקי opus — להריץ את הסבב ב-opus (<batch>.opus.json),'
                  ' אחרת merge לא יחליף אותם' % opus)
    if only:
        groups = {m: us for m, us in groups.items() if m in only}
    hashes = {m: common.topic_hash(m, topics, kin) for m in groups}
    skipped = 0
    for m in list(groups):
        keep = [u for u in groups[m] if a.no_skip or not is_cached(cache, u['toc'], hashes[m])]
        skipped += len(groups[m]) - len(keep)
        if keep:
            groups[m] = keep
        else:
            del groups[m]

    def make_item(u):
        lines = sections.lines(con, u['toc'], MAX_LINES)
        return item_for(u, lines, nidon.get(str(u['toc'])), nx.mask, nx.plain, nx.opening, gates)

    written, per_moed = write_batches(groups, a.size, topics, kin, scopes, make_item, a.in_dir,
                                      a.overwrite)
    meta = common.load_json(common.META)
    meta.update({'prompt_version': common.PROMPT_VERSION, 'db_sig': common.db_sig(build.DB),
                 'topic_hash': dict(meta.get('topic_hash', {}), **hashes)})
    common.save_json(common.META, meta, sort_keys=True)
    print('items=%d skipped_cached=%d batches=%d' % (written, skipped, sum(per_moed.values())))
    for m, n in sorted(per_moed.items(), key=lambda kv: -kv[1]):
        print('   %-22s %4d batches' % (m, n))


if __name__ == '__main__':
    main()
