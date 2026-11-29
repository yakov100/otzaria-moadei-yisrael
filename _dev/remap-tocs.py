# -*- coding: utf-8 -*-
"""העברת מפתחות toc ממאגר ישן למאגר חדש.

עדכון ספרייה של אוצריא מייבא ספרים מחדש, ואז מזהי תוכן העניינים (tocEntry.id)
שלהם מתחלפים ומספרי השורות זזים (5.10.2026: 140 ספרים, בהם שו"ע או"ח — 1919
מזהים בקטלוג, 2038 במטמון הפסקים). שלושה קבצים נושאים מזהי toc כמפתח:
    _dev/classify/cache.json      פסקי הסיווג          {toc: פסק}
    _dev/nidon.json               נידונים              {toc | toc@שורה: טקסט}
    _dev/gold/moadim-gold.json    סט הזהב              items[].toc, items[].book

המטא של היחידה הישנה (ספר, כותרת, נתיב, שורת פתיחה) נמצא ב-candidates.json
וב-recall/recall-candidates.json. המיפוי: (שם ספר, כותרת, נתיב כותרות) → toc חדש;
ואם אין — (שם ספר, כותרת) כשהיא יחידה בספר. שורה בתוך סעיף (toc@שורה) זזה עם
שורת הפתיחה של הסעיף.

    python _dev/remap-tocs.py            # דוח בלבד
    python _dev/remap-tocs.py --apply    # כותב את שלושת הקבצים, ואת קבצי המועמדים והסריקה (גיבוי לפני!)
    python _dev/remap-tocs.py --check-shift [_dev/topics-out.json]
        # אילו ספרים בקטלוג זזו: הסעיף, כותרתו ושורת הפתיחה של כל מקור מול המאגר הנוכחי.
        # להריץ לפני הקטלוג הסופי; קוד יציאה 1 כשיש ספר שזז.
"""

import argparse
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from topicgraph import library, ontology  # noqa: E402

CACHE = os.path.join(HERE, 'classify', 'cache.json')
NIDON = os.path.join(HERE, 'nidon.json')
GOLD = os.path.join(HERE, 'gold', 'moadim-gold.json')
CANDS = [os.path.join(HERE, 'candidates.json'),
         os.path.join(HERE, 'recall', 'recall-candidates.json'),
         os.path.join(HERE, 'classify', 'cache-meta.json'),
         os.path.join(HERE, 'classify', 'meta-archive.json')]
SCAN = os.path.join(HERE, 'library-scan.json')


def norm_title(t):
    return re.sub(r'\s+', ' ', t or '').strip()


def load_meta():
    meta = {}
    for path in CANDS:
        if not os.path.exists(path):
            continue
        for u in json.load(open(path, encoding='utf-8'))['units']:
            meta.setdefault(u['toc'], u)
    # הסריקה המלאה מכירה כל סעיף — גם פסק או פריט זהב שאינו באף קובץ מועמדים.
    if os.path.exists(SCAN):
        for b in json.load(open(SCAN, encoding='utf-8'))['books']:
            for sec in b.get('sections', []):
                meta.setdefault(sec['id'], {'toc': sec['id'], 'title': b['title'],
                                            'head': sec['head'], 'index': sec['line']})
    return meta


def book_index(con, bid, _cache={}):
    """{(כותרת, נתיב): [(toc, שורה)]} ו-{כותרת: [(toc, שורה)]} לספר."""
    if bid in _cache:
        return _cache[bid]
    rows = con.execute(
        'SELECT e.id, e.parentId, t.text, l.lineIndex FROM tocEntry e '
        'JOIN tocText t ON t.id = e.textId LEFT JOIN line l ON l.id = e.lineId '
        'WHERE e.bookId = ?', (bid,)).fetchall()
    by_id = {r[0]: r for r in rows}
    full, heads = collections.defaultdict(list), collections.defaultdict(list)
    for eid, pid, text, li in rows:
        path, p = [], pid
        while p in by_id:
            path.append(ontology.norm_head(by_id[p][2]))
            p = by_id[p][1]
        head = ontology.norm_head(text)
        full[(head, tuple(path))].append((eid, li))
        heads[head].append((eid, li))
    _cache[bid] = (full, heads)
    return _cache[bid]


