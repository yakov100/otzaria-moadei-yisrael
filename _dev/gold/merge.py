# -*- coding: utf-8 -*-
"""מיזוג שני מעברי השופטים: הסכמות נכנסות לזהב, מחלוקות לדף הביקורת.

    python _dev/gold/merge.py

קורא in/*.jsonl, out/a/*.json, out/b/*.json ו-sample.json. שני פסקים תקינים
שמסכימים על (מועד, עניין) — הסכמה (השדות האחרים מהשופט א). אחרת — מחלוקת:
`review.json` (עם הטקסט הממוסך של הסעיף, שני הפסקים ורשימת העניינים של
הכותרת) לדף review.html. מדפיס מספרים בלבד.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(DEV, 'classify'))
import common  # noqa: E402

IN_DIR = os.path.join(HERE, 'in')
OUT_DIR = os.path.join(HERE, 'out')
SAMPLE = os.path.join(HERE, 'sample.json')
AGREED = os.path.join(HERE, 'agreed.json')
REVIEW = os.path.join(HERE, 'review.json')


def agree(a, b):
    return a.get('m') == b.get('m') and a.get('t') == b.get('t')


def merge(batches, verdicts_a, verdicts_b, moadim, topics_by_id):
    """batches: [(name, header, items)] → (agreed {toc: verdict}, review [item...], stats)."""
    agreed, review = {}, []
    stats = {'items': 0, 'agree': 0, 'disagree': 0, 'missing': 0, 'invalid': 0}
    for name, header, items in batches:
        header_ids = {t['id'] for t in header.get('topics', [])} if header.get('topics') else None
        for it in items:
            key = str(it['toc'])
            stats['items'] += 1
            va, vb = verdicts_a.get(key), verdicts_b.get(key)
            if va is None or vb is None:
                stats['missing'] += 1
            oks = [v for v in (va, vb) if v is not None
                   and common.verdict_ok(v, moadim, topics_by_id, header_ids)]
            if len(oks) < 2:
                stats['invalid'] += (va is not None) + (vb is not None) - len(oks)
            if len(oks) == 2 and agree(va, vb):
                agreed[key] = dict(va, agreed=True)
                stats['agree'] += 1
            else:
                review.append({'toc': it['toc'], 'batch': name, 'book': it.get('book', ''),
                               'head': it.get('head', ''), 'path': it.get('path', []),
                               'cat': it.get('cat', ''), 'text': it.get('text', ''),
                               'counts': it.get('counts', {}), 'moed': header.get('moed'),
                               'topics': header.get('topics', []), 'a': va, 'b': vb})
                stats['disagree'] += 1
    return agreed, review, stats


def main():
    onto = common.load_json(common.ONTOLOGY)
    topics_by_id = {t['id']: t for t in onto['topics']}
    moadim = {t['moed'] for t in onto['topics']}
    batches = []
    for f in sorted(os.listdir(IN_DIR)):
        if not f.endswith('.jsonl'):
            continue
        rows = [json.loads(l) for l in open(os.path.join(IN_DIR, f), encoding='utf-8') if l.strip()]
        header = rows[0]['hdr'] if rows and 'hdr' in rows[0] else {}
        batches.append((f[:-6], header, [r for r in rows if 'hdr' not in r]))
    va, vb = {}, {}
    for judge, store in (('a', va), ('b', vb)):
        folder = os.path.join(OUT_DIR, judge)
        if not os.path.isdir(folder):
            continue
        for f in os.listdir(folder):
            if f.endswith('.json'):
                try:
                    store.update(json.load(open(os.path.join(folder, f), encoding='utf-8')))
                except ValueError:
                    print('broken: %s/%s' % (judge, f))
    agreed, review, stats = merge(batches, va, vb, moadim, topics_by_id)
    common.save_json(AGREED, agreed, sort_keys=True)
    common.save_json(REVIEW, review)
    print(' '.join('%s=%d' % kv for kv in sorted(stats.items())))


if __name__ == '__main__':
    main()
