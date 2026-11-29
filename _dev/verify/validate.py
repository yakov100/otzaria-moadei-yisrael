# -*- coding: utf-8 -*-
"""מה חסר אחרי סבב סוכנים: אצוות בלי פלט, ופריטים בלי פסק בתוך אצווה.

    python _dev/verify/validate.py --in-dir _dev/verify/in1
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vcommon as common  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in-dir', default=os.path.join(common.HERE, 'in'))
    a = ap.parse_args()
    out_dir = a.in_dir.replace(os.sep + 'in', os.sep + 'out').replace('/in', '/out')
    missing, partial, bad, ok = [], {}, [], 0
    for f in sorted(os.listdir(a.in_dir)):
        if not f.endswith('.jsonl'):
            continue
        name = f[:-6]
        lines = [json.loads(x) for x in open(os.path.join(a.in_dir, f), encoding='utf-8') if x.strip()]
        ids = {it['id'] for it in lines[1:]}
        topic_ids = {t['id'] for t in lines[0]['hdr']['topics']}
        outs = [os.path.join(out_dir, name + s) for s in ('.opus.json', '.json')]
        outs = [o for o in outs if os.path.exists(o)]
        if not outs:
            missing.append(name)
            continue
        try:
            v = json.load(open(outs[0], encoding='utf-8'))
        except ValueError:
            bad.append(name)
            continue
        got = {k for k, x in v.items() if k in ids and common.verdict_ok(x, topic_ids)}
        if got < ids:
            partial[name] = sorted(ids - got)
        else:
            ok += 1
    print('ok=%d missing=%d partial=%d bad=%d' % (ok, len(missing), len(partial), len(bad)))
    for n in missing:
        print('  missing', n)
    for n, ids in partial.items():
        print('  partial', n, len(ids), 'items:', ' '.join(ids[:6]))
    for n in bad:
        print('  bad-json', n)


if __name__ == '__main__':
    main()
