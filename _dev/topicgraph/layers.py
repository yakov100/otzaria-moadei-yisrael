# -*- coding: utf-8 -*-
"""שכבת התצוגה של ספר חופשי — שו"ת, למדנות, דרוש או מפרשים — לפי מסלול הקטגוריות.

ספר חופשי בקטגוריות הדרוש (חסידות, מוסר, מחשבה, קבלה, דרשות) הוא דרוש; שו"ת
לעצמו; והשאר — למדנות. ספרי סדר התפילה (סידור, מחזור, פיוטים) נפתחו למנוע
ב-23.9.2026: פירוש שצמוד לטקסט התפילה (`book_base_text`) הוא מפרשים — מעט,
ובסוף העניין — וחיבור לעצמו הוא דרוש.
"""

DRUSH = ('חסידות', 'ספרי מוסר', 'מחשבת ישראל', 'דרשות ודרושים', 'קבלה', 'מדרש')
SHUT = 'שו״ת'
TEFILA = 'סדר התפילה'


def build(con):
    """→ (layer_of(book_id), path_of(book_id)); הנתיב מהקטגוריה של הספר אל השורש."""
    rows = con.execute('SELECT id, parentId, title FROM category').fetchall()
    parent = {i: p for i, p, _ in rows}
    title = {i: t for i, _, t in rows}
    book_cat = dict(con.execute('SELECT id, categoryId FROM book'))
    attached = {b for (b,) in con.execute('SELECT DISTINCT bookId FROM book_base_text')}

    def path_of(book_id):
        cid, path = book_cat.get(book_id), []
        while cid is not None and cid in title:
            path.append(title[cid])
            cid = parent[cid]
        return path

    def layer_of(book_id):
        return layer_for(path_of(book_id), book_id in attached)
    return layer_of, path_of


def layer_for(path, attached=False):
    if SHUT in path:
        return 'shut'
    if TEFILA in path:
        return 'mefarshim' if attached else 'drush'
    if any(x in path for x in DRUSH):
        return 'drush'
    return 'lomdut'
