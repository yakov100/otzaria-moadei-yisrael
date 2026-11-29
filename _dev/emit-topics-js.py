# -*- coding: utf-8 -*-
"""
המתאם של התוסף למנוע העניינים: `topics-out.json` → `js/catalog-topics.js`.

המנוע מחזיר לכל עניין אלפי קטעים. כאן:
  - סף ציון לכל השכבות;
  - מכסה רק למקור הדין (קצר, בראש העניין) ולמפרשים (רק הנקודות החמות), ולכל
    היותר MAX_PER_BOOK קטעים מספר אחד בשכבות האלה. הספרים החופשיים (שו"ת,
    למדנות, דרוש) — כל מה שעבר את הסף: מכסה הסתירה מקורות נכונים (25.9.2026:
    recall במוצג 0.48 מול 0.74 בלי מכסה, בלי ירידה בדיוק).

הקובץ נכתב בצורה דחוסה (טבלת ספרים + שורות מספריות) ונפרש למקורות רגילים
בזמן הטעינה, כך שכל שאר התוסף רואה מקור רגיל עם `links[].topic`.

הרצה: python _dev/emit-topics-js.py
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'moadei-yisrael', 'js', 'catalog-topics.js')
sys.path.insert(0, HERE)
from devload import load_script as _load  # noqa: E402
from topicgraph import library  # noqa: E402
from topicgraph.kin import family  # noqa: E402

emitlib = _load('emitlib', 'emit-library-js.py')
buildlib = _load('buildlib', 'build-topics.py')
KIN = buildlib.KIN

MIN_SCORE = 0.45
MAX_PER_BOOK = 2
LAYERS = ['makor', 'shut', 'lomdut', 'drush', 'mefarshim']
# מקור הדין קצר; מפרשים — רק מעט, על הנקודות החמות. שכבה שאינה כאן — בלי מכסה.
CAP = {'makor': 6, 'mefarshim': 12}


WEAK = 3              # עד כמה אזכורים של המועד נחשבים אזכור חלש
MISC_MIN = 3          # עניין "שונות" (content_only) מוצג רק עם כמה מקורות


def keep_topic(t, chosen):
    return bool(chosen) and (not t.get('content_only') or len(chosen) >= MISC_MIN)


def weak_mention(p, own):
    """הסעיף מזכיר את המועד של העניין רק בחולשה, ומועד אחר שולט בו: תשובה
    שעיקרה במקום אחר. דיון חוצה-מועדים של ממש (אזכורים רבים, או ארבע הפניות
    אל מקור הדין) אינו נופל כאן."""
    marks = p.get('marks') or {}
    if p.get('origin') == 'llm' or p.get('kind') != 'free' or not marks or p.get('refs', 1) >= 4:
        return False
    mine = sum(marks.get(m, 0) for m in own)
    other = max([v for m, v in marks.items() if m not in own] or [0])
    return mine <= WEAK and other > 2 * mine or p.get('head', '').startswith('הקדמה')


def pick(sources, own=()):
    out, per_layer, per_book, seen = [], {}, {}, set()
    for p in sources:                      # כבר ממוינים לפי ציון יורד
        if own and weak_mention(p, own):
            continue
        if p['score'] < MIN_SCORE:
            break
        # אותו מקום פעמיים באותו עניין (שני קטעי גשר שטיפסו ליחידה אחת) — פעם אחת.
        if (p['bookId'], p['index']) in seen:
            continue
        seen.add((p['bookId'], p['index']))
        cap = CAP.get(p['layer'])
        if cap is not None and (per_layer.get(p['layer'], 0) >= cap
                                or per_book.get(p['bookId'], 0) >= MAX_PER_BOOK):
            continue
        per_layer[p['layer']] = per_layer.get(p['layer'], 0) + 1
        if cap is not None:
            per_book[p['bookId']] = per_book.get(p['bookId'], 0) + 1
        out.append(p)
    return out


def categories(con):
    rows = con.execute('SELECT id, parentId, title FROM category').fetchall()
    parent = {i: p for i, p, _ in rows}
    title = {i: t for i, _, t in rows}
    book_cat = dict(con.execute('SELECT id, categoryId FROM book'))

    def path(book_id):
        cid, out = book_cat.get(book_id), []
        while cid is not None and cid in title:
            out.append(title[cid])
            cid = parent[cid]
        return out
    return path


HEADER = """/* ===========================================================================
   עניינים ומקורותיהם — נוצר אוטומטית ממנוע העניינים (_dev/topicgraph).

   כל מועד מתחלק לקבוצות, וכל קבוצה לעניינים ("גובה הסוכה", "לולב הגזול").
   לכל עניין הקטעים המדויקים שדנים בו, מכל הספרייה, לפי גרף הקישורים של
   אוצריא. לא מראי המקומות שעל הסדר (מפרשי הדף, נושאי הכלים) אלא מה שאינו
   על הסדר: תשובות בספרי שו"ת, מערכות למדניות ודרשות שדנות בעניין.

   לא לערוך ביד. העניינים עצמם נערכים ב-_dev/topics/moadim.json, ואחר כך:
       python _dev/build-topics.py && python _dev/emit-topics-js.py

   הנתונים דחוסים: B = שמות הספרים, ובכל שורה
       [ספר, שורת פתיחה, כותרת הסעיף, שכבה, סוג, ציון×100, מזהה]
   והם נפרשים כאן למקורות רגילים, עם `origin: 'scan'` ו-`links[].topic`.
   עניין עם `also` מוצג גם במועד ובקבוצה שבו, באותו מזהה ובאותם מקורות.
=========================================================================== */
'use strict';

