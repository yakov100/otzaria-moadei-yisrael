# -*- coding: utf-8 -*-
"""אימות מקורות הגרף: מה שהגרף הביא בעצמו — גמרא וראשונים דרך גשר (עין משפט,
מסורת הש"ס) ומפרשים על שורות העוגן — נכנס לקטלוג בלי שמישהו קרא אותו. השער
היחיד היה בדיקת מילים בחלון שורות, והיא נכשלה (חגיגה טו: ב"גדולת יום הגשמים",
5.10.2026). כאן סוכן קורא כל קטע כזה שיכול להיות מוצג ופוסק אם הוא דן בעניין.

המפתח של קטע אינו מזהה toc ולא מספר שורה — שניהם מתחלפים כשאוצריא מייבאת
ספר מחדש — אלא (ספר, עניין, כותרת הסעיף, פתיחת השורה הראשונה).
"""

import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))              # _dev/verify
DEV = os.path.dirname(HERE)
sys.path.insert(0, DEV)

PROMPT_VERSION = 1
CACHE = os.path.join(HERE, 'cache.json')
RESULTS = ('yes', 'partial', 'no')
# כמה קטעים לכל עניין נשלחים לקריאה: פי שניים ממכסת התצוגה (emit CAP), כדי
# שאחרי פסילות יישאר ממה למלא.
PER_TOPIC = {'makor': 12, 'mefarshim': 24}
TEXT_CHARS = 1200
HEAD_CHARS = 80


def norm(text):
    text = re.sub(r'<[^>]+>', ' ', text or '').replace('&nbsp;', ' ')
    text = re.sub(r'[֑-ׇ]', '', text)          # ניקוד וטעמים
    return re.sub(r'\s+', ' ', text).strip()


def key(title, topic, head, first_line):
    s = '%s|%s|%s|%s' % (re.sub(r'\s+', ' ', title or '').strip(), topic,
                         re.sub(r'\s+', ' ', head or '').strip(), norm(first_line)[:HEAD_CHARS])
    return hashlib.sha1(s.encode('utf-8')).hexdigest()[:12]


def wanted(p):
    """קטע שנכנס לאימות: מקור גרף שלא נקרא — גשר, או מפרש."""
    return p.get('origin') == 'graph' and (p.get('via') == 'bridge' or p.get('kind') == 'mefarshim')


def group_of(p):
    return 'mefarshim' if p.get('kind') == 'mefarshim' else 'makor'


def choose(topics_out, only=None, shown=None, shown_only=False):
    """{עניין: [קטעים]} לקריאה: עד PER_TOPIC לכל קבוצה לפי ציון יורד, ובנוסף כל קטע
    שהתצוגה בוחרת בפועל. `shown(topic)` מחזיר את {(bookId, index)} שהקטלוג מציג.
    בלי זה קטע בציון נמוך מוצג בלי שנקרא: התצוגה מדלגת על ספר שכבר נתן שני מקורות
    (MAX_PER_BOOK) ויורדת מתחת ל-PER_TOPIC המובילים (12.11.2026: ארבעה מפרשים
    ב"זמן בדיקת חמץ וברכתה", בהם ברכת אירוסין וקרבנות).
    `shown_only`: רק מה שמוצג — לסבבי הסגירה, כשהזנב שאינו מוצג כבר אינו מעניין."""
    chosen = {}
    for t in topics_out['topics']:
        if only and t['moed'] not in only:
            continue
        on_display = shown(t) if shown else set()
        per = {}
        for p in sorted(t['sources'], key=lambda p: -p['score']):
            if not wanted(p):
                continue
            g = group_of(p)
            displayed = (p['bookId'], p['index']) in on_display
            if (shown_only and not displayed) or (per.get(g, 0) >= PER_TOPIC[g] and not displayed):
                continue
            per[g] = per.get(g, 0) + 1
            chosen.setdefault(t['id'], []).append(dict(p, topic=t['id']))
    return chosen


def load_json(path, default=None):
    if not os.path.exists(path):
        return {} if default is None else default
    return json.load(open(path, encoding='utf-8'))


def save_json(path, data):
    with open(path, 'w', encoding='utf-8', newline='\n') as out:
        json.dump(data, out, ensure_ascii=False, indent=0, sort_keys=True)
        out.write('\n')


def verdict_ok(v, topic_ids):
    if not isinstance(v, dict) or v.get('r') not in RESULTS:
        return False
    if v.get('conf') not in (1, 2, 3):
        return False
    t = v.get('t')
    return t is None or t in topic_ids


def first_lines(con, p, limit=TEXT_CHARS):
    """(השורה הראשונה של הקטע, טקסט הקטע) מהמאגר."""
    rows = con.execute('SELECT content FROM line WHERE bookId = ? AND lineIndex >= ? '
                       'AND lineIndex < ? ORDER BY lineIndex',
                       (p['bookId'], p['index'], p['index'] + max(1, p.get('lines', 1)))).fetchall()
    parts = [norm(r[0]) for r in rows]
    first = parts[0] if parts else ''
    return first, ' '.join(x for x in parts if x)[:limit]


def apply(found, cache, moed_of, con=None, keys=None):
    """מחיל פסקי אימות על קטעי הגרף. `keys`: {id(p): key} מוכן, או con לחישוב.
    'no' בביטחון 2–3 → הקטע נופל; 'partial' → הציון נחתך מתחת לסף התצוגה;
    t של עניין אח (אותו מועד) → הקטע עובר אליו. מחזיר (קטעים, ספירות)."""
    from topicgraph.selection import AMBIGUOUS_MAX
    out, stats = [], {'checked': 0, 'dropped': 0, 'partial': 0, 'moved': 0, 'kept': 0, 'unread': 0}
    for p in found:
        if not wanted(p):
            out.append(p)
            continue
        k = keys.get(id(p)) if keys else key(p['book'], p['topic'], p.get('head', ''),
                                            first_lines(con, p)[0])
        v = cache.get(k)
        if not v:
            stats['unread'] += 1
            out.append(p)
            continue
        stats['checked'] += 1
        r, t = v['r'], v.get('t')
        # עניין אח: הסוכנים כתבו גם "no + t" (לא כאן, אלא שם) וגם "yes + t" (הפסק על
        # העניין החדש) — בשני המקרים הקטע שייך ל-t, והוא עובר לשם כ"כן".
        if t and t != p['topic'] and moed_of.get(t) == moed_of.get(p['topic']):
            p = dict(p, topic=t)
            stats['moved'] += 1
            if r == 'no':
                r = 'yes'
        if r == 'no' and v.get('conf', 1) >= 2:
            stats['dropped'] += 1
            continue
        if r == 'partial' or (r == 'no' and v.get('conf', 1) < 2):
            p = dict(p, score=min(p['score'], AMBIGUOUS_MAX), ambiguous='verify')
            stats['partial'] += 1
        else:
            stats['kept'] += 1
        p['verified'] = r
        out.append(p)
    return out, stats
