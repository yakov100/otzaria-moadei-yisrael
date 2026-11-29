# -*- coding: utf-8 -*-
"""
סורק את כל ספריית אוצריא (seforim.db) ומחפש בה מקורות על המועדים.

זה השלב האיטי (דקות ארוכות על כל הספרייה), ולכן הוא רק **סופר** ושומר את
הספירות ל-`library-scan.json`. ההחלטה מה נכנס למאגר — הספים, הכיסוי,
הקבוצה והסוג — נעשית ב-`emit-library-js.py`, שרץ בשניות ואפשר לכייל אותו
שוב ושוב בלי לסרוק מחדש.

לכל ספר נשמר:
  - אילו מועדים מוזכרים בכותרת הספר (פגיעה חזקה: הספר כולו עוסק במועד);
  - לכל סעיף בתוכן העניינים: הכותרת שלו, השורה שבה הוא מתחיל, ההורה שלו,
    האם הכותרת ייחודית בספר, כמה תווים יש בו (כולל תתי-סעיפים), ולכל מועד
    כמה פעמים הוא מוזכר בכותרת ובטקסט המלא של הסעיף;
  - אותם סכומים לספר כולו.

הספרייה נפתחת לקריאה בלבד. טקסט הספרים עצמו לא נשמר ולא מודפס — רק ספירות
וכותרות.

מאז 23.9.2026 הספירות הן לפי **יחידת סעיף** (topicgraph/sections.py): פסקאות
קטנות מ-1,500 תווים מצטרפות לסעיף שמעליהן, וכל יחידה נושאת גם את ספירות
כותרות האבות שלה (pathHits). `--legacy` מחזיר את הסריקה הישנה (גלגול לאבות).

שימוש: python _dev/scan-library.py [--db PATH] [--out PATH] [--limit N] [--legacy]
"""

import argparse
import bisect
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moed_terms as mt  # noqa: E402
from topicgraph import library, sections  # noqa: E402

DB = library.DB
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'library-scan.json')

# קטגוריות שאין טעם לסרוק: מילונים, ספרות עזר ודפי התוכנה. אזכור של "פסח"
# במילון אינו מקור על פסח.
SKIP_TOP = {'מילונים וספרי יעץ', 'ספרות עזר', 'אודות התוכנה'}

# סעיף נשמר ב-JSON רק אם יש בו לפחות כך אזכורים למועד כלשהו (בטקסט או
# בכותרת) — כדי שהקובץ לא יתנפח בסעיפים שאין בהם כלום.
KEEP_MIN = 2


def categories(con):
    rows = con.execute('SELECT id, parentId, title FROM category').fetchall()
    parent = {i: p for i, p, _ in rows}
    title = {i: t for i, _, t in rows}

    def path(cid):
        out = []
        while cid is not None and cid in title:
            out.append(title[cid])
            cid = parent[cid]
        return list(reversed(out))
    return path


def scan_book(con, book_id):
    """ספירות לפי יחידת סעיף (topicgraph/sections.py): כל שורה נספרת בערך שלה
    (`line_toc`), ופסקאות קטנות מצטרפות לסעיף שמעליהן. לכל יחידה נשמרות גם
    ספירות הכותרת שלה (headHits) ושל כותרות האבות (pathHits)."""
    us = sections.units(con, book_id)
    own = {}                                   # ערך → {מועד: אזכורים} בשורותיו שלו
    total_chars, total_hits = 0, {}
    for toc, content in con.execute(
            'SELECT lt.tocEntryId, l.content FROM line l '
            'LEFT JOIN line_toc lt ON lt.lineId = l.id WHERE l.bookId = ?', (book_id,)):
        text = mt.normalize(content or '')
        total_chars += len(text)
        hits = mt.count_moadim(text, True)
        if not hits:
            continue
        for k, v in hits.items():
            total_hits[k] = total_hits.get(k, 0) + v
        if toc in us:
            h = own.setdefault(toc, {})
            for k, v in hits.items():
                h[k] = h.get(k, 0) + v

    heads = {}
    for u in us.values():
        heads[u['head']] = heads.get(u['head'], 0) + 1

    agg = {}
    for u in us.values():
        if not u['lines']:
            continue
        unit, flag = sections.unit_of(us, u['toc'])
        a = agg.get(unit)
        if a is None:
            w = us[unit]
            path_hits = {}
            for h in sections.path_of(us, unit, depth=9):
                for k, v in mt.count_moadim(h).items():
                    path_hits[k] = path_hits.get(k, 0) + v
            a = agg[unit] = {
                'id': unit, 'parent': w['parent'], 'level': w['level'], 'line': w['index'],
                'head': w['head'], 'unique': heads.get(w['head'], 0) == 1,
                'chars': 0, 'lines': 0, 'hits': {}, 'headHits': mt.count_moadim(w['head']),
                'pathHits': path_hits, 'flag': flag, 'members': 0,
            }
        a['chars'] += u['chars']
        a['lines'] += u['lines']
        a['members'] += 1
        for k, v in own.get(u['toc'], {}).items():
            a['hits'][k] = a['hits'].get(k, 0) + v

    kept = [a for a in agg.values()
            if a['headHits'] or a['pathHits'] or max(list(a['hits'].values()) + [0]) >= KEEP_MIN]
    return total_chars, total_hits, kept, len(us)


