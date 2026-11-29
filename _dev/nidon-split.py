# -*- coding: utf-8 -*-
"""
פיצול אצווה שנחסמה בדרך (נטפרי חוסם אצווה שלמה בגלל מילה אחת בסעיף אחד)
לתת-אצוות קטנות, כדי שחסימה חוזרת תפיל רק אותן.

    python _dev/nidon-split.py 004 [10]   → batch-004-00.jsonl, batch-004-01.jsonl ...
"""

import os
import sys

IN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nidon', 'in')


def main():
    name, size = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10
    src = os.path.join(IN_DIR, 'batch-%s.jsonl' % name)
    lines = open(src, encoding='utf-8').read().splitlines()
    parts = [lines[i:i + size] for i in range(0, len(lines), size)]
    for i, part in enumerate(parts):
        with open(os.path.join(IN_DIR, 'batch-%s-%02d.jsonl' % (name, i)), 'w',
                  encoding='utf-8', newline='\n') as out:
            out.write('\n'.join(part) + '\n')
    os.rename(src, src + '.split')
    print(' '.join('%s-%02d' % (name, i) for i in range(len(parts))))


if __name__ == '__main__':
    main()
