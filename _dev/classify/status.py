# -*- coding: utf-8 -*-
"""מצב סבב סיווג (או שיפוט זהב): אילו אצוות נבדקו בבדיקון, נענו, או חסרות.

    python _dev/classify/status.py [--dir _dev/classify] [--judge a|b]

קורא in/*.jsonl, out/*.json (או out/<judge>/ לזהב) ו-probe-log.txt (שורות
"ok NAME NAME…" / "bad NAME…"). מדפיס ספירות ושמות אצוות בלבד. עוזר גם אחרי
נפילת סשן: מה שנשאר לעשות כתוב כאן, לא בזיכרון של השיחה.
"""

import argparse
import os


def read_log(path):
    ok, bad = set(), set()
    if os.path.exists(path):
        for line in open(path, encoding='utf-8'):
            parts = line.split()
            if not parts:
                continue
            (ok if parts[0] == 'ok' else bad if parts[0] == 'bad' else set()).update(parts[1:])
    return ok, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=os.path.dirname(os.path.abspath(__file__)))
    ap.add_argument('--judge', default='')
    a = ap.parse_args()
    in_dir = os.path.join(a.dir, 'in')
    out_dir = os.path.join(a.dir, 'out', a.judge) if a.judge else os.path.join(a.dir, 'out')
    names = sorted(f[:-6] for f in os.listdir(in_dir) if f.endswith('.jsonl')) if os.path.isdir(in_dir) else []
    done = {f[:-5] for f in os.listdir(out_dir) if f.endswith('.json')} if os.path.isdir(out_dir) else set()
    done = {n[:-5] if n.endswith('.opus') else n for n in done}
    ok, bad = read_log(os.path.join(a.dir, 'probe-log.txt'))
    todo = [n for n in names if n not in done]
    unprobed = [n for n in todo if n not in ok and n not in bad]
    blocked = [n for n in todo if n in bad]
    ready = [n for n in todo if n in ok]
    print('batches=%d done=%d todo=%d  probed_ok=%d blocked=%d unprobed=%d' % (
        len(names), len(names) - len(todo), len(todo), len(ready), len(blocked), len(unprobed)))
    for label, lst in (('unprobed', unprobed), ('blocked', blocked), ('ready', ready)):
        if lst:
            print('%s: %s' % (label, ' '.join(lst)))


if __name__ == '__main__':
    main()