def scan_book_legacy(con, book_id):
    """הסריקה הישנה (--legacy): סעיף של שורה = הערך העמוק ביותר שמתחיל לפניה,
    והספירות מתגלגלות מהבנים אל האבות."""
    toc = con.execute('''
        SELECT e.id, e.parentId, e.level, l.lineIndex, t.text
        FROM tocEntry e
        JOIN tocText t ON t.id = e.textId
        LEFT JOIN line l ON l.id = e.lineId
        WHERE e.bookId = ?''', (book_id,)).fetchall()

    entries = {}
    for eid, pid, level, li, text in toc:
        head = mt.normalize(text or '').strip()
        entries[eid] = {
            'id': eid, 'parent': pid, 'level': level,
            'line': li if li is not None else -1,
            'head': ' '.join(head.split()),
            'headHits': mt.count_moadim(head, True),
            'chars': 0, 'hits': {},
        }

    # סעיף של שורה = הסעיף העמוק ביותר שמתחיל לפניה. מיון לפי שורה ואחר כך
    # לפי רמה, כך שבשורה שבה מתחילים גם הורה וגם בן, הבן אחרון ולכן נבחר.
    order = sorted((e for e in entries.values() if e['line'] >= 0),
                   key=lambda e: (e['line'], e['level']))
    starts = [e['line'] for e in order]

    total_chars, total_hits = 0, {}
    for li, content in con.execute(
            'SELECT lineIndex, content FROM line WHERE bookId = ? ORDER BY lineIndex',
            (book_id,)):
        text = mt.normalize(content or '')
        n = len(text)
        total_chars += n
        hits = mt.count_moadim(text, True)
        for k, v in hits.items():
            total_hits[k] = total_hits.get(k, 0) + v
        j = bisect.bisect_right(starts, li) - 1
        if j < 0:
            continue
        e = order[j]
        e['chars'] += n
        for k, v in hits.items():
            e['hits'][k] = e['hits'].get(k, 0) + v

    # סכום תתי-סעיפים לתוך ההורים: מהעמוק אל הרדוד.
    for e in sorted(entries.values(), key=lambda e: -(e['level'] or 0)):
        p = entries.get(e['parent'])
        if not p:
            continue
        p['chars'] += e['chars']
        for k, v in e['hits'].items():
            p['hits'][k] = p['hits'].get(k, 0) + v

    heads = {}
    for e in entries.values():
        heads[e['head']] = heads.get(e['head'], 0) + 1

    kept = []
    for e in entries.values():
        if max(list(e['hits'].values()) + list(e['headHits'].values()) + [0]) < KEEP_MIN \
                and not e['headHits']:
            continue
        kept.append({
            'id': e['id'], 'parent': e['parent'], 'level': e['level'],
            'line': e['line'], 'head': e['head'],
            'unique': heads.get(e['head'], 0) == 1,
            'chars': e['chars'], 'hits': e['hits'], 'headHits': e['headHits'],
        })
    return total_chars, total_hits, kept, len(entries)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=DB)
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--legacy', action='store_true',
                    help='ספירות לפי ערכי תוכן העניינים המקוריים, מגולגלות לאבות')
    a = ap.parse_args()

    con = library.connect(a.db)
    path_of = categories(con)
    books = con.execute('SELECT id, title, categoryId, totalLines FROM book ORDER BY id').fetchall()
    if a.limit:
        books = books[:a.limit]

    out, t0, skipped = [], time.time(), 0
    for n, (bid, title, cat, total) in enumerate(books, 1):
        path = path_of(cat)
        if path and path[0] in SKIP_TOP:
            skipped += 1
            continue
        chars, hits, secs, ntoc = (scan_book_legacy if a.legacy else scan_book)(con, bid)
        title_hits = mt.count_moadim(title or '')
        if not hits and not title_hits and not secs:
            continue
        out.append({
            'dbId': bid, 'title': title, 'category': path,
            'chars': chars, 'hits': hits, 'titleHits': title_hits,
            'tocSize': ntoc, 'sections': secs,
        })
        if n % 250 == 0:
            el = time.time() - t0
            print('%d/%d ספרים, %d עם אזכורים, %.0f שניות' % (n, len(books), len(out), el),
                  flush=True)

    json.dump({'db': a.db, 'units': not a.legacy, 'books': out,
               'scanned': len(books) - skipped, 'skipped': skipped},
              open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('נסרקו %d ספרים (דולגו %d); %d עם אזכורים; %.0f שניות → %s'
          % (len(books) - skipped, skipped, len(out), time.time() - t0, a.out))


if __name__ == '__main__':
    main()
