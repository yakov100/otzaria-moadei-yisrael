# -*- coding: utf-8 -*-
"""
מיזוג שורות "הנידון" שנוסחו (`_dev/nidon/out/batch-*.json`) אל המטמון הקבוע
`_dev/nidon.json`, מפתח: מזהה הסעיף (toc).

כל ערך עובר ניקוי: מירכאות, ניקוד ונקודה בסוף יורדים, ושורה ארוכה מדי או
ריקה נזרקת — עדיף משבצת בלי נידון מאשר נידון שבור. ערך קיים במטמון נשמר,
אלא אם `--replace`.

    python _dev/nidon-merge.py [--replace]
"""

import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'nidon.json')
OUT_DIR = os.path.join(HERE, 'nidon', 'out')
MAX_WORDS = 14
NIKUD = re.compile('[֑-ׇ]')


def clean(text):
    """שורת נידון מוכנה לתצוגה, או '' אם אין בה מה להציג."""
    if not isinstance(text, str):
        return ''
    t = NIKUD.sub('', text)
    # ראשי תיבות שומרים את הסימן שלהם, כגרשיים; מירכאות סביב הערך כולו יורדות.
    t = re.sub('(?<=[א-ת])["“”](?=[א-ת])', '״', t)
    t = re.sub('["“”„]', '', t)
    t = re.sub(r'\s+', ' ', t).strip(' .,:;-–—')
    words = t.split()
    if len(words) < 2 or len(words) > MAX_WORDS:
        return ''
    return t


def order(key):
    """סדר המטמון: לפי הסעיף, ונידון לפי שורה ("toc@שורה") אחרי הסעיף שלו."""
    toc, _, line = str(key).partition('@')
    return int(toc), int(line or -1)


def merge(cache, batches, replace=False):
    added = dropped = 0
    for batch in batches:
        for toc, text in batch.items():
            value = clean(text)
            if not value:
                dropped += 1
                continue
            if replace or str(toc) not in cache:
                cache[str(toc)] = value
                added += 1
    return added, dropped


def main():
    cache = json.load(open(CACHE, encoding='utf-8')) if os.path.exists(CACHE) else {}
    batches = [json.load(open(f, encoding='utf-8'))
               for f in sorted(glob.glob(os.path.join(OUT_DIR, 'batch-*.json')))]
    added, dropped = merge(cache, batches, '--replace' in sys.argv)
    with open(CACHE, 'w', encoding='utf-8', newline='\n') as out:
        json.dump(dict(sorted(cache.items(), key=lambda kv: order(kv[0]))), out,
                  ensure_ascii=False, indent=0)
    print('%d אצוות, %d נוספו, %d נזרקו, %d במטמון'
          % (len(batches), added, dropped, len(cache)))


if __name__ == '__main__':
    main()