(function () {
"""

FOOTER = r"""
  var C = window.CENTRAL_CATALOG;
  C.topics = TOPICS.slice();
  TOPICS.forEach(function (t) {
    var also = t.also || [];
    also.forEach(function (a) {
      C.topics.push({ id: t.id, name: t.name, moed: a.moed, group: a.group });
    });
    (ROWS[t.id] || []).forEach(function (r) {
      var type = TYPES[r[4]];
      C.sources.push({
        id: 'tg-' + r[6], kind: 'book', origin: 'scan',
        // bookId הוא השם המדויק שבמאגר (reader.openBook דורש אותו); לתצוגה בלי רווח סופי/כפול.
        title: B[r[0]].trim().replace(/\s+/g, ' '), bookId: B[r[0]], ref: r[2], index: r[1], nidon: r[7] || '',
        layer: LAYERS[r[3]], score: r[5] / 100,
        links: [{ moed: t.moed, group: t.group, type: type, topic: t.id }].concat(also.map(function (a) {
          return { moed: a.moed, group: a.group, type: type, topic: t.id };
        }))
      });
    });
  });
})();
"""


def anchor_nidon(anchors, p):
    """נידון שנכתב על העוגן עצמו. עוגן לסעיף (`seif`) יושב בסימן רחב, והנידון
    שבמטמון הוא של הסימן כולו — לא של הסעיף שבגללו העניין מעוגן שם."""
    if p.get('via') != 'anchor':
        return None
    for a in anchors:
        if a.get('nidon') and a['book'] == p['book'] and a.get('from') == p['head']:
            return a['nidon']
    return None


def main():
    data = json.load(open(os.path.join(HERE, 'topics-out.json'), encoding='utf-8'))
    # העוגנים מהאונטולוגיה ולא מהפלט: נידון שנערך בעוגן נכנס בלי בנייה מחדש.
    onto = json.load(open(os.path.join(HERE, 'topics', 'moadim.json'), encoding='utf-8'))['topics']
    anchors = {t['id']: t['anchors'] for t in onto}
    also = {t['id']: t['also'] for t in onto if t.get('also')}
    con = library.connect()
    path_of = categories(con)
    nidon_path = os.path.join(HERE, 'nidon.json')
    nidon = json.load(open(nidon_path, encoding='utf-8')) if os.path.exists(nidon_path) else {}
    nx = _load('nidon_extract', 'nidon-extract.py')
    memo = {}

    books, types, rows, topics, total = {}, {}, {}, [], 0
    for t in data['topics']:
        chosen = pick(t['sources'], family(t['moed'], KIN))
        if not keep_topic(t, chosen):
            continue
        topics.append({'id': t['id'], 'name': t['name'], 'moed': t['moed'], 'group': t['group']})
        if also.get(t['id']):
            topics[-1]['also'] = also[t['id']]
        out = []
        for p in chosen:
            b = books.setdefault(p['book'], len(books))
            ty = types.setdefault(emitlib.type_for(path_of(p['bookId'])), len(types))
            sid = hashlib.sha1(('%s|%d|%s' % (p['book'], p['index'], t['id']))
                               .encode('utf-8')).hexdigest()[:9]
            row = [b, p['index'], ' '.join(p['head'].split()), LAYERS.index(p['layer']), ty,
                   int(round(p['score'] * 100)), sid]
            # שורת הנידון (nidon-merge.py), לפי הסעיף — או לפי השורה, כשהמקור נכנס בשורה
            # שבאמצע סעיף ארוך: הנידון של פתיחת הסעיף עוסק שם בדבר אחר, ועדיף בלי
            # נידון מאשר נידון מטעה. בלי נידון — השורה נשארת קצרה.
            text = (anchor_nidon(anchors.get(t['id'], ()), p)
                    or nidon.get(nx.source_key(con, p, memo, nidon)[0]))
            if text:
                row.append(text)
            out.append(row)
        rows[t['id']] = out
        total += len(out)

    dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(',', ':'))
    js = (HEADER +
          '  var LAYERS = %s;\n' % dump(LAYERS) +
          '  var TYPES = %s;\n' % dump(sorted(types, key=types.get)) +
          '  var B = %s;\n' % dump(sorted(books, key=books.get)) +
          '  var TOPICS = %s;\n' % dump(topics) +
          '  var ROWS = {\n' +
          ',\n'.join('    %s: %s' % (json.dumps(k), dump(v)) for k, v in rows.items()) +
          '\n  };\n' + FOOTER)
    open(OUT, 'w', encoding='utf-8', newline='\n').write(js)
    print('%d עניינים, %d מקורות, %d ספרים, %.0fKB → %s'
          % (len(topics), total, len(books), len(js.encode('utf-8')) / 1024, OUT))


if __name__ == '__main__':
    main()
