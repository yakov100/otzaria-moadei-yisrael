# -*- coding: utf-8 -*-
"""סריקת הספרייה במסנן הנלמד: ציון "עוסק במועד" לכל יחידה בספרים החופשיים.

שני שלבים:
  python _dev/recall/score.py                  — סריקה (מקבילית, ממשיכה מנקודת השמירה)
  python _dev/recall/score.py --emit 0.8       — בונה recall-candidates.json מהציונים

הסריקה מדלגת על יחידות שהצנרת כבר מטפלת בהן (במטמון, או בפסים in:*/llm/llm:capped של
candidates.json), על ספרים "על הסדר" (policy.systematic) ועל יחידות זעירות/ענקיות.
progress.jsonl: שורה לכל ספר — [toc, ציון] לכל יחידה, ופרטים מלאים רק מעל MIN_KEEP.
recall-candidates.json באותו מבנה כמו candidates.json (band='recall'), כך ש-
classify/extract.py --band recall ו-build-topics.py קוראים אותו כרגיל.
אינו מדפיס טקסט ספרים.
"""

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data  # noqa: E402
import features  # noqa: E402
import model as mdl  # noqa: E402
from topicgraph import layers, ontology, sections  # noqa: E402

PROGRESS = os.path.join(data.RECALL, 'progress.jsonl')
OUT = os.path.join(data.RECALL, 'recall-candidates.json')
REPORT = os.path.join(data.RECALL, 'score-report.txt')
MODEL = os.path.join(data.RECALL, 'model.json')
HANDLED = {'in:graph', 'in:profile', 'llm', 'llm:capped'}
MIN_KEEP = 0.3          # מתחת לזה נשמר רק הציון (לכיול), בלי פרטים
MAX_CHARS = 80000

_st = {}


def _init(db, model_path, skip):
    _st['con'] = data.connect(db)
    _st['model'] = mdl.load(model_path)
    _st['skip'] = skip


def score_book(bid):
    con, model, skip = _st['con'], _st['model'], _st['skip']
    sections._UNITS.clear()           # מטמון היחידות של lines() — ספר אחד בכל פעם
    us = sections.book_units(con, bid)
    scores, keep = [], []
    for toc, chars in data.book_unit_roots(con, bid, us):
        if toc in skip or chars > MAX_CHARS:
            continue
        counts = {}
        b = features.unit_bag(con, toc, counts=counts)
        if not b:
            continue
        rel = round(mdl.relevance(model, b), 4)
        scores.append([toc, rel])
        if rel >= MIN_KEEP:
            top = mdl.moed_scores(model, mdl.restrict(b, model['vocab_set']))
            moed = top[0][0] if top else None
            u = us[toc]
            keep.append({'toc': toc, 'rel': rel, 'chars': chars, 'moed': moed,
                         'alt': [m for m, _ in top[1:3]], 'why': mdl.why(model, b, moed),
                         'counts': counts, 'head': u['head'], 'index': u['index'],
                         'level': u['level'], 'parent': u['parent'],
                         'path': sections.path_of(us, toc)})
    return bid, scores, keep


def skip_set(cache, candidates_path):
    skip = {int(t) for t in cache}
    if os.path.exists(candidates_path):
        with open(candidates_path, encoding='utf-8') as f:
            units = json.load(f)['units']
        for u in units:
            if u['band'] in HANDLED:
                skip.add(u['toc'])
    return skip


def books_to_scan(con, free):
    """ספרים חופשיים שאינם על הסדר, לפי מזהה."""
    policy = ontology.load(data.ONTOLOGY).get('policy', {})
    titles = dict(con.execute('SELECT id, title FROM book'))
    return sorted(b for b in free if not ontology.policy_match(
        titles.get(b, ''), policy.get('systematic', []), policy.get('except', [])))


