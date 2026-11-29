# -*- coding: utf-8 -*-
"""
מריץ את מנוע העניינים על אונטולוגיה ושומר את התוצאה.

    python _dev/build-topics.py [--ontology _dev/topics/moadim.json]
                                [--only sukkot] [--book "פני יהושע על סוכה"]

פלט: `_dev/topics-out.json` (לכל עניין קטעים מדורגים) ו-`_dev/topics-report.txt`
— מספרים וכותרות בלבד, בלי טקסט ספרים. `--book` מדפיס לדוח גם את כל הקטעים
של ספר אחד, לבדיקת הפיזור שלו בין העניינים.
"""

import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from topicgraph import graph, layers, library, ontology, overlay, profiles, sections, selection  # noqa: E402
import moed_terms as mt  # noqa: E402
from devload import load_script  # noqa: E402
verify_common = load_script('verify_common', os.path.join('verify', 'vcommon.py'))

DB = library.DB

# מועדים שהאזכור של אחד מהם נחשב אזכור של חברו (אותם דינים, מילים אחרות).
KIN = {
    'hoshana-raba': ('sukkot',), 'shmini-atzeret': ('sukkot', 'sheelat-geshamim'), 'chol-hamoed': ('sukkot', 'pesach'),
    'chodesh-nisan': ('pesach', 'erev-pesach'), 'erev-pesach': ('pesach',),
    'pesach': ('erev-pesach', 'chodesh-nisan'), 'shviei-pesach': ('pesach',),
    'pesach-sheni': ('pesach',), 'aseret-yemei-teshuva': ('yom-kippur', 'rosh-hashana'),
    'chodesh-elul': ('rosh-hashana',), 'arba-tzomot': ('tisha-bav', 'tzom-gedalia',
        'asara-btevet', 'shiva-asar-btamuz'), 'bein-hametzarim': ('tisha-bav',),
    'taanit-esther': ('purim',), 'arba-parshiyot': ('purim', 'pesach'),
    'sfirat-haomer': ('pesach', 'shavuot', 'lag-baomer'), 'tu-bav': ('tisha-bav',),
    # הזכרת גבורות גשמים מתחילה בשמיני עצרת ונדונה עם שאלת גשמים: "משיב הרוח"
    # נספר במילון לשאלת גשמים, ועניין ההזכרה (sa-geshem) יושב בשמיני עצרת.
    'sheelat-geshamim': ('shmini-atzeret',),
    # הלכות יום טוב (שו"ע תצה–תקכט) אין להן מונח משלהן במילון — "יום טוב" הוא גם
    # שם של אדם ("תוספות יום טוב") — ולכן הן נשענות על החגים שהן חלות בהם.
    'yom-tov': ('pesach', 'shviei-pesach', 'sukkot', 'shmini-atzeret', 'shavuot',
                'rosh-hashana', 'chol-hamoed', 'erev-pesach'),
}
# מועדים שסעיף חופשי תחתיהם חייב להזכיר את היום עצמו (ראה "שער הטקסט").
TEXT_GATE = {
    # "תוספות יום טוב" הוא שם של מחבר, לא היום.
    'yom-tov': re.compile(r'(?<!תוספות )(?:יום טוב|יו"ט|יומא טבא|ימים טובים)'),
    # רק צירופים שמכוונים ליום: "מועד" לבדו הוא גם "בית המועד" ו"מועדים לשמחה".
    'chol-hamoed': re.compile(r'(?<![א-ת])[ובכלמשה]{0,2}(?:חול המועד|חוה"מ|חולו של מועד|'
                              r'ימי המועד|מלאכת המועד|במועד|(?<!בית )המועד)(?![א-ת])'),
    'arba-tzomot': re.compile(r'תענית|תעני|צום|צומות|מתענ'),
}
# שער למקורות הגשר ולמפרשים (לא לעוגן עצמו), לפי מועד או לפי מזהה עניין: הסעיף
# חייב להזכיר את הדבר. שאלת גשמים מעוגנת במשנה שבה גם הבדלה ("מזכירין גבורות
# גשמים… והבדלה בחונן הדעת") ובדפי אגדה בתענית — ובלי השער נכנסים פירושים על
# הבדלה, על תלמיד שאינו הגון ועל נפילת אפיים (5.10.2026).
_RAIN = re.compile(r'(?<![א-ת])[ובכלמשה]{0,2}(?:ה?גשם|ה?גשמים|מטר|משיב הרוח|מוריד הגשם|'
                   r'גבורות גשמים|טל ומטר)(?![א-ת])')
