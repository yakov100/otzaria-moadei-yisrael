# -*- coding: utf-8 -*-
"""כיול הסף של המסנן: לכל סף — כמה חיוביי זהב הוא תופס (לפי פס) וכמה יחידות
מהספרייה הוא שולח לסוכנים.

קלט: recall/gold-scores.json (מ-train.py), recall/progress.jsonl (מ-score.py).
פלט: recall/calibrate.txt — מספרים בלבד.

הרצה: python _dev/recall/calibrate.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data  # noqa: E402

THRESHOLDS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95]


def table(gold, lib_scores, thresholds=THRESHOLDS):
    """[(סף, {פס: (נתפסו, חיוביים)}, שליליים שעברו, יחידות ספרייה)]."""
    bands = sorted({r['band'] for r in gold})
    out = []
    for t in thresholds:
        per = {}
        for b in bands:
            pos = [r for r in gold if r['band'] == b and r['moed']]
            per[b] = (sum(1 for r in pos if r['rel'] >= t), len(pos))
        neg = sum(1 for r in gold if not r['moed'] and r['rel'] >= t)
        lib = sum(1 for s in lib_scores if s >= t)
        out.append((t, per, neg, lib))
    return out


def main():
    gold = json.load(open(os.path.join(data.RECALL, 'gold-scores.json'), encoding='utf-8'))
    lib = []
    prog = os.path.join(data.RECALL, 'progress.jsonl')
    books = 0
    if os.path.exists(prog):
        for line in open(prog, encoding='utf-8'):
            rec = json.loads(line)
            books += 1
            lib += [s for _, s in rec['scores']]
    rows = table(gold, lib)
    bands = sorted(rows[0][1]) if rows else []
    lines = ['ספרייה: %d יחידות מ-%d ספרים; זהב: %d פריטים' % (len(lib), books, len(gold)),
             'סף    ' + '  '.join('%-14s' % b for b in bands) + '  שליליים  יחידות  אצוות']
    for t, per, neg, n in rows:
        cells = '  '.join('%-14s' % ('%d/%d' % per[b]) for b in bands)
        lines.append('%.2f  %s  %7d  %6d  %5d' % (t, cells, neg, n, (n + 24) // 25))
    open(os.path.join(data.RECALL, 'calibrate.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
