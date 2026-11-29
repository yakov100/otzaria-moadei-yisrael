# -*- coding: utf-8 -*-
"""חיצוי אצווה שנחסמה: DIR/NAME.jsonl מתפצל לחתיכות של SIZE פריטים
(NAME-0.jsonl, NAME-1.jsonl, ...), כל אחת עם שורת הכותרת, והמקור נקרא
NAME.jsonl.split כדי שלא ייאסף שוב.

    python _dev/classify/split.py DIR NAME [SIZE=5]
מדפיס רק את שמות החתיכות.
"""

import json
import os
import sys


def main():
    folder, name = sys.argv[1], sys.argv[2]
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    src = os.path.join(folder, name + '.jsonl')
    lines = [l for l in open(src, encoding='utf-8').read().splitlines() if l.strip()]
    header = lines[0] if lines and 'hdr' in json.loads(lines[0]) else None
    items = lines[1:] if header else lines
    names = []
    for i, k in enumerate(range(0, len(items), size)):
        piece = '%s-%d' % (name, i)
        with open(os.path.join(folder, piece + '.jsonl'), 'w', encoding='utf-8', newline='\n') as out:
            if header:
                out.write(header + '\n')
            out.write('\n'.join(items[k:k + size]) + '\n')
        names.append(piece)
    os.replace(src, src + '.split')
    print(' '.join(names))


if __name__ == '__main__':
    main()
