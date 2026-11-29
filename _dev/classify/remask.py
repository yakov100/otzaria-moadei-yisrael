# -*- coding: utf-8 -*-
"""מיסוך מחדש של אצוות קיימות אחרי שנוסף שורש ל-MASKED_STEMS (nidon-extract.py),
בלי לחלץ מחדש (החילוץ מוחק את כל התיקייה, כולל חתיכות שפוצלו).

    python _dev/classify/remask.py DIR NAME [NAME...]      # DIR = _dev/classify/in או _dev/gold/in
מדפיס מספרים בלבד.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

FIELDS = ('book', 'head', 'open', 'peak', 'nidon', 'text')


def main():
    folder, names = sys.argv[1], sys.argv[2:]
    nx = common.load_dev('nidonx', 'nidon-extract.py')
    changed = 0
    for name in names:
        path = os.path.join(folder, name + '.jsonl')
        rows = [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]
        for r in rows:
            if 'hdr' in r:
                for t in r['hdr'].get('topics', []):
                    t['scope'] = nx.mask(t.get('scope') or '')
                continue
            for f in FIELDS:
                if r.get(f):
                    new = nx.mask(r[f])
                    changed += new != r[f]
                    r[f] = new
            if r.get('path'):
                r['path'] = [nx.mask(p) for p in r['path']]
        with open(path, 'w', encoding='utf-8', newline='\n') as out:
            for r in rows:
                out.write(json.dumps(r, ensure_ascii=False) + '\n')
    print('files=%d fields_changed=%d' % (len(names), changed))


if __name__ == '__main__':
    main()
