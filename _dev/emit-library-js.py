# -*- coding: utf-8 -*-
"""
הופך את ספירות הסריקה (`library-scan.json`, מ-scan-library.py) למקורות
במאגר: `moadei-yisrael/js/catalog-library.js`, ודוח `library-scan-report.txt`.

שלוש דרגות, מהחזקה לחלשה, ולכל (ספר, מועד) נלקחת החזקה ביותר שיש:
  1. **כותרת הספר** מזכירה את המועד, או שהספר כולו צפוף באזכורים שלו
     → הספר כולו, נפתח בתחילתו.
  2. **כותרת בתוכן העניינים** מזכירה את המועד ("הלכות פסח", "דרוש לחנוכה")
     → אותו סעיף. רק הסעיף העליון: אם גם ההורה שלו מזכיר את המועד, ההורה נבחר.
  3. **טקסט מלא**: סעיף שעוסק במועד ולא רק מזכיר אותו — לפחות MIN_HITS
     אזכורים וגם צפיפות של MIN_DENSITY לאלף תווים. שוב רק העליון שעובר.

מקור מהסריקה נפתח בשורה שבה הסעיף מתחיל (`index`), ולא לפי `ref`: כותרות
סעיפים חוזרות על עצמן בספר ("פרק א" בכל חלק), ו-ref עמום נפתח במקום הראשון.
כותרת הסעיף היא ה-`title` של המקור, וה-`ref` ריק.

הרצה: python _dev/emit-library-js.py [--scan PATH] [--out PATH]
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import moed_terms as mt  # noqa: E402
from topicgraph import library  # noqa: E402

JS_DIR = os.path.join(ROOT, 'moadei-yisrael', 'js')

# --- ספים. כוילו לפי הדוח; ראה README.
MIN_HITS = 8          # אזכורים לפחות בסעיף
MIN_DENSITY = 1.5     # אזכורים לאלף תווים
BOOK_MIN_HITS = 25    # הספר כולו עוסק במועד
BOOK_DENSITY = 1.5
MAX_SECTIONS = 3      # סעיפים לכל (ספר, מועד) בטקסט המלא
MAX_HEADINGS = 6      # סעיפים לכל (ספר, מועד) לפי כותרת

# סוג תוכן לפי מסלול הקטגוריות של הספר. הבדיקה מהספציפי לכללי: דרשות על
# התנ"ך הן דרשות ולא פרשנות.
TYPE_BY_CATEGORY = [
    ('דרשות ודרושים', 'drashot'), ('דרוש', 'drashot'),
    ('סדר התפילה', 'tefila'), ('חסידות', 'chasidut'),
    ('ספרי מוסר', 'machshava'), ('מחשבת ישראל', 'machshava'), ('קבלה', 'machshava'),
    ('תלמוד בבלי', 'sugyot'), ('תלמוד ירושלמי', 'sugyot'), ('משנה', 'sugyot'),
    ('תוספתא', 'sugyot'), ('הלכה', 'halacha'), ('שו״ת', 'halacha'),
    ('מדרש', 'parshanut'), ('תנ״ך', 'parshanut'),
]


def type_for(category):
    for name, t in TYPE_BY_CATEGORY:
        if name in category:
            return t
    return 'likutim'


def load_catalog():
    """המאגר המצורף כ-JSON, דרך node — אותו קוד שהתוסף עצמו מריץ."""
    js = ("global.window={};"
          "require(%r);require(%r);"
          "process.stdout.write(JSON.stringify(window.CENTRAL_CATALOG))"
          % (os.path.join(JS_DIR, 'catalog.js'), os.path.join(JS_DIR, 'catalog-sources.js')))
    out = subprocess.run(['node', '-e', js], capture_output=True, check=True).stdout
    return json.loads(out.decode('utf-8'))


def density(hits, chars):
    return hits * 1000.0 / chars if chars else 0.0


def pick_for_book(book, moadim):
    """[(moed, level, section|None, score)] לספר אחד."""
    picks = []
    secs = {s['id']: s for s in book['sections']}

    def ancestors(s):
        p = secs.get(s['parent'])
        while p:
            yield p
            p = secs.get(p['parent'])

    for moed in moadim:
        hits = book['hits'].get(moed, 0)
        if book['titleHits'].get(moed) or (
                hits >= BOOK_MIN_HITS and density(hits, book['chars']) >= BOOK_DENSITY):
            picks.append((moed, 'book', None, hits + 1000))
            continue

        heads = [s for s in secs.values() if s['headHits'].get(moed)]
        heads = [s for s in heads if not any(a['headHits'].get(moed) for a in ancestors(s))]
        heads.sort(key=lambda s: -s['hits'].get(moed, 0))
        chosen = heads[:MAX_HEADINGS]
        for s in chosen:
            picks.append((moed, 'toc', s, s['hits'].get(moed, 0) + 100))

        def ok(s):
            h = s['hits'].get(moed, 0)
            return h >= MIN_HITS and density(h, s['chars']) >= MIN_DENSITY

        covered = {s['id'] for s in chosen}
        # סעיף שאחד מצאצאיו נבחר לפי כותרת אינו נבחר שוב כמעטפת שלו.
        holds_covered = {a['id'] for c in chosen for a in ancestors(c)}
        text = [s for s in secs.values()
                if ok(s) and s['id'] not in covered and s['id'] not in holds_covered
                and not any(ok(a) or a['id'] in covered for a in ancestors(s))]
        text.sort(key=lambda s: -s['hits'].get(moed, 0))
        for s in text[:MAX_SECTIONS]:
            picks.append((moed, 'text', s, s['hits'][moed]))
    return picks


def raw_heads(db, ids):
    """כותרות הסעיפים כפי שהן בספרייה (בלי HTML), לתצוגה."""
    if not ids:
        return {}
    con = library.connect(db)
    out = {}
    ids = list(ids)
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        q = ('SELECT e.id, t.text FROM tocEntry e JOIN tocText t ON t.id = e.textId '
             'WHERE e.id IN (%s)' % ','.join('?' * len(chunk)))
        for eid, text in con.execute(q, chunk):
            out[eid] = ' '.join(re.sub(r'<[^>]*>', ' ', text or '').split())
    return out


def stable_id(title, index, moed):
    h = hashlib.sha1(('%s|%s|%s' % (title, index, moed)).encode('utf-8')).hexdigest()
    return 'lib-' + h[:10]


BACKSLASH, QUOTE = chr(92), chr(39)


def js_string(s):
    return QUOTE + s.replace(BACKSLASH, BACKSLASH * 2).replace(QUOTE, BACKSLASH + QUOTE) + QUOTE


HEADER = """/* ===========================================================================
   מקורות מתוך ספריית אוצריא — שכבת הסריקה.

   נוצר אוטומטית מ-_dev/scan-library.py ו-_dev/emit-library-js.py, שסורקים
   את כל ספרי הספרייה (כותרות, תוכן עניינים וטקסט מלא) ומחפשים סעיפים
   שעוסקים במועד. לא לערוך ביד: תיקון הולך לסקריפטים, ואחריו הרצה מחדש.

   מקור כאן נושא `index` — השורה שבה הסעיף מתחיל — ונפתח בה, ולא `ref`: כותרות
   חוזרות בספר, ו-ref עמום נפתח במקום הראשון. `title` הוא כותרת הסעיף.
   `origin: 'scan'` מבדיל את המקורות האלה מהמאגר שנערך ביד.
=========================================================================== */
'use strict';

