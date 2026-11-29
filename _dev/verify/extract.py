# -*- coding: utf-8 -*-
"""אצוות לאימות מקורות הגרף.

    python _dev/verify/extract.py [--topics _dev/topics-out.json] [--in-dir _dev/verify/in1]
                                  [--size 30] [--only sukkot,pesach] [--no-skip] [--displayed]

מתוך פלט המנוע נבחרים, לכל עניין, קטעי הגרף שלא נקראו: גשר (גמרא, ראשונים,
טור ושו"ע דרך עין משפט) ומפרשים על העוגן — עד PER_TOPIC מכל סוג, לפי ציון
יורד, ובנוסף כל קטע כזה שהקטלוג מציג בפועל (emit.pick). כל קטע נשלח עם הטקסט שלו (ממוסך).
האצוות לפי מועד: הכותרת נושאת את כל ענייני המועד, כדי שהסוכן יוכל להעביר קטע
לעניין אח. הפלט נכתב ל-outN המקביל (ראה PROMPT.md).
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vcommon as common  # noqa: E402
from devload import load_script  # noqa: E402
from topicgraph import library, ontology  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--topics', default=os.path.join(common.DEV, 'topics-out.json'))
    ap.add_argument('--in-dir', default=os.path.join(common.HERE, 'in'))
    ap.add_argument('--size', type=int, default=30)
    ap.add_argument('--only', default='')
    ap.add_argument('--no-skip', action='store_true')
    ap.add_argument('--displayed', action='store_true',
                    help='רק קטעים שהקטלוג מציג בפועל (סבבי סגירה)')
    ap.add_argument('--deep', type=int, default=1,
                    help='מכפיל ל-PER_TOPIC: קריאה עמוקה יותר בעניין שהזנב שלו ארוך (עם --only)')
    a = ap.parse_args()
    common.PER_TOPIC = {k: v * a.deep for k, v in common.PER_TOPIC.items()}

    nx = load_script('nidonx', 'nidon-extract.py')
    con = library.connect()
    onto = ontology.load(os.path.join(common.DEV, 'topics', 'moadim.json'))
    topics = {t['id']: t for t in onto['topics']}
    scopes = common.load_json(os.path.join(common.DEV, 'classify', 'scopes.json'))
    cache = common.load_json(common.CACHE)
    data = json.load(open(a.topics, encoding='utf-8'))
    only = set(a.only.split(',')) if a.only else None
    # מה שהקטלוג מציג בפועל נקרא תמיד, גם מעבר ל-PER_TOPIC המובילים.
    emit = load_script('emit', 'emit-topics-js.py')
    chosen = common.choose(data, only, shown_only=a.displayed, shown=lambda t: {
        (p['bookId'], p['index']) for p in emit.pick(t['sources'], emit.family(t['moed'], emit.KIN))})

    groups, skipped, total = {}, 0, 0
    for tid, ps in chosen.items():
        for p in ps:
            first, text = common.first_lines(con, p)
            k = common.key(p['book'], tid, p.get('head', ''), first)
            total += 1
            if not a.no_skip and k in cache and cache[k].get('v') == common.PROMPT_VERSION:
                skipped += 1
                continue
            item = {'id': k, 'topic': tid, 'book': nx.mask(p['book']), 'ref': nx.mask(p.get('head', '')),
                    'kind': 'mefarshim' if p.get('kind') == 'mefarshim' else 'makor',
                    'via': 'bridge' if p.get('via') == 'bridge' else 'commentary',
                    'text': nx.mask(text)}
            groups.setdefault(topics[tid]['moed'], []).append(item)

    out_dir = a.in_dir.replace(os.sep + 'in', os.sep + 'out').replace('/in', '/out')
    if os.path.isdir(a.in_dir) and os.listdir(a.in_dir) and os.path.isdir(out_dir) and os.listdir(out_dir):
        raise SystemExit('%s: יש כבר אצוות ופסקים — בחר --in-dir חדש' % a.in_dir)
    os.makedirs(a.in_dir, exist_ok=True)
    for f in os.listdir(a.in_dir):
        os.remove(os.path.join(a.in_dir, f))
    written, batches = 0, 0
    for moed, items in sorted(groups.items()):
        hdr = {'hdr': {'moed': moed, 'topics': [
            {'id': t['id'], 'name': t['name'], 'scope': scopes.get(t['id'], {}).get('scope', '')}
            for t in onto['topics'] if t['moed'] == moed and not t.get('content_only')]}}
        items.sort(key=lambda it: (it['topic'], it['book'], it['ref']))
        for i in range(0, len(items), a.size):
            name = '%s-%03d.jsonl' % (moed, i // a.size)
            with open(os.path.join(a.in_dir, name), 'w', encoding='utf-8', newline='\n') as out:
                out.write(json.dumps(hdr, ensure_ascii=False) + '\n')
                for it in items[i:i + a.size]:
                    out.write(json.dumps(it, ensure_ascii=False) + '\n')
                    written += 1
            batches += 1
    print('candidates=%d skipped_cached=%d items=%d batches=%d' % (total, skipped, written, batches))
    for moed, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print('   %-22s %4d items' % (moed, len(items)))


if __name__ == '__main__':
    main()