def build_map(con, meta, tocs):
    """{toc ישן: (toc חדש, שורה חדשה, שורה ישנה)} + ספירות לפי סיבה."""
    title2id = {}
    for i, t in con.execute('SELECT id, title FROM book'):
        title2id.setdefault(norm_title(t), i)
    present = set()
    ids = list(tocs)
    for k in range(0, len(ids), 500):
        chunk = ids[k:k + 500]
        present |= {r[0] for r in con.execute(
            'SELECT id FROM tocEntry WHERE id IN (%s)' % ','.join('?' * len(chunk)), chunk)}
    out, why = {}, collections.Counter()
    for toc in ids:
        if toc in present:
            why['present'] += 1
            continue
        u = meta.get(toc)
        if not u:
            why['no-meta'] += 1
            continue
        bid = title2id.get(norm_title(u.get('title') or ''))
        if bid is None:
            why['book-gone'] += 1
            continue
        full, heads = book_index(con, bid)
        head = ontology.norm_head(u['head'])
        key = (head, tuple(ontology.norm_head(h) for h in (u.get('path') or [])))
        hits = full.get(key) or []
        how = 'path'
        if len(hits) != 1:
            hits, how = heads.get(head) or [], 'head'
        if len(hits) > 1 and u.get('index') is not None:
            # כותרת חוזרת ("פרק א" בכל חלק): הסעיף שהשורה החדשה שלו קרובה לישנה —
            # ספר שיובא מחדש זז מעט ובאחידות — רק כשהוא קרוב בבירור מהבא אחריו.
            near = sorted((abs(li - u['index']), eid, li) for eid, li in hits if li is not None)
            if len(near) >= 2 and near[1][0] > 2 * near[0][0] + 2:
                hits, how = [(near[0][1], near[0][2])], 'nearest'
        if len(hits) == 1:
            out[toc] = (hits[0][0], hits[0][1], u['index'])
            why[how] += 1
        elif hits:
            why['ambiguous'] += 1
        else:
            why['missing'] += 1
    return out, why


def remap_units(con, units):
    """יחידות של קובץ מועמדים (או סעיפי הסריקה, באותה צורה) → המאגר הנוכחי:
    toc ושורת הפתיחה. בלי זה שכבת הפסקים אינה מוצאת מטא ליחידה שהפסק שלה
    כבר עבר למזהה החדש (17.10.2026: no_meta 680 → 2,380, recall .876 → .794)."""
    m, why = build_map(con, {u['toc']: u for u in units}, {u['toc'] for u in units})
    for u in units:
        if u['toc'] in m:
            new_toc, new_line, _ = m[u['toc']]
            u['toc'] = new_toc
            if new_line is not None:
                u['index'] = new_line
    return why


def remap_key(key, m):
    """'toc' או 'toc@שורה' → מפתח חדש, או None כשאין מיפוי."""
    s = str(key)
    toc, _, line = s.partition('@')
    try:
        toc = int(toc)
    except ValueError:
        return None
    if toc not in m:
        return None
    new_toc, new_line, old_line = m[toc]
    if not line:
        return str(new_toc)
    if new_line is None or old_line is None:
        return None
    return '%d@%d' % (new_toc, new_line + (int(line) - old_line))


def remap_ln(v, entry):
    """פסק עם ln (עוגן שורה לעניין, overlay): השורות זזות עם הסעיף, כמו מפתח
    "toc@שורה". בלי שורת פתיחה ידועה ln נמחק, והמקור חוזר להיפתח בראש הסעיף."""
    if not isinstance(v, dict) or not v.get('ln'):
        return v
    _, new_line, old_line = entry
    v = dict(v)
    if new_line is None or old_line is None:
        del v['ln']
    else:
        v['ln'] = {t: new_line + (line - old_line) for t, line in v['ln'].items()}
    return v


