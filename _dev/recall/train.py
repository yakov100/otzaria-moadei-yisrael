# -*- coding: utf-8 -*-
"""אימון המסנן הנלמד מהפסקים שבמטמון.

  חיוביים — יחידות שהסוכנים פסקו עליהן מועד (m).
  שליליים — יחידות שנפסק עליהן "לא על מועד", ועוד מדגם אקראי של יחידות מהספרים
            החופשיים שאינן במטמון (רובן הגדול אינו על מועד; בלעדיהן המסנן לא
            רואה אף פעם קטע "רגיל" בלי אזכורים).
  פריטי הזהב מוצאים מהאימון ומשמשים למדידה.

פלט: recall/model.json, recall/concepts-report.txt (מושגים לבדיקת המשתמש),
recall/train-report.txt (מספרים בלבד). אינו מדפיס טקסט ספרים.

הרצה: python _dev/recall/train.py [--random 8000] [--workers 12]
"""

import argparse
import json
import os
import random
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data  # noqa: E402
import features  # noqa: E402
import model as mdl  # noqa: E402

REJECT = os.path.join(data.RECALL, 'concepts-reject.json')

_con = None


def _init(db):
    global _con
    _con = data.connect(db)


def _bag(toc):
    try:
        return toc, features.unit_bag(_con, toc)
    except Exception:            # יחידה שנמחקה מהספרייה מאז הסיווג
        return toc, {}


def featurize(tocs, db, workers):
    out, t0 = {}, time.time()
    with Pool(workers, initializer=_init, initargs=(db,)) as pool:
        for n, (toc, b) in enumerate(pool.imap_unordered(_bag, tocs, chunksize=20), 1):
            out[toc] = b
            if n % 2000 == 0:
                print('  תכונות: %d/%d (%.0f שניות)' % (n, len(tocs), time.time() - t0), flush=True)
    return out


def _roots(bid):
    return [t for t, _ in data.book_unit_roots(_con, bid)]


def random_units(db, free, exclude, n, workers, seed=mdl.SEED):
    """n יחידות אקראיות מספרים חופשיים, שאינן ב-exclude."""
    books = sorted(free)
    rnd = random.Random(seed)
    rnd.shuffle(books)
    books = books[:max(400, n // 10)]
    pool_units = []
    with Pool(workers, initializer=_init, initargs=(db,)) as pool:
        for roots in pool.imap(_roots, books, chunksize=5):
            pool_units += [t for t in roots if t not in exclude]
    pool_units.sort()
    rnd.shuffle(pool_units)
    return pool_units[:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=data.DB)
    ap.add_argument('--random', type=int, default=8000, help='יחידות אקראיות כשליליים')
    ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--out', default=os.path.join(data.RECALL, 'model.json'))
    ap.add_argument('--limit', type=int, default=0, help='בדיקת עשן: רק N יחידות מהמטמון')
    a = ap.parse_args()
    t0 = time.time()

    cache = data.load_cache()
    gold = data.gold_items()
    gold_tocs = {int(x['toc']) for x in gold}
    labeled = {int(t): v.get('m') for t, v in cache.items() if int(t) not in gold_tocs}
    if a.limit:
        labeled = dict(sorted(labeled.items())[:a.limit])

    con = data.connect(a.db)
    free = data.free_books(con)
    rand = random_units(a.db, free, set(labeled) | gold_tocs, a.random, a.workers)
    print('מטמון: %d (זהב הוצא: %d), אקראיות: %d' % (len(labeled), len(gold_tocs), len(rand)),
          flush=True)

    tocs = sorted(labeled) + rand
    bags = featurize(tocs, a.db, a.workers)
    reject = json.load(open(REJECT, encoding='utf-8')) if os.path.exists(REJECT) else []

    train = [(t, bags[t], labeled.get(t)) for t in tocs if bags.get(t)]
    vocab = mdl.vocabulary([b for _, b, _ in train], reject=reject)
    xs = [mdl.restrict(b, vocab) for _, b, _ in train]
    ys = [1 if m else 0 for _, _, m in train]
    print('אוצר מילים: %d, יחידות: %d (חיוביות %d)' % (len(vocab), len(xs), sum(ys)), flush=True)

    w, bias = mdl.train_relevance(xs, ys)
    conc = mdl.concepts(xs, [m for _, _, m in train], vocab)
    model = {'generated': time.strftime('%Y-%m-%d %H:%M'), 'vocab': sorted(vocab),
             'w': w, 'bias': bias, 'concepts': conc,
             'trained': {'labeled': len(labeled), 'random': len(rand), 'positive': sum(ys)}}
    json.dump(model, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    model['vocab_set'] = vocab

    # מדידה על הזהב המוחזק
    gbags = featurize(sorted(gold_tocs), a.db, a.workers)
    rows = []
    for x in gold:
        b = gbags.get(int(x['toc']))
        if not b:
            continue
        rel = mdl.relevance(model, b)
        top = mdl.moed_scores(model, mdl.restrict(b, vocab))
        rows.append({'toc': int(x['toc']), 'moed': x.get('moed'), 'band': x.get('band', ''),
                     'rel': round(rel, 4), 'pred': top[0][0] if top else None})
    json.dump(rows, open(os.path.join(data.RECALL, 'gold-scores.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=0)
    report(model, rows, time.time() - t0)


def report(model, rows, secs):
    import moed_terms  # noqa: F401  (נטען דרך data)
    from topicgraph.candidates import family
    kin = _kin()
    lines = ['אימון: %(labeled)d מטמון, %(random)d אקראיות, %(positive)d חיוביות' % model['trained'],
             'אוצר מילים: %d, משקלות: %d' % (len(model['vocab']), len(model['w'])), '']
    auc = mdl.auc([r['rel'] for r in rows], [1 if r['moed'] else 0 for r in rows])
    lines.append('זהב: %d פריטים, AUC רלוונטיות: %.3f' % (len(rows), auc))
    bands = sorted({r['band'] for r in rows})
    for band in bands:
        rs = [r for r in rows if r['band'] == band]
        a = mdl.auc([r['rel'] for r in rs], [1 if r['moed'] else 0 for r in rs])
        lines.append('  %-12s %4d פריטים, %3d חיוביים, AUC %.3f' % (
            band, len(rs), sum(1 for r in rs if r['moed']), a))
    pos = [r for r in rows if r['moed']]
    hit = sum(1 for r in pos if r['pred'] and (r['pred'] in family(r['moed'], kin)
                                                or r['moed'] in family(r['pred'], kin)))
    lines.append('מועד נכון (משפחה) בחיוביי הזהב: %d/%d' % (hit, len(pos)))
    lines.append('זמן: %.0f שניות' % secs)
    open(os.path.join(data.RECALL, 'train-report.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')

    out = []
    for m, lo in sorted(model['concepts'].items()):
        out.append('== %s (%d)' % (m, len(lo)))
        out.append('  ' + ' | '.join(list(lo)[:40]))
    open(os.path.join(data.RECALL, 'concepts-report.txt'), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
    print('\n'.join(lines), flush=True)


def _kin():
    from devload import load_script
    return load_script('buildlib', 'build-topics.py').KIN


if __name__ == '__main__':
    main()
