# -*- coding: utf-8 -*-
"""בניית סט הזהב: הסכמות השופטים + הכרעות המשתמש מדף הביקורת → moadim-gold.json.

    python _dev/gold/apply.py

קורא agreed.json, sample.json ו-_out/gold-review.json (מה שדף הביקורת שמר דרך
PUT /__save/). פריט שאין לו הכרעה עדיין — נשאר בחוץ. פריטים קיימים בזהב
נשמרים (הזהב מצטבר בין פיילוט לריצה מלאה). מדפיס מספרים בלבד.

moadim-gold.json: {"version", "db_sig", "items": [{"toc", "book", "moed", "topic",
"secondary", "main", "kind", "source": "agree|user", "band", "strata"}]}
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(DEV, 'classify'))
import common  # noqa: E402

GOLD = os.path.join(HERE, 'moadim-gold.json')
AGREED = os.path.join(HERE, 'agreed.json')
SAMPLE = os.path.join(HERE, 'sample.json')
DECISIONS = os.path.join(HERE, '_out', 'gold-review.json')
TIES = os.path.join(HERE, 'ties.json')


def item(toc, v, meta, source, strata):
    return {'toc': int(toc), 'book': meta.get('book'), 'moed': v.get('m'), 'topic': v.get('t'),
            'secondary': v.get('s'), 'main': v.get('main'), 'kind': v.get('k'),
            'source': source, 'band': meta.get('band'), 'strata': strata}


def build(gold_items, agreed, decisions, sample, ties=None):
    """מחזיר (פריטים, נוספו, עודכנו). הכרעות (משתמש/שופט שלישי) חלות רק על פריטי
    המדגם הנוכחי: הכרעות של מדגם קודם כבר בזהב, והחלה חוזרת הייתה מוחקת את ה-meta שלהן."""
    by_toc = {it['toc']: it for it in gold_items}
    added = updated = 0
    strata = sample.get('strata', '')
    meta = sample.get('items', {})
    in_sample = (lambda toc: str(toc) in meta) if meta else (lambda toc: True)
    ties = {k: x for k, x in (ties or {}).items() if in_sample(k)}
    decisions = {k: x for k, x in decisions.items() if in_sample(k)}
    final = dict(agreed)
    final.update(ties)                          # שופט שלישי מכריע במחלוקת
    final.update(decisions)                     # הכרעת המשתמש גוברת על הכול
    for toc, v in final.items():
        source = 'user' if toc in decisions else 'tie' if toc in ties else 'agree'
        new = item(toc, v, meta.get(str(toc), {}), source, strata)
        old = by_toc.get(new['toc'])
        if old is None:
            added += 1
        elif old != new:
            updated += 1
        by_toc[new['toc']] = new
    return sorted(by_toc.values(), key=lambda it: it['toc']), added, updated


def main():
    build_mod = common.load_dev('buildlib', 'build-topics.py')
    gold = common.load_json(GOLD, {'version': 1, 'items': []})
    agreed = common.load_json(AGREED)
    decisions = common.load_json(DECISIONS)
    sample = common.load_json(SAMPLE)
    ties = common.load_json(TIES)
    items, added, updated = build(gold.get('items', []), agreed, decisions, sample, ties)
    gold.update({'version': 1, 'db_sig': common.db_sig(build_mod.DB), 'items': items})
    common.save_json(GOLD, gold)
    review = {str(x['toc']) for x in common.load_json(os.path.join(HERE, 'review.json'), [])}
    print('gold=%d added=%d updated=%d agreed=%d tie=%d user=%d pending=%d' % (
        len(items), added, updated, len(agreed), len(ties),
        len(review & set(decisions)), len(review - set(ties) - set(decisions))))


if __name__ == '__main__':
    main()
