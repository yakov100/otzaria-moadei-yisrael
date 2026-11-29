# -*- coding: utf-8 -*-
"""מיזוג פלט הסוכנים (out/*.json) למטמון הפסקים cache.json.

    python _dev/classify/merge.py [--replace] [--in-dir DIR] [--out-dir DIR]

לכל toc נשמר: {m, t, s, main, conf, k, new, by, v, th, hm}
  by  sonnet (פלט רגיל) או opus (חוות דעת שנייה, קובץ <batch>.opus.json) — opus גובר
  v   גרסת הפרומפט; th חתימת רשימת העניינים של האצווה; hm המועד של האצווה
פסק קיים אינו נדרס אלא עם --replace, כשהחדש הוא opus, או כשהקיים "מוקפץ" (מועדו
לא היה בכותרת) והחדש נפסק באצווה של המועד שלו (סבב שני). פסק opus אינו נדרס
בפסק sonnet בשום מקרה, גם לא ב---replace: סיווג מחדש של פסקי opus — ב-opus.
ln (עוגן שורה לעניין, נכתב ביד בטיפול בדיווח; topicgraph/overlay.py) עובר לפסק
החדש: הסוכן אינו כותב אותו, ובלעדיו המקור חוזר להיפתח בראש הסעיף.
פסקים פסולים נזרקים.
מדפיס מספרים בלבד.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

RANK = {'sonnet': 1, 'opus': 2, 'report': 3}   # report: פסק ידני מדיווח משתמש, סבב אוטומטי לא דורס


def entry(v, by, th, hm):
    return {'m': v.get('m'), 't': v.get('t'), 's': v.get('s'), 'main': v.get('main'),
            'conf': v.get('conf'), 'k': v.get('k'), 'new': (v.get('new') or '')[:80],
            'by': by, 'v': common.PROMPT_VERSION, 'th': th, 'hm': hm}


def merge(cache, batches, moadim, topics_by_id, replace=False, kin=None):
    """batches: [(name, header, verdicts, by)] → (נוספו, עודכנו, נזרקו)."""
    added = updated = dropped = 0
    kin = kin or {}
    for name, header, verdicts, by in batches:
        header_ids = {t['id'] for t in header['topics']}
        for key, v in verdicts.items():
            if not common.verdict_ok(v, moadim, topics_by_id, header_ids):
                dropped += 1
                continue
            old = cache.get(str(key))
            new = entry(v, by, header.get('th', ''), header['moed'])
            if old and old.get('ln'):
                new['ln'] = old['ln']
            if old is None:
                cache[str(key)] = new
                added += 1
            elif RANK[by] < RANK.get(old.get('by'), 0):
                continue    # sonnet לא דורס opus, גם לא ב---replace (25.9.2026: 339 נדרסו)
            elif replace or RANK[by] > RANK.get(old.get('by'), 0) or old.get('v') != common.PROMPT_VERSION \
                    or (common.bounced(old, kin) and not common.bounced(new, kin)):
                cache[str(key)] = new
                updated += 1
    return added, updated, dropped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--replace', action='store_true')
    ap.add_argument('--in-dir', default=common.IN_DIR)
    ap.add_argument('--out-dir', default=common.OUT_DIR)
    a = ap.parse_args()
    onto = common.load_json(common.ONTOLOGY)
    build = common.load_dev('buildlib', 'build-topics.py')
    topics_by_id = {t['id']: t for t in onto['topics']}
    moadim = {t['moed'] for t in onto['topics']}
    cache = common.load_json(common.CACHE)

    batches, broken = [], 0
    for f in sorted(os.listdir(a.out_dir)):
        if not f.endswith('.json'):
            continue
        by = 'opus' if f.endswith('.opus.json') else 'sonnet'
        name = f[:-len('.opus.json')] if by == 'opus' else f[:-5]
        src = os.path.join(a.in_dir, name + '.jsonl')
        if not os.path.exists(src):
            src += '.split'
        if not os.path.exists(src):
            broken += 1
            continue
        try:
            verdicts = json.load(open(os.path.join(a.out_dir, f), encoding='utf-8'))
            header = json.loads(open(src, encoding='utf-8').readline())['hdr']
        except (ValueError, KeyError):
            broken += 1
            continue
        header['th'] = common.topic_hash(header['moed'], onto['topics'], build.KIN)
        batches.append((name, header, verdicts, by))
    added, updated, dropped = merge(cache, batches, moadim, topics_by_id, a.replace, build.KIN)
    common.save_json(common.CACHE, cache, sort_keys=True)
    print('files=%d broken=%d added=%d updated=%d dropped=%d total=%d' % (
        len(batches), broken, added, updated, dropped, len(cache)))


if __name__ == '__main__':
    main()