def check_shift(con, topics_path):
    """לכל ספר בקטלוג: האם מקורותיו עדיין יושבים במקומם במאגר הנוכחי. לכל מקור
    הקטלוג זוכר סעיף (toc), כותרת ושורת פתיחה. במאגר הנוכחי הסעיף חייב להתקיים,
    באותו ספר, עם אותה כותרת, ושורת הפתיחה חייבת ליפול בין שורת הסעיף לשורת
    הסעיף הבא. ספר שיובא מחדש נכשל בזה (מזהי הסעיפים התחלפו, השורות זזו) —
    והקטלוג הישן פותח אותו במקום הלא נכון."""
    data = json.load(open(topics_path, encoding='utf-8'))
    srcs = [(t['id'], s) for t in data['topics'] for s in t['sources'] if s.get('toc')]
    books = {s['bookId'] for _, s in srcs}
    toc_line, book_lines = {}, collections.defaultdict(list)
    for bid in books:
        for eid, text, li in con.execute(
                'SELECT e.id, t.text, l.lineIndex FROM tocEntry e JOIN tocText t ON t.id = e.textId '
                'JOIN line l ON l.id = e.lineId WHERE e.bookId = ?', (bid,)):
            toc_line[eid] = (bid, ontology.norm_head(text), li)
            book_lines[bid].append(li)
    for bid in book_lines:
        book_lines[bid] = sorted(set(book_lines[bid]))
    import bisect
    per_book = collections.defaultdict(lambda: {'n': 0, 'gone': 0, 'head': 0, 'line': 0})
    for _, s in srcs:
        b = per_book[s['book']]
        b['n'] += 1
        cur = toc_line.get(s['toc'])
        if cur is None or cur[0] != s['bookId']:
            b['gone'] += 1
            continue
        if cur[1] != ontology.norm_head(s.get('head', '')):
            b['head'] += 1
            continue
        lines = book_lines[s['bookId']]
        i = bisect.bisect_right(lines, cur[2])
        nxt = lines[i] if i < len(lines) else float('inf')
        if not (cur[2] <= s['index'] < nxt):
            b['line'] += 1
    moved = {t: b for t, b in per_book.items() if b['gone'] or b['head'] or b['line']}
    print('בדיקת הזזה: %d ספרים, %d מקורות; %d ספרים זזו (סעיף נעלם / כותרת אחרת / שורה מחוץ לסעיף)'
          % (len(per_book), len(srcs), len(moved)))
    for title, b in sorted(moved.items(), key=lambda kv: -(kv[1]['gone'] + kv[1]['head'] + kv[1]['line'])):
        print('   %-45s %4d מקורות: סעיף נעלם %d, כותרת אחרת %d, שורה מחוץ לסעיף %d'
              % (title[:45], b['n'], b['gone'], b['head'], b['line']))
    return moved


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--check-shift', nargs='?', const=os.path.join(HERE, 'topics-out.json'), default=None,
                    metavar='TOPICS_OUT', help='רק בדיקה: אילו ספרים בקטלוג זזו מול המאגר הנוכחי')
    a = ap.parse_args()
    con = library.connect()
    if a.check_shift:
        moved = check_shift(con, a.check_shift)
        sys.exit(1 if moved else 0)
    meta = load_meta()
    cache = json.load(open(CACHE, encoding='utf-8'))
    nidon = json.load(open(NIDON, encoding='utf-8'))
    gold = json.load(open(GOLD, encoding='utf-8'))
    tocs = {int(k) for k in cache}
    tocs |= {int(str(k).partition('@')[0]) for k in nidon if str(k).partition('@')[0].isdigit()}
    tocs |= {it['toc'] for it in gold['items']}
    m, why = build_map(con, meta, tocs)
    print('מפתחות: %d; %s' % (len(tocs), ', '.join('%s=%d' % kv for kv in sorted(why.items()))))

    def rewrite(d, label):
        new, moved, lost = {}, 0, 0
        for k, v in d.items():
            toc = str(k).partition('@')[0]
            if toc.isdigit() and int(toc) in m:
                nk = remap_key(k, m)
                if nk is None:
                    lost += 1
                    continue
                if nk in d or nk in new:
                    lost += 1      # המפתח החדש כבר קיים — הפסק החדש גובר
                    continue
                new[nk] = remap_ln(v, m[int(toc)])
                moved += 1
            else:
                new[k] = v
        print('%s: %d → %d (הועברו %d, אבדו %d)' % (label, len(d), len(new), moved, lost))
        return new

    cache2 = rewrite(cache, 'cache.json')
    nidon2 = rewrite(nidon, 'nidon.json')
    gmoved = 0
    for it in gold['items']:
        if it['toc'] in m:
            it['toc'] = m[it['toc']][0]
            gmoved += 1
    print('gold: %d פריטים, %d הועברו' % (len(gold['items']), gmoved))
    if not a.apply:
        print('(דוח בלבד — --apply כותב)')
        return
    # קבצי המועמדים והסריקה: המטא שהבנייה קוראת (אחרי המטמונים, שנזקקו למטא הישן).
    for path in CANDS:
        if not os.path.exists(path):
            continue
        data = json.load(open(path, encoding='utf-8'))
        why = remap_units(con, data['units'])
        meta_file = path.endswith('cache-meta.json')       # common.save_json: indent=0, ממוין
        json.dump(data, open(path, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False,
                  indent=0 if meta_file else None, sort_keys=meta_file)
        print('%s: %s' % (os.path.relpath(path, HERE), ', '.join('%s=%d' % kv for kv in sorted(why.items()))))
    if os.path.exists(SCAN):
        scan = json.load(open(SCAN, encoding='utf-8'))
        secs = [(b, sec) for b in scan['books'] for sec in b.get('sections', [])]
        units = [{'toc': sec['id'], 'title': b['title'], 'head': sec['head'], 'index': sec['line']}
                 for b, sec in secs]
        why = remap_units(con, units)
        for (_, sec), u in zip(secs, units):
            sec['id'], sec['line'] = u['toc'], u['index']
        json.dump(scan, open(SCAN, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False)
        print('library-scan.json: %s' % ', '.join('%s=%d' % kv for kv in sorted(why.items())))
    for path, data in ((CACHE, cache2), (NIDON, nidon2), (GOLD, gold)):
        with open(path, 'w', encoding='utf-8', newline='\n') as out:
            json.dump(data, out, ensure_ascii=False, indent=0 if path != GOLD else 0,
                      sort_keys=(path == CACHE))
            out.write('\n')
    print('נכתב.')


if __name__ == '__main__':
    main()
