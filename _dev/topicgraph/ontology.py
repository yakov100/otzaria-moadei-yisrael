# -*- coding: utf-8 -*-
"""טעינת אונטולוגיה ופתרון העוגנים שלה לשורות בספרייה.

עוגן הוא טווח בתוכן העניינים של ספר יסוד:
    {"book": "שולחן ערוך, אורח חיים", "from": "סימן תרלג", "to": "סימן תרלד"}
`to` כולל: הטווח נמשך עד הכותרת הבאה באותה רמה (או רדודה ממנה) שאחרי `to`.
בלי `to` — הסעיף של `from` בלבד. בלי `from` — הספר כולו.

`seif` (ו-`seif_to` הכולל) מצמצם את הטווח לסעיפים בתוכו, לפי התווית
שבראש השורה: {"from": "סימן קלא", "seif": "ו"} — השורה שנפתחת ב-"(ו)".
כך סימן רחב שהמועד נזכר רק באחד מסעיפיו אינו מושך את כל גשרי הסימן.
"""

import json
import re

_NIKUD = re.compile('[֑-ׇ]')
_TAGS = re.compile(r'<[^>]*>')


def norm_head(text):
    text = _NIKUD.sub('', _TAGS.sub(' ', text or ''))
    return ' '.join(text.replace('״', '"').replace('׳', "'").split())


class AnchorError(Exception):
    pass


def policy_match(title, prefixes, exceptions=()):
    """האם הכותר נופל תחת רשימת מדיניות (systematic / basic).

    תחילית תופסת כותר שלם או כותר שנמשך אחריה בגבול מילה (רווח או פסיק):
    "טור" תופס "טור" ו"טור, אורח חיים" אבל לא "טורי אבן". `exceptions`
    (policy.except) גוברת: כותר שהיא תופסת אינו במדיניות גם אם תחילית תופסת אותו.
    """
    def hit(p):
        return title == p or title.startswith(p + ' ') or title.startswith(p + ',')
    if any(hit(e) for e in exceptions):
        return False
    return any(hit(p) for p in prefixes)


MISC_NAME = 'שונות'


def with_misc(topics):
    """עניין "שונות" לכל מועד, אחרי העניין האחרון שלו, בקבוצת העניין הראשון שלו.

    עניין תוכן בלבד (`content_only`, בלי עוגנים): סעיף שסוכני הסיווג קבעו לו
    מועד אבל שום עניין נוחת כאן (topicgraph/overlay.py). מוצג רק כשיש בו כמה
    מקורות (emit-topics-js.py). מועד שכבר יש לו עניין כזה בקובץ — לא נוסף שוב.
    """
    ids = {t['id'] for t in topics}
    last = {}
    for i, t in enumerate(topics):
        last[t['moed']] = i
    out = []
    for i, t in enumerate(topics):
        out.append(t)
        misc_id = t['moed'] + '-misc'
        if last[t['moed']] == i and misc_id not in ids:
            first = next(x for x in topics if x['moed'] == t['moed'])
            out.append({'id': misc_id, 'name': MISC_NAME, 'moed': t['moed'],
                        'group': first['group'], 'anchors': [], 'content_only': True})
    return out


def load(path, misc=True):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    ids = [t['id'] for t in data['topics']]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise AnchorError('מזהי עניין כפולים: %s' % ', '.join(sorted(dup)))
    if misc:
        data['topics'] = with_misc(data['topics'])
    return data


def book_toc(con, title, _cache={}):
    """(bookId, totalLines, [(lineIndex, level, head)]) ממוין לפי שורה."""
    if title in _cache:
        return _cache[title]
    rows = con.execute('SELECT id, totalLines FROM book WHERE title = ?', (title,)).fetchall()
    if len(rows) != 1:
        raise AnchorError('ספר העוגן "%s": %d התאמות בספרייה' % (title, len(rows)))
    bid, total = rows[0]
    toc = con.execute('''
        SELECT l.lineIndex, e.level, t.text FROM tocEntry e
        JOIN tocText t ON t.id = e.textId JOIN line l ON l.id = e.lineId
        WHERE e.bookId = ? ORDER BY l.lineIndex, e.level''', (bid,)).fetchall()
    out = (bid, total, [(li, lv, norm_head(tx)) for li, lv, tx in toc])
    _cache[title] = out
    return out


def resolve(con, anchor):
    """עוגן → (bookId, firstLineIndex, lastLineIndexExclusive)."""
    bid, total, toc = book_toc(con, anchor['book'])
    if not anchor.get('from'):
        return bid, 0, total
    first = norm_head(anchor['from'])
    last = norm_head(anchor.get('to') or anchor['from'])

    def find(head, start=0):
        for i in range(start, len(toc)):
            if toc[i][2] == head:
                return i
        raise AnchorError('"%s" אין בתוכן העניינים של "%s"' % (head, anchor['book']))

    i = find(first)
    j = find(last, i)
    level = toc[j][1]
    end = total
    for k in range(j + 1, len(toc)):
        if toc[k][1] <= level and toc[k][0] > toc[j][0]:
            end = toc[k][0]
            break
    lo = toc[i][0]
    if anchor.get('seif'):
        lo, end = _seifim(con, anchor, bid, lo, end)
    if anchor.get('ref'):
        lo, end = _refs(con, anchor, bid, lo, end)
    return bid, lo, end


def _refs(con, anchor, bid, lo, hi):
    """הטווח [lo, hi) מצומצם לשורות הדף ref..ref_to לפי `heRef` ("תענית, ז., ב").
    לגמרא: דף שלם הוא סוגיה ארוכה, ורק חלקה בעניין (תענית ז.–ח: — גשמים ותלמוד תורה)."""
    want = [anchor['ref'], anchor.get('ref_to') or anchor['ref']]
    got = []
    for li, ref in con.execute(
            'SELECT lineIndex, heRef FROM line WHERE bookId = ? AND lineIndex >= ? '
            'AND lineIndex < ? ORDER BY lineIndex', (bid, lo, hi)):
        tail = (ref or '').rsplit(', ', 1)[-1].strip()
        while tail == want[len(got)]:
            got.append(li)
            if len(got) == 2:
                return got[0], got[1] + 1
    raise AnchorError('שורה "%s" אין ב"%s" של "%s"' % (
        want[len(got)], anchor['from'], anchor['book']))


def _seifim(con, anchor, bid, lo, hi):
    """הטווח [lo, hi) מצומצם לשורות הסעיפים seif..seif_to."""
    want = [anchor['seif'], anchor.get('seif_to') or anchor['seif']]
    got = []
    for li, content in con.execute(
            'SELECT lineIndex, content FROM line WHERE bookId = ? AND lineIndex >= ? '
            'AND lineIndex < ? ORDER BY lineIndex', (bid, lo, hi)):
        head = norm_head(content)
        while head.startswith('(%s)' % want[len(got)]):
            got.append(li)
            if len(got) == 2:
                return got[0], got[1] + 1
    raise AnchorError('סעיף "%s" אין ב"%s" של "%s"' % (
        want[len(got)], anchor['from'], anchor['book']))


def anchor_lines(con, topic):
    """כל מזהי השורות של עוגני העניין."""
    ids = []
    for a in topic['anchors']:
        bid, lo, hi = resolve(con, a)
        ids += [r[0] for r in con.execute(
            'SELECT id FROM line WHERE bookId = ? AND lineIndex >= ? AND lineIndex < ?',
            (bid, lo, hi))]
    return ids