window.CENTRAL_CATALOG.sources.push(
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scan', default=os.path.join(HERE, 'library-scan.json'))
    ap.add_argument('--out', default=os.path.join(JS_DIR, 'catalog-library.js'))
    ap.add_argument('--report', default=os.path.join(HERE, 'library-scan-report.txt'))
    a = ap.parse_args()

    scan = json.load(open(a.scan, encoding='utf-8'))
    cat = load_catalog()
    groups = {m['id']: [g['id'] for g in m.get('groups', [])] for m in cat['moadim']}
    names = {m['id']: m['name'] for m in cat['moadim']}
    types = {t['id'] for t in cat['types']}

    # מה שכבר במאגר הידני: (ספר, מועד) שלם, כדי לא להוסיף כפילות.
    manual = set()
    for s in cat['sources']:
        if s.get('kind') == 'book':
            for l in s.get('links', []):
                manual.add((mt.normalize(s['bookId']), l['moed']))

    picks = []
    for book in scan['books']:
        for moed, level, sec, score in pick_for_book(book, groups):
            if (mt.normalize(book['title']), moed) in manual:
                continue
            picks.append((book, moed, level, sec, score))

    heads = raw_heads(scan['db'], {sec['id'] for _, _, _, sec, _ in picks if sec})

    # מקור אחד לכל (ספר, שורה), עם קשר לכל מועד שנמצא בו.
    by_place = {}
    for book, moed, level, sec, score in picks:
        index = sec['line'] if sec else 0
        key = (book['title'], index)
        head = heads.get(sec['id'], sec['head']) if sec else ''
        src = by_place.setdefault(key, {
            'book': book, 'index': index, 'head': head, 'links': [], 'score': 0,
            'level': level,
        })
        t = type_for(book['category'])
        if t not in types:
            t = 'likutim'
        g = mt.group_for(moed, head or book['title'], groups[moed])
        if g is None:
            continue
        src['links'].append({'moed': moed, 'group': g, 'type': t})
        src['score'] = max(src['score'], score)

    sources = sorted((s for s in by_place.values() if s['links']),
                     key=lambda s: (-s['score'], s['book']['title']))

    lines = [HEADER]
    for s in sources:
        # השורה מציגה את הכותרת ומתחתיה את שם הספר (bookId · ref), ולכן הכותרת
        # היא שם הסעיף בלבד וה-ref ריק — אחרת שם הסעיף מופיע פעמיים.
        title = s['head'] or s['book']['title']
        links = ', '.join('{ moed: %s, group: %s, type: %s }'
                          % (js_string(l['moed']), js_string(l['group']), js_string(l['type']))
                          for l in s['links'])
        lines.append('  { id: %s, kind: \'book\', origin: \'scan\', title: %s,\n'
                     '    bookId: %s, ref: %s, index: %d,\n    links: [%s] },\n'
                     % (js_string(stable_id(s['book']['title'], s['index'], s['links'][0]['moed'])),
                        js_string(title), js_string(s['book']['title']),
                        js_string(''), s['index'], links))
    if len(lines) > 1:
        lines[-1] = lines[-1].rstrip(',\n') + '\n'
    lines.append(');\n')
    open(a.out, 'w', encoding='utf-8', newline='\n').write(''.join(lines))

    # --- דוח: מספרים וכותרות בלבד.
    per_moed, per_level, per_type, top = {}, {}, {}, {}
    for s in sources:
        for l in s['links']:
            per_moed[l['moed']] = per_moed.get(l['moed'], 0) + 1
            per_type[l['type']] = per_type.get(l['type'], 0) + 1
            top.setdefault(l['moed'], {})
            top[l['moed']][s['book']['title']] = top[l['moed']].get(s['book']['title'], 0) + 1
        per_level[s['level']] = per_level.get(s['level'], 0) + 1
    r = ['סריקת הספרייה: %d ספרים נסרקו, %d עם אזכורים'
         % (scan['scanned'], len(scan['books'])),
         'ספים: MIN_HITS=%d MIN_DENSITY=%.1f BOOK_MIN_HITS=%d BOOK_DENSITY=%.1f '
         'MAX_SECTIONS=%d MAX_HEADINGS=%d'
         % (MIN_HITS, MIN_DENSITY, BOOK_MIN_HITS, BOOK_DENSITY, MAX_SECTIONS, MAX_HEADINGS),
         'מקורות: %d (קשרים: %d)' % (len(sources), sum(per_moed.values())),
         'לפי דרגה: ' + ', '.join('%s=%d' % kv for kv in sorted(per_level.items())),
         'לפי סוג: ' + ', '.join('%s=%d' % kv for kv in sorted(per_type.items())),
         '']
    for m in groups:
        r.append('%-22s %5d  %s' % (m, per_moed.get(m, 0), names[m]))
    r.append('')
    for m in groups:
        books = sorted(top.get(m, {}).items(), key=lambda kv: -kv[1])[:20]
        r.append('== %s (%s): %s' % (names[m], m, ' | '.join('%s ×%d' % b for b in books)))
    open(a.report, 'w', encoding='utf-8', newline='\n').write('\n'.join(r) + '\n')
    print('%d מקורות → %s' % (len(sources), a.out))


if __name__ == '__main__':
    main()