def scan(a):
    con = data.connect(a.db)
    books = books_to_scan(con, data.free_books(con))
    done = set()
    if os.path.exists(PROGRESS):
        for line in open(PROGRESS, encoding='utf-8'):
            done.add(json.loads(line)['book'])
    todo = [b for b in books if b not in done]
    if a.limit:
        todo = todo[:a.limit]
    skip = skip_set(data.load_cache(), data.CANDIDATES)
    print('ספרים: %d, נסרקו: %d, לסריקה: %d, דילוג: %d יחידות' % (
        len(books), len(done), len(todo), len(skip)), flush=True)
    t0 = time.time()
    with open(PROGRESS, 'a', encoding='utf-8', newline='\n') as out, \
            Pool(a.workers, initializer=_init, initargs=(a.db, a.model, skip)) as pool:
        for n, (bid, scores, keep) in enumerate(pool.imap_unordered(score_book, todo), 1):
            out.write(json.dumps({'book': bid, 'scores': scores, 'keep': keep},
                                 ensure_ascii=False) + '\n')
            out.flush()
            if n % 200 == 0:
                print('  ספרים: %d/%d (%.0f שניות)' % (n, len(todo), time.time() - t0), flush=True)
    print('הסתיים: %.0f שניות' % (time.time() - t0), flush=True)


def load_progress(path=PROGRESS):
    for line in open(path, encoding='utf-8'):
        yield json.loads(line)


def row_for(k, bid, title, layer, cat, gen):
    """שורה במבנה של candidates.json (ראה candidates.new_unit)."""
    total = sum(k['counts'].values())
    return {
        'toc': k['toc'], 'book': bid, 'title': title, 'index': k['index'], 'chars': k['chars'],
        'head': k['head'], 'path': k['path'], 'level': k['level'], 'parent': k['parent'],
        'layer': layer, 'cat': cat, 'gen': gen, 'free': True, 'flag': '', 'seder': False,
        'counts': k['counts'], 'head_counts': {}, 'path_counts': {},
        'dens': round(total * 1000.0 / k['chars'], 2) if k['chars'] else 0.0,
        'dominant': None, 'share': 0.0, 'book_share': {}, 'title_moed': None,
        'graph': [], 'prof': [], 'moeds': [k['moed']] + k['alt'], 'batch': k['moed'],
        'band': 'recall', 'topic': '', 'rel': k['rel'], 'why': k['why'],
    }


def emit(a):
    con = data.connect(a.db)
    titles = dict(con.execute('SELECT id, title FROM book'))
    gens = dict(con.execute('SELECT bg.bookId, g.name FROM book_generation bg '
                            'JOIN generation g ON g.id = bg.generationId'))
    layer_of, cat_of = layers.build(con)
    rows, total, per_moed = [], 0, {}
    for rec in load_progress():
        bid = rec['book']
        total += len(rec['scores'])
        for k in rec['keep']:
            if k['rel'] < a.emit or not k['moed']:
                continue
            rows.append(row_for(k, bid, titles.get(bid, ''), layer_of(bid),
                                list(reversed(cat_of(bid)))[:2], gens.get(bid, '')))
            per_moed[k['moed']] = per_moed.get(k['moed'], 0) + 1
    rows.sort(key=lambda u: (u['book'], u['index']))
    json.dump({'db': a.db, 'generated': time.strftime('%Y-%m-%d %H:%M'), 'threshold': a.emit,
               'units': rows}, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    lines = ['סף %.2f: %d יחידות מתוך %d שנסרקו (%d אצוות של 25)' % (
        a.emit, len(rows), total, sum((n + 24) // 25 for n in per_moed.values()))]
    for m, n in sorted(per_moed.items(), key=lambda kv: -kv[1]):
        lines.append('  %-22s %5d' % (m, n))
    open(REPORT, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default=data.DB)
    ap.add_argument('--model', default=MODEL)
    ap.add_argument('--workers', type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument('--limit', type=int, default=0, help='בדיקת עשן: רק N ספרים')
    ap.add_argument('--emit', type=float, default=None, help='סף: בונה recall-candidates.json')
    a = ap.parse_args()
    if a.emit is not None:
        emit(a)
    else:
        scan(a)


if __name__ == '__main__':
    main()
