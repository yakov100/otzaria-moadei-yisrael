# -*- coding: utf-8 -*-
"""מיזוג פסקי האימות לתוך _dev/verify/cache.json.

    python _dev/verify/merge.py --in-dir _dev/verify/in1 --out-dir _dev/verify/out1

פסק נשמר עם `by` (sonnet / opus — קובץ `<name>.opus.json`), `v` (גרסת הפרומפט)
ו-`topic` (העניין שתחתיו נשלח). opus גובר על sonnet ולא להפך, ופסק שנרשם
בעקבות דיווח משתמש (`by: report`, נבדק ידנית במאגר) גובר על שניהם. פסק שאינו תקין
(תוצאה לא מהרשימה, עניין שאינו בכותרת) נזרק ונספר.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vcommon as common  # noqa: E402

RANK = {'sonnet': 1, 'opus': 2, 'report': 3}


def merge(cache, batches):
    added = updated = dropped = 0
    for name, header, items, verdicts, by in batches:
        ids = {t['id'] for t in header['topics']}
        sent = {it['id']: it['topic'] for it in items}
        for k, v in verdicts.items():
            if k not in sent or not common.verdict_ok(v, ids):
                dropped += 1
                continue
            new = {'r': v['r'], 'conf': v['conf'], 't': v.get('t'), 'why': (v.get('why') or '')[:80],
                   'by': by, 'v': common.PROMPT_VERSION, 'topic': sent[k]}
            old = cache.get(k)
            if old is None:
                cache[k] = new
                added += 1
            elif RANK[by] >= RANK.get(old.get('by'), 0):
                cache[k] = new
                updated += 1
    return added, updated, dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in-dir', default=os.path.join(common.HERE, 'in'))
    ap.add_argument('--out-dir', default='')
    a = ap.parse_args()
    out_dir = a.out_dir or a.in_dir.replace(os.sep + 'in', os.sep + 'out').replace('/in', '/out')
    cache = common.load_json(common.CACHE)
    batches, broken = [], 0
    for f in sorted(os.listdir(out_dir)):
        if not f.endswith('.json'):
            continue
        by = 'opus' if f.endswith('.opus.json') else 'sonnet'
        name = f[:-len('.opus.json')] if by == 'opus' else f[:-5]
        src = os.path.join(a.in_dir, name + '.jsonl')
        if not os.path.exists(src):
            broken += 1
            continue
        try:
            verdicts = json.load(open(os.path.join(out_dir, f), encoding='utf-8'))
            lines = [json.loads(x) for x in open(src, encoding='utf-8') if x.strip()]
            header, items = lines[0]['hdr'], lines[1:]
        except (ValueError, KeyError, IndexError):
            broken += 1
            continue
        batches.append((name, header, items, verdicts, by))
    added, updated, dropped = merge(cache, batches)
    common.save_json(common.CACHE, cache)
    print('files=%d broken=%d added=%d updated=%d dropped=%d total=%d' % (
        len(batches), broken, added, updated, dropped, len(cache)))


if __name__ == '__main__':
    main()
