# -*- coding: utf-8 -*-
"""יחידת סעיף אחידה: הסעיף שבו מודדים, מסווגים ומציגים מקור.

הספרייה מחלקת ספרים לתוכן עניינים בעומק שונה: בשו"ת "סימן" הוא סעיף שלם, אבל
בספרי חסידות ומוסר כל פסקה היא ערך בתוכן העניינים, ואלפי "סעיפים" קטנים
מ-1,500 תווים אינם דיון שאפשר להציג לבדו (ואף לא לנסח לו נידון). לכן:

  יחידה = הערך העמוק ביותר בתוכן העניינים שכל השורות שלו (`line_toc`) יחד עם
  צאצאיו מגיעים ל-MIN_UNIT תווים, ובלבד שאינו עולה על MAX_UNIT. פסקה קטנה
  מטפסת לאב שלה; אב שהוא כבר ספר שלם אינו יחידה, והפסקה נשארת "זעירה".

  חברי היחידה = הערך עצמו וכל הצאצאים שטיפסו אליו. צאצא שהוא יחידה לעצמו
  (מגיע ל-MIN_UNIT) אינו חבר, והטקסט שלו אינו נספר פעמיים.

הגרף, הפרופילים, המועמדים והנידונים מדברים על אותו מזהה יחידה, וקוראים את
הטקסט שלה דרך `lines()` — כך מקור אחד הוא סעיף שלם אחד. הספרייה נפתחת
לקריאה בלבד; המודול אינו מדפיס טקסט.
"""

from .ontology import norm_head

MIN_UNIT = 1500      # תווים: פחות מזה — פסקה, ומטפסים לאב
MAX_UNIT = 80000     # תווים: יותר מזה — ספר או חלק, לא יחידה


def units(con, book_id):
    """{tocEntryId: {toc, parent, children, level, head, index, chars, lines, sub_chars,
    sub_lines}} לכל ערך בתוכן העניינים של הספר. `chars`/`lines` — השורות של הערך
    עצמו (לפי `line_toc`); `sub_*` — כולל הצאצאים. `index` — שורת הפתיחה (-1 בלי שורות)."""
    out = {}
    for eid, pid, level, text, li in con.execute('''
            SELECT e.id, e.parentId, e.level, t.text, l.lineIndex FROM tocEntry e
            JOIN tocText t ON t.id = e.textId LEFT JOIN line l ON l.id = e.lineId
            WHERE e.bookId = ?''', (book_id,)):
        out[eid] = {'toc': eid, 'parent': pid, 'children': [], 'level': level or 0,
                    'head': norm_head(text), 'index': li if li is not None else -1,
                    'chars': 0, 'lines': 0}
    for toc, n, chars, first in con.execute('''
            SELECT lt.tocEntryId, COUNT(*), COALESCE(SUM(l.charCount), 0), MIN(l.lineIndex)
            FROM line l JOIN line_toc lt ON lt.lineId = l.id
            WHERE l.bookId = ? GROUP BY lt.tocEntryId''', (book_id,)):
        u = out.get(toc)
        if u is None:
            continue
        u['chars'], u['lines'] = chars, n
        if u['index'] < 0:
            u['index'] = first
    for u in out.values():
        u['sub_chars'], u['sub_lines'] = u['chars'], u['lines']
        p = out.get(u['parent'])
        if p is not None:
            p['children'].append(u['toc'])
    for u in sorted(out.values(), key=lambda u: -u['level']):
        p = out.get(u['parent'])
        if p is not None:
            p['sub_chars'] += u['sub_chars']
            p['sub_lines'] += u['sub_lines']
    return out


def unit_of(units, toc):
    """(מזהה היחידה של הערך, דגל): '' רגיל, 'tiny' נשאר קטן מ-MIN_UNIT,
    'huge' גדול מ-MAX_UNIT, 'unknown' אין ערך כזה."""
    u = units.get(toc)
    if u is None:
        return toc, 'unknown'
    while u['sub_chars'] < MIN_UNIT:
        p = units.get(u['parent'])
        if p is None or p['sub_chars'] > MAX_UNIT:
            break
        u = p
    if u['sub_chars'] < MIN_UNIT:
        return u['toc'], 'tiny'
    if u['sub_chars'] > MAX_UNIT:
        return u['toc'], 'huge'
    return u['toc'], ''


def members(units, toc):
    """מזהי הערכים שמרכיבים את היחידה: היא עצמה וכל צאצא שטיפס אליה."""
    out, stack = [], [toc]
    while stack:
        t = stack.pop()
        u = units.get(t)
        if u is None:
            continue
        out.append(t)
        # לתוך אב ענק אין טיפוס (unit_of), ולכן גם הפסקאות שלו אינן חברות בו.
        if u['sub_chars'] <= MAX_UNIT:
            stack.extend(c for c in u['children'] if units[c]['sub_chars'] < MIN_UNIT)
    return out


def path_of(units, toc, depth=2):
    """כותרות האבות של הערך, מהקרוב לרחוק, בלי שורש הספר (רמה 0 בלי אב)."""
    out, u = [], units.get(toc)
    while u is not None and len(out) < depth:
        u = units.get(u['parent'])
        if u is None or (u['parent'] is None and u['level'] == 0):
            break
        out.append(u['head'])
    return out


_UNITS = {}          # (חיבור, ספר) → units, למי שקורא סעיף אחר סעיף (נידונים, ביקורת)


def book_units(con, book_id):
    key = (id(con), book_id)
    u = _UNITS.get(key)
    if u is None:
        u = _UNITS[key] = units(con, book_id)
    return u


def unit_chars(units, toc):
    """תווי היחידה: הערך וחבריו (לא צאצאים שהם יחידות לעצמם)."""
    return sum(units[t]['chars'] for t in members(units, toc))


def lines(con, toc, limit=None):
    """[(lineIndex, content)] של היחידה — הערך וחבריו — לפי סדר הספר.
    ערך שאינו יחידה (פסקה שטיפסה) מחזיר את השורות שלו בלבד."""
    row = con.execute('SELECT bookId FROM tocEntry WHERE id = ?', (toc,)).fetchone()
    if not row:
        return []
    ids = members(book_units(con, row[0]), toc)
    out = []
    for k in range(0, len(ids), 500):
        chunk = ids[k:k + 500]
        out += con.execute(
            'SELECT l.lineIndex, l.content FROM line l JOIN line_toc lt ON lt.lineId = l.id '
            'WHERE lt.tocEntryId IN (%s)' % ','.join('?' * len(chunk)), chunk).fetchall()
    out.sort()
    return out[:limit] if limit else out