REF_GATE = {'sheelat-geshamim': _RAIN, 'sa-geshem': _RAIN}
REF_WINDOW = (5, 25)      # שורות לפני ואחרי השורה המקושרת


def to_units(con, passages, free, _cache=None):
    """קטע בספר חופשי עובר אל יחידת הסעיף שלו (topicgraph/sections.py): פסקה
    קטנה מטפסת לסעיף שמעליה, והקטע נפתח בשורת הפתיחה של הסעיף. כך מקור אחד הוא
    סעיף שלם אחד, ואותו מזהה משמש את הגרף, הפרופילים, המועמדים והנידונים.

    קטע גשר (שורה שעין משפט מפנה אליה) עובר ליחידה אבל שומר את השורה שלו: בסעיף
    ארוך היא יכולה להיות בסופו ובעניין אחר מפתיחתו (סמ"ג עשה כז — ברכת המזון,
    ובסופו ברכת הלבנה; 6.10.2026). מהשורה הזאת נגזרים הנידון ("toc@שורה"),
    הטקסט שהאימות קורא, והמקום שהקישור פותח.

    גם קטע ביחידה ענקית (ספר או חלק בלי חלוקה לסעיפים, יותר מ-MAX_UNIT תווים)
    שומר את שורתו: "שורת הפתיחה" של ספר שלם היא דף השער, והמשתמש שפתח את ספר
    קושיות תחת "זמן שאלת טל ומטר" ראה קושיה על סוכה (דיווח 18.10.2026). הקטעים
    של היחידה מתמזגים למקור אחד בשורה החזקה שבהם (selection.select)."""
    cache = {} if _cache is None else _cache
    for p in passages:
        if p['bookId'] not in free or not p.get('toc'):
            continue
        us = cache.get(p['bookId'])
        if us is None:
            us = cache[p['bookId']] = sections.units(con, p['bookId'])
        toc, flag = sections.unit_of(us, p['toc'])
        p['toc'] = toc
        if toc in us and us[toc]['index'] >= 0 and p.get('via') != 'bridge' and flag != 'huge':
            p['index'] = us[toc]['index']
        if flag:
            p['unit'] = flag
    return passages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--ontology', default=os.path.join(HERE, 'topics', 'moadim.json'))
    ap.add_argument('--only', default='')
    ap.add_argument('--book', default='')
    ap.add_argument('--scan', default=os.path.join(HERE, 'library-scan.json'))
    ap.add_argument('--out', default=os.path.join(HERE, 'topics-out.json'))
    ap.add_argument('--report', default=os.path.join(HERE, 'topics-report.txt'))
    ap.add_argument('--dump-profiles', action='store_true',
                    help='כותב את פרופילי העניינים ל-_dev/profiles.json (למועמדים)')
    ap.add_argument('--verify', default=os.path.join(HERE, 'verify', 'cache.json'),
                    help='מטמון אימות מקורות הגרף (ריק = בלי אימות)')
    ap.add_argument('--verdicts', default=os.path.join(HERE, 'classify', 'cache.json'),
                    help='מטמון הפסקים של הסיווג (ריק = בלי שכבת פסקים)')
    ap.add_argument('--candidates', default=','.join([os.path.join(HERE, 'candidates.json'),
                                                      os.path.join(HERE, 'recall', 'recall-candidates.json'),
                                                      os.path.join(HERE, 'classify', 'cache-meta.json')]),
                    help='מטא של יחידות לקטעים שהפסקים מוסיפים (כמה קבצים מופרדים בפסיק; '
                         'recall-candidates.json — המסנן הנלמד)')
    a = ap.parse_args()

    con = library.connect(a.db)
    onto = ontology.load(a.ontology)
    topics = [t for t in onto['topics'] if not a.only or t['moed'] == a.only]
    types = graph.connection_types(con)
    t0 = time.time()

    per_topic, anchors_n = {}, {}
    for t in topics:
        anchors = ontology.anchor_lines(con, t)
        anchors_n[t['id']] = len(anchors)
        per_topic[t['id']] = graph.spread(con, anchors, types)
    by_line = graph.assign(per_topic)

    # מידע על השורות: ספר, מספר שורה, והסעיף העמוק ביותר שהיא בו.
    info, ids = {}, list(by_line)
    for k in range(0, len(ids), 500):
        chunk = ids[k:k + 500]
        q = ','.join('?' * len(chunk))
        for lid, bid, idx, toc in con.execute(
                'SELECT l.id, l.bookId, l.lineIndex, lt.tocEntryId FROM line l '
                'LEFT JOIN line_toc lt ON lt.lineId = l.id WHERE l.id IN (%s)' % q, chunk):
            info[lid] = (bid, idx, toc)
    found = graph.passages(info, by_line)
    print('גשר לשורת העניין בתוך הסעיף: %d' % graph.refine(con, found, per_topic))

    policy = onto.get('policy', {})
    free = selection.free_books(con, policy.get('open_categories', ()))
    # ספרים על הסדר (policy.systematic, כמו משנה תורה) יוצאים מ"חופשי" כבר כאן: אחרת
    # קטעי הגשר שלהם היו מטפסים ליחידה אחת ומוצגים פעמיים באותו עניין.
    systematic, exempt = policy.get('systematic', []), policy.get('except', [])
    books_all = dict(con.execute('SELECT id, title FROM book'))
    free -= {bid for bid, title in books_all.items()
             if ontology.policy_match(title, systematic, exempt)}
    found = to_units(con, found, free)

    # טביעת אצבע: לומדים מהשורות החזקות של כל עניין, ומסווגים סעיפים שסריקת
    # הספרייה (scan-library.py) מצאה שעוסקים במועד אך הגרף לא הגיע אליהם.
    train = {}
    for line, lst in by_line.items():
        topic, score, via = lst[0][:3]
        if score >= 0.8:
            train.setdefault(topic, []).append(line)
    prof = profiles.build(con, train)
    if a.dump_profiles:
        json.dump(prof, open(os.path.join(HERE, 'profiles.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
    if os.path.exists(a.scan):
        moadim = {t['moed'] for t in topics}
        covered = {(p['bookId'], p['toc']) for p in found}
        cands = []
        for book in json.load(open(a.scan, encoding='utf-8'))['books']:
            for sec in book['sections']:
                hits = sum(sec['hits'].get(m, 0) for m in moadim)
                if hits >= 6 and 1500 <= sec['chars'] <= 80000 and sec['line'] >= 0                         and book['dbId'] in free and (book['dbId'], sec['id']) not in covered:
                    cands.append((book['dbId'], sec['id'], sec['line']))
        found += profiles.classify(con, prof, cands)
        print('טביעת אצבע: %d מועמדים' % len(cands))

    books = {}
    for bid, title, gen in con.execute(
            'SELECT b.id, b.title, g.name FROM book b '
            'LEFT JOIN book_generation bg ON bg.bookId = b.id '
            'LEFT JOIN generation g ON g.id = bg.generationId'):
        books.setdefault(bid, (title, gen))
    heads = {}
    toc_ids = list({p['toc'] for p in found if p['toc']})
    for k in range(0, len(toc_ids), 500):
        chunk = toc_ids[k:k + 500]
        for eid, text in con.execute(
                'SELECT e.id, t.text FROM tocEntry e JOIN tocText t ON t.id = e.textId '
                'WHERE e.id IN (%s)' % ','.join('?' * len(chunk)), chunk):
            heads[eid] = ontology.norm_head(text)

    for p in found:
        p['head'] = heads.get(p['toc'], '')

    # המדיניות: מקור הדין, ספרים חופשיים, ומפרשים רק על נקודות שנידונו הרבה.
    chazal = {bid for bid, (_, gen) in books.items() if gen == 'חז"ל'}
    talmudic = {l for l, (bid, _, _) in info.items() if bid in chazal}
    found = selection.select(found, free, talmudic)
    basic = systematic + policy.get('basic', [])
    found = [p for p in found if p['kind'] != 'mefarshim'
             or not ontology.policy_match(books[p['bookId']][0], basic, exempt)]
    if prof:
        profiles.affinity(con, prof, [p for p in found if p['kind'] == 'free'],
                          {t['id']: t['moed'] for t in onto['topics']}, mt.count_moadim)
    found = selection.rank_free(found)

    # שער התחום: סעיף שאינו מזכיר את המועד של העניין אפילו פעם אחת, ומזכיר מועד
    # אחר, אינו דיון בעניין הזה — הוא ציטט את הסוגיה לצורך אחר.
    moed_of = {t['id']: t['moed'] for t in onto['topics']}
    found = [p for p in found if p['kind'] != 'free' or not p.get('marks')
             or p['marks'].get(moed_of[p['topic']], 0) > 0
             or any(p['marks'].get(m, 0) for m in KIN.get(moed_of[p['topic']], ()))]

    # שער הטקסט: במועדים שאין להם מילה משלהם במילון, השער שלמעלה מעביר כל סעיף
    # "שקט". כאן נדרש שהסעיף יזכיר את היום עצמו לפחות פעם אחת — אחרת זו תשובה
    # בשחיטה או בבישול בכלל, שהגיעה דרך הגמרא ולא דרך יום טוב.
    gated = [p for p in found if p['kind'] == 'free' and p.get('toc') and moed_of[p['topic']] in TEXT_GATE]
    said = {}
    for p in gated:
        if p['toc'] not in said:
            said[p['toc']] = mt.normalize(' '.join(
                c or '' for _, c in sections.lines(con, p['toc'], 600)))
    found = [p for p in found if p['kind'] != 'free' or moed_of[p['topic']] not in TEXT_GATE
             or not p.get('toc')
             or TEXT_GATE[moed_of[p['topic']]].search(said[p['toc']])]

    # שער ההפניה: מקור גשר או מפרש של עניין/מועד ב-REF_GATE שאינו מזכיר את הדבר
    # בסעיפו — יצא. העוגן עצמו (via=anchor) אינו נבדק.
    def ref_gate(p):
        return REF_GATE.get(p['topic']) or REF_GATE.get(moed_of[p['topic']])
    # הבדיקה היא סביב השורה שאליה הקשר מצביע, לא בכל הסעיף: ערך אנציקלופדי ארוך
    # מזכיר גשם איפשהו, אבל השורה המקושרת עוסקת בהבדלה. החלון רחב בכוונה: חלון של
    # 3 שורות סביב הקטע הפיל את שו"ע תקעב ותענית יג: מ"זמן השאלה" (5.10.2026); את
    # חגיגה טו: — שעבר בזכות "ביום הגשם" של מראה הקשת בטז. — פותר צמצום העוגן.
    def near(p):
        rows = con.execute('SELECT content FROM line WHERE bookId = ? AND lineIndex >= ? '
                           'AND lineIndex < ? ORDER BY lineIndex',
                           (p['bookId'], p['index'] - REF_WINDOW[0], p['index'] + REF_WINDOW[1]))
        return mt.normalize(' '.join(c or '' for (c,) in rows))
    # ובעניין מגודר, מפרש בנקודה חמה חייב להיות פירוש צמוד (book_base_text) לספר
    # של השורה החמה: ערך אנציקלופדי או פירוש על ספר אחר שמצטט את המשנה אינו מפרשה.
    base_of = {}
    for b, base in con.execute('SELECT bookId, baseBookId FROM book_base_text'):
        base_of.setdefault(b, set()).add(base)
    def attached(p):
        if p['kind'] != 'mefarshim':
            return True
        core_books = {info[c][0] for c in p.get('cores', []) if c in info}
        return bool(base_of.get(p['bookId'], set()) & core_books)
    found = [p for p in found if p['kind'] == 'free' or p.get('via') == 'anchor'
             or not ref_gate(p) or (attached(p) and ref_gate(p).search(near(p)))]

    # שכבת הפסקים (topicgraph/overlay.py): מה שסוכני הסיווג פסקו על יחידה גובר
    # על מה שהגרף והפרופילים הציעו לה — מוחק, מעביר ומוסיף.
    ov = {}
    if a.verdicts and os.path.exists(a.verdicts):
        verdicts = json.load(open(a.verdicts, encoding='utf-8'))
        meta = {}
        for path in [p for p in a.candidates.split(',') if p and os.path.exists(p)]:
            for u in json.load(open(path, encoding='utf-8'))['units']:
                if u['toc'] in meta:
                    continue
                meta[u['toc']] = {'book': u['book'], 'index': u['index'], 'head': u['head'],
                                  'hits': sum(u['counts'].values())}
        found, ov = overlay.apply(found, verdicts, topics, meta, KIN)
        missing = list({p['toc'] for p in found if p.get('toc') and p['toc'] not in heads})
        for k in range(0, len(missing), 500):
            chunk = missing[k:k + 500]
            for eid, text in con.execute(
                    'SELECT e.id, t.text FROM tocEntry e JOIN tocText t ON t.id = e.textId '
                    'WHERE e.id IN (%s)' % ','.join('?' * len(chunk)), chunk):
                heads[eid] = ontology.norm_head(text)
        print('פסקים: ' + ' '.join('%s=%d' % kv for kv in sorted(ov.items())))

    free_layer, _ = layers.build(con)

    # ספר שיצא מהספרייה (עדכון מאגר 5.10.2026 הסיר "כתר תורה (ר לוי יצחק)") אין
    # לאן לפתוח אותו: קטעיו — גם אלה שהפסקים הוסיפו — נופלים, ונספרים.
    orphans = sorted({p['bookId'] for p in found if p['bookId'] not in books})
    if orphans:
        print('ספרים שאינם במאגר: %d (%s)' % (len(orphans), ', '.join(map(str, orphans))))
        found = [p for p in found if p['bookId'] in books]
    # וכך סעיף שיצא מהמאגר: עדכון ספרייה מייבא ספרים מחדש והמזהים מתחלפים;
    # remap-tocs מעביר את מה שאפשר, ומה שנשאר עמום (כותרת שחוזרת בספר) — אין
    # לדעת לאן לפתוח אותו, ועדיף בלעדיו מאשר בסימן אחר (17.10.2026: 13 מקורות).
    gone = [p for p in found if p.get('toc') and p['toc'] not in heads]
    if gone:
        print('סעיפים שאינם במאגר: %d' % len(gone))
        found = [p for p in found if not p.get('toc') or p['toc'] in heads]
    for p in found:
        title, gen = books[p['bookId']]
        p['book'] = title
        p['head'] = heads.get(p['toc'], '')
        p['layer'] = free_layer(p['bookId']) if p['kind'] == 'free' else p['kind']
        p['origin'] = p.get('origin') or ('profile' if p['via'] == 'profile' else 'graph')

    # אימות מקורות הגרף (verify/): סוכן שקרא קטע גשר או מפרש ופסק שאינו בעניין —
    # הקטע נופל; "חלקי" נחתך מתחת לסף התצוגה; עניין אח — הקטע עובר. אחרי שלכל
    # קטע יש ספר, כותרת ומקור (origin) — המפתח של האימות בנוי מהם.
    if a.verify and os.path.exists(a.verify):
        vcache = json.load(open(a.verify, encoding='utf-8'))
        found, vstats = verify_common.apply(found, vcache, moed_of, con)
        print('אימות: ' + ' '.join('%s=%d' % kv for kv in sorted(vstats.items())))

    result = []
    for t in topics:
        src = sorted((p for p in found if p['topic'] == t['id']),
                     key=lambda p: (-p['score'], p['book'], p['index']))
        result.append(dict(t, sources=src))
    json.dump({'domain': onto['domain'], 'topics': result},
              open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)

    r = ['עניינים: %d, קטעים: %d, ספרים: %d, %.0f שניות'
         % (len(topics), len(found), len({p['bookId'] for p in found}), time.time() - t0)]
    if ov:
        r.append('פסקים: ' + ' '.join('%s=%d' % kv for kv in sorted(ov.items())))
    r.append('')
    for t in result:
        by_layer = {}
        for p in t['sources']:
            by_layer[p['layer']] = by_layer.get(p['layer'], 0) + 1
        r.append('== %s [%s] עוגן %d שורות · %d קטעים · %s'
                 % (t['name'], t['id'], anchors_n[t['id']], len(t['sources']),
                    ' '.join('%s=%d' % kv for kv in sorted(by_layer.items()))))
        for p in t['sources'][:10]:
            r.append('     %.2f %-16s %s · %s (%d שורות)'
                     % (p['score'], p['via'][:16], p['book'], p['head'], p['lines']))
    if a.book:
        r += ['', '#### כל הקטעים של "%s"' % a.book]
        names = {t['id']: t['name'] for t in topics}
        for p in sorted((p for p in found if p['book'] == a.book), key=lambda p: p['index']):
            r.append('   שורה %5d %-10s %.2f %-14s → %s'
                     % (p['index'], p['head'], p['score'], p['via'][:14], names[p['topic']]))
    open(a.report, 'w', encoding='utf-8', newline='\n').write('\n'.join(r) + '\n')
    print(r[0])


if __name__ == '__main__':
    main()
