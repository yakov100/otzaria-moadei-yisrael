# -*- coding: utf-8 -*-
"""בדיקת פלט הסוכנים מול הקלט: כל פריט נענה, המזהים מוכרים, העניין שייך למועד
של הכותרת, הסוג מהרשימה. מדפיס מספרים ושמות אצוות בלבד.

    python _dev/classify/validate.py [--in-dir DIR] [--out-dir DIR]

קוד יציאה 1 כשיש אצווה בלי פלט או פסק פסול (הם נשלחים שוב).
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402


def read_batch(path):
    rows = [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]
    header = rows[0]['hdr'] if rows and 'hdr' in rows[0] else None
    return header, [r for r in rows if 'hdr' not in r]


def check(header, items, verdicts, moadim, topics_by_id):
    """(פסולים, חסרים, עודפים, ספירות לפי תוצאה)."""
    header_ids = {t['id'] for t in header['topics']} if header else None
    bad, missing, stats = [], [], {'t': 0, 'm': 0, 'null': 0, 'bounced': 0, 'new': 0}
    for it in items:
        v = verdicts.get(str(it['toc']))
        if v is None:
            missing.append(it['toc'])
            continue
        # עניין של מועד אחר בכותרת (KIN) מותר; מועד שאינו בכותרת — "מוקפץ", בלי עניין.
        ok = common.verdict_ok(v, moadim, topics_by_id, header_ids)
        if ok and v.get('t') is None and v.get('m') is not None and header \
                and v['m'] not in (header['moed'], *header['kin']):
            stats['bounced'] += 1
        if not ok:
            bad.append(it['toc'])
            continue
        if v.get('t'):
            stats['t'] += 1
        elif v.get('m'):
            stats['m'] += 1
        else:
            stats['null'] += 1
        if v.get('new'):
            stats['new'] += 1
    extra = [k for k in verdicts if k not in {str(it['toc']) for it in items}]
    return bad, missing, extra, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in-dir', default=common.IN_DIR)
    ap.add_argument('--out-dir', default=common.OUT_DIR)
    a = ap.parse_args()
    onto = common.load_json(common.ONTOLOGY)
    topics_by_id = {t['id']: t for t in onto['topics']}
    moadim = {t['moed'] for t in onto['topics']}

    names = sorted(f[:-6] for f in os.listdir(a.in_dir) if f.endswith('.jsonl'))
    no_out, problems, total = [], [], {'t': 0, 'm': 0, 'null': 0, 'bounced': 0, 'new': 0}
    n_items = 0
    for name in names:
        header, items = read_batch(os.path.join(a.in_dir, name + '.jsonl'))
        n_items += len(items)
        outs = [os.path.join(a.out_dir, name + suf) for suf in ('.json', '.opus.json')]
        outs = [p for p in outs if os.path.exists(p)]
        if not outs:
            no_out.append(name)
            continue
        for p in outs:
            try:
                verdicts = json.load(open(p, encoding='utf-8'))
            except ValueError:
                problems.append('%s: broken json' % os.path.basename(p))
                continue
            bad, missing, extra, stats = check(header, items, verdicts, moadim, topics_by_id)
            if bad or missing or extra:
                problems.append('%s: bad=%d missing=%d extra=%d' % (
                    os.path.basename(p), len(bad), len(missing), len(extra)))
            if p.endswith('.opus.json'):
                continue
            for k in total:
                total[k] += stats[k]
    print('batches=%d items=%d no_output=%d problems=%d' % (
        len(names), n_items, len(no_out), len(problems)))
    print('classified=%d festival_only=%d null=%d bounced=%d new=%d' % (
        total['t'], total['m'], total['null'], total['bounced'], total['new']))
    if no_out:
        print('no output: ' + ' '.join(no_out))
    for p in problems:
        print('   ' + p)
    sys.exit(1 if no_out or problems else 0)


if __name__ == '__main__':
    main()
