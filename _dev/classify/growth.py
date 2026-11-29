# -*- coding: utf-8 -*-
"""דוח צמיחה: אילו עניינים חסרים בעץ, לפי הפסקים שקבעו מועד אבל שום עניין.

    python _dev/classify/growth.py [--min 3] [--out _dev/classify/growth-report.txt]

לכל מועד מקובצות שורות ה-`new` (עד 8 מילים שהסוכן נתן לסעיף בלי עניין) לפי
חפיפת מילים: שתי שורות שחולקות שתי מילים (אחרי הסרת אותיות שימוש) הן אשכול
אחד. אשכול של --min סעיפים ומעלה הוא הצעה לעניין חדש. הדוח (עם העברית של
השורות) נכתב לקובץ שהמשתמש פותח; לשיחה מודפסות ספירות בלבד.

אם המשתמש מאשר אשכול: מוסיפים עניין ל-moadim.json עם `scope`, ו-extract.py
מתזמן מחדש רק את פריטי t=null של אותו מועד (חתימת העניינים השתנתה).
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

_PREFIX = re.compile('^[ובכלמשה]{1,2}(?=[א-ת]{3,})')
_WORD = re.compile('[א-ת]{2,}')
STOP = {'דין', 'דיני', 'בדין', 'הלכות', 'ענין', 'עניני', 'בענין', 'של', 'על', 'ביום', 'יום',
        'האם', 'מותר', 'אסור', 'חיוב', 'טעם', 'ביאור'}


def words(text):
    out = set()
    for w in _WORD.findall(text or ''):
        w = _PREFIX.sub('', w)
        if len(w) >= 3 and w not in STOP:
            out.add(w)
    return out


def clusters(items, shared=2):
    """items: [(toc, text)] → [[(toc, text), ...]] לפי חפיפה של `shared` מילים."""
    bags = [(toc, text, words(text)) for toc, text in items]
    parent = list(range(len(bags)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(bags)):
        for j in range(i + 1, len(bags)):
            if len(bags[i][2] & bags[j][2]) >= shared:
                parent[find(i)] = find(j)
    groups = {}
    for i, (toc, text, _) in enumerate(bags):
        groups.setdefault(find(i), []).append((toc, text))
    return sorted(groups.values(), key=lambda g: -len(g))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--min', type=int, default=3)
    ap.add_argument('--out', default=os.path.join(HERE, 'growth-report.txt'))
    a = ap.parse_args()
    cache = common.load_json(common.CACHE)
    by_moed = {}
    for toc, v in cache.items():
        if v.get('m') and not v.get('t') and v.get('k') not in ('mention', 'seder', 'other'):
            by_moed.setdefault(v['m'], []).append((toc, v.get('new') or ''))
    lines, proposed = [], 0
    for moed, items in sorted(by_moed.items(), key=lambda kv: -len(kv[1])):
        named = [(t, x) for t, x in items if x]
        lines.append('== %s: %d בלי עניין, %d עם שורת new' % (moed, len(items), len(named)))
        for g in clusters(named):
            if len(g) < a.min:
                break
            proposed += 1
            lines.append('   [%d] %s' % (len(g), ' | '.join(x for _, x in g[:4])))
            lines.append('        toc: ' + ' '.join(str(t) for t, _ in g))
        lines.append('')
    with open(a.out, 'w', encoding='utf-8', newline='\n') as out:
        out.write('\n'.join(lines) + '\n')
    print('moadim=%d without_topic=%d proposals=%d -> %s' % (
        len(by_moed), sum(len(v) for v in by_moed.values()), proposed, os.path.basename(a.out)))


if __name__ == '__main__':
    main()
