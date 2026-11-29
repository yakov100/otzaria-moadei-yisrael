# -*- coding: utf-8 -*-
"""מטא ליחידות שיש להן פסק במטמון אבל אינן באף קובץ מועמדים נוכחי.

קבצי המועמדים (candidates.json, recall/recall-candidates.json) נבנים מחדש בכל
סבב, לפי ספי האזכורים והציון של אותו סבב. יחידה שסווגה בסבב קודם (למשל דרך
מסנן ה-recall) ונפלה מהרשימה הפעם — הפסק שלה נשאר במטמון, אבל שכבת הפסקים
אינה יכולה להוסיף אותה לקטלוג בלי ספר, שורת פתיחה וכותרת ("no_meta"). ב-6.10.2026
זה הפיל 9 חיוביי זהב מפס none (recall .880→.833).

הסריקה המלאה (library-scan.json) מחזיקה את כל הסעיפים עם ספר, שורה, כותרת
ואזכורים — ומכאן המטא. הפלט: classify/cache-meta.json, קובץ מועמדים שלישי
שהבנייה קוראת אחרי השניים הראשונים (הראשון שמכיר יחידה גובר).

    python _dev/classify/cache-meta.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

OUT = os.path.join(HERE, 'cache-meta.json')
# ארכיון מטא בין סבבים: יחידה עם פסק חיובי שהייתה פעם בקובץ מועמדים או בסריקה נשמרת
# כאן, כדי שלא תאבד את הספר והשורה כשהקבצים נבנים מחדש. מועמדי ה-recall אינם מזכירים
# את שם המועד, ולכן אינם בסריקה — בלי הארכיון הם נושרים מהקטלוג (12.11.2026: 277
# מקורות חופשיים נשרו מגרסה 0.17.4). remap-tocs.py ממפה גם את הקובץ הזה; לגבות אותו
# לפני כל סבב, ולא למחוק.
ARCHIVE = os.path.join(HERE, 'meta-archive.json')
KEEP = ('toc', 'book', 'title', 'index', 'head', 'chars', 'counts', 'band', 'layer', 'cat', 'path', 'level')


def slim(u):
    return {k: u[k] for k in KEEP if k in u}


def positive_tocs(cache):
    return {int(k) for k, v in cache.items() if v.get('m') and v.get('k') not in common.KINDS[3:]}


def merge_meta(positive, cand_units, scan_units, archive):
    """(יחידות ל-cache-meta, ארכיון מעודכן, כמה מהסריקה, כמה מהארכיון, כמה חסרים).

    positive    מזהי היחידות שהפסק שלהן היום חיובי.
    cand_units  היחידות שבקובצי המועמדים הנוכחיים (הבנייה מכירה אותן בלי cache-meta).
    scan_units  יחידות מהסריקה המלאה, בתבנית של cache-meta.
    archive     {toc: יחידה} מסבבים קודמים.
    סדר העדיפות למטא: קובץ מועמדים נוכחי, סריקה, ארכיון. יחידה נכנסת ל-cache-meta רק אם
    הפסק שלה חיובי היום ואין לה מטא בקובצי המועמדים. הארכיון אינו מצטמצם: פסק שנהפך
    לשלילי וחזר להיות חיובי עדיין ימצא את המטא שלו."""
    archive = dict(archive)
    known = set()
    for u in cand_units:
        known.add(u['toc'])
        if u['toc'] in positive:
            archive[u['toc']] = slim(u)
    want = positive - known
    units, found = [], set()
    for u in scan_units:
        if u['toc'] in want and u['toc'] not in found:
            units.append(u)
            found.add(u['toc'])
            archive[u['toc']] = slim(u)
    n_scan = len(found)
    for toc in sorted(want - found):
        if toc in archive:
            units.append(archive[toc])
            found.add(toc)
    return units, archive, n_scan, len(found) - n_scan, len(want - found)


def scan_sections(scan):
    for b in scan['books']:
        for s in b.get('sections', []):
            yield {'toc': s['id'], 'book': b['dbId'], 'title': b['title'], 'index': s['line'],
                   'head': s['head'], 'chars': s.get('chars', 0), 'counts': s.get('hits', {}),
                   'band': 'cache', 'layer': '', 'cat': '', 'path': [], 'level': s.get('level', 0)}


def main():
    cache = common.load_json(common.CACHE)
    archive = {}
    if os.path.exists(ARCHIVE):
        archive = {u['toc']: slim(u) for u in json.load(open(ARCHIVE, encoding='utf-8'))['units']}
    cand = []
    for path in (os.path.join(common.DEV, 'candidates.json'),
                 os.path.join(common.DEV, 'recall', 'recall-candidates.json')):
        if os.path.exists(path):
            cand += json.load(open(path, encoding='utf-8'))['units']
    scan = json.load(open(os.path.join(common.DEV, 'library-scan.json'), encoding='utf-8'))
    units, archive, n_scan, n_arch, missing = merge_meta(
        positive_tocs(cache), cand, scan_sections(scan), archive)
    tmp = ARCHIVE + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as out:
        json.dump({'generated': 'meta-archive', 'units': [archive[t] for t in sorted(archive)]},
                  out, ensure_ascii=False)
        out.write('\n')
    os.replace(tmp, ARCHIVE)
    common.save_json(OUT, {'generated': 'cache-meta', 'units': units})
    print('פסקים בלי מטא: %d; נמצאו בסריקה: %d; מהארכיון: %d; חסרים: %d; בארכיון: %d → %s' % (
        n_scan + n_arch + missing, n_scan, n_arch, missing, len(archive), OUT))


if __name__ == '__main__':
    main()
