# -*- coding: utf-8 -*-
"""פסקים שהתיישנו: המילון או הסריקה השתנו, והספירות שהסוכן ראה כבר אינן נכונות.

    python _dev/classify/stale.py [--scan _dev/library-scan.json] [--apply]

פסק שקבע מועד, כשהסוכן ראה ספירות של המועד (בקלט האצווה, in*/), אבל היום (לפי
הסריקה העדכנית) אין ביחידה אף אזכור של המועד או משפחתו — נחשד כפסק שנבנה על
ספירה מנופחת (למשל "מחצית השקל" שנספרה כפורים). יחידה שהסריקה כבר לא שומרת
(פחות משני אזכורים לכל מועד) נחשבת בלי אזכורים. יחידה שהסוכן ראה בלי ספירות
(הגרף הביא אותה) נפסקה מהטקסט, והמילון לא נגע בה.
בלי --apply: ספירה ורשימת המזהים ל-stale-tocs.txt. עם --apply: הפסקים נמחקים
מהמטמון, ו-extract.py --tocs stale-tocs.txt --no-skip שולח לסיווג מחדש את אלה שעדיין
מועמדים; השאר פשוט נעלמים מהפלט, כי אין להם עוד ראיה. מספרים בלבד.
"""

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402


def seen_counts(in_dirs):
    """{toc: counts} כפי שהופיעו בקלט האצוות ששלחנו לסוכנים (הריצה האחרונה גוברת)."""
    seen = {}
    for d in in_dirs:
        for f in sorted(glob.glob(os.path.join(d, '*.jsonl'))):
            for line in open(f, encoding='utf-8'):
                row = json.loads(line)
                if 'toc' in row:
                    seen[int(row['toc'])] = row.get('counts') or {}
    return seen


def family_hits(counts, m, kin):
    fam = common.family(m, kin)
    also = [x for x, f in kin.items() if m in f]
    return sum(counts.get(x, 0) for x in list(fam) + also)


EMPTY = {'counts': {}, 'head_counts': {}, 'path_counts': {}}


def scan_units(scan):
    """{toc: {counts, head_counts, path_counts}} מהסריקה לפי יחידות."""
    return {sec['id']: {'counts': sec['hits'], 'head_counts': sec['headHits'],
                        'path_counts': sec['pathHits']}
            for book in scan['books'] for sec in book['sections']}


def stale(cache, units, kin, seen):
    out = []
    for toc, v in cache.items():
        m = v.get('m')
        if not m or not family_hits(seen.get(int(toc), {}), m, kin):
            continue
        u = units.get(int(toc), EMPTY)
        fam = common.family(m, kin)
        if not family_hits(u['counts'], m, kin) \
                and not any(x in (u.get('head_counts') or {}) for x in fam) \
                and not any(x in (u.get('path_counts') or {}) for x in fam):
            out.append(int(toc))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--scan', default=os.path.join(common.DEV, 'library-scan.json'))
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--in-dirs', default='in,in2,in3', help='תיקיות קלט האצוות, יחסית ל-classify/')
    a = ap.parse_args()
    build = common.load_dev('buildlib', 'build-topics.py')
    cache = common.load_json(common.CACHE)
    units = scan_units(json.load(open(a.scan, encoding='utf-8')))
    seen = seen_counts([os.path.join(HERE, d) for d in a.in_dirs.split(',')])
    tocs = stale(cache, units, build.KIN, seen)
    open(os.path.join(HERE, 'stale-tocs.txt'), 'w').write('\n'.join(str(t) for t in tocs))
    by = {}
    for t in tocs:
        by[cache[str(t)]['m']] = by.get(cache[str(t)]['m'], 0) + 1
    print('stale=%d of %d  %s' % (len(tocs), len(cache), ' '.join('%s=%d' % kv for kv in sorted(by.items()))))
    if a.apply:
        for t in tocs:
            del cache[str(t)]
        common.save_json(common.CACHE, cache, sort_keys=True)
        print('removed=%d total=%d' % (len(tocs), len(cache)))


if __name__ == '__main__':
    main()
