# -*- coding: utf-8 -*-
"""דגימת סט הזהב וחילוץ הטקסט המלא לשני שופטים בלתי תלויים.

    python _dev/gold/extract.py --strata pilot --only chanuka,purim,taanit-esther,arba-parshiyot
    python _dev/gold/extract.py --strata full
    python _dev/gold/extract.py --tocs ids.txt --in-dir _dev/gold/in5 --sample _dev/gold/sample5.json

הדגימה מדורגת לפי מועד שולט ולפי פס: `llm`, `in:graph`, `out:passing` (מתוך
candidates.json) ו-`none` — יחידות בספרים חופשיים עם 2–5 אזכורים שאינן מועמדות
כלל (מתוך library-scan.json). שתי השכבות האחרונות מודדות את ה-recall של
הכללים, לא רק של הסוכן. הדגימה דטרמיניסטית (זרע קבוע).

פלט: `in/<moed>-NNN.jsonl` — כותרת כמו בסיווג (העניינים של המועד ומשפחתו) ואז
פריטים בלי רמזים ובלי נידון: {"toc","book","cat","head","path","text"(≤3000 ממוסך),
"counts"}; ו-`sample.json` — המטא של הדגימה (פס, מועד, ספר, שורה) למיזוג ולדוח.
מדפיס מספרים בלבד.
"""

import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))              # _dev/gold
DEV = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(DEV, 'classify'))
sys.path.insert(0, DEV)
import common  # noqa: E402
from topicgraph import library, ontology, sections, selection, layers  # noqa: E402
from topicgraph import candidates as cd  # noqa: E402

IN_DIR = os.path.join(HERE, 'in')
SAMPLE = os.path.join(HERE, 'sample.json')
TEXT_CHARS = 3000
BATCH = 10
SEED = 20260923
STRATA = {
    'pilot': {'llm': 30, 'in:graph': 10, 'out:passing': 10, 'none': 10},
    'full': {'llm': 8, 'in:graph': 2, 'out:passing': 2, 'none': 2},      # לכל מועד; ראה --min
    # הרחבה לשאר המועדים (26.9.2026): ~8 לכל מועד, סה"כ כ-200 מעל 207 של הפיילוט.
    'rest': {'llm': 5, 'in:graph': 1, 'out:passing': 1, 'none': 1},
    # המסנן הנלמד (recall/): יחידות שהוא שלח לסוכנים, כדי למדוד גם את הפס שלו.
    'recall': {'recall': 3},
}


def sample(units, strata, per_moed, rnd):
    """units: [dict עם band ו-dominant] → הנבחרים, לפי פס ומועד."""
    pools = {}
    for u in units:
        band = u['band'] if u['band'] in strata else None
        moed = u.get('batch') or u.get('dominant')
        if band and (per_moed is None or moed in per_moed):
            pools.setdefault((moed, band), []).append(u)
    chosen = []
    for (moed, band), pool in sorted(pools.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        pool = sorted(pool, key=lambda u: (u['book'], u['toc']))
        rnd.shuffle(pool)
        chosen += pool[:strata[band]]
    return chosen


def non_candidates(scan, free, candidate_keys, kin, lo=2, hi=5):
    out = []
    for book in scan['books']:
        bid = book['dbId']
        if bid not in free:
            continue
        for sec in book['sections']:
            total = sum(sec['hits'].values())
            if (lo <= total <= hi and cd.MIN_CHARS <= sec['chars'] <= cd.MAX_CHARS
                    and sec['line'] >= 0 and (bid, sec['id']) not in candidate_keys
                    and not sec['headHits'] and not sec['pathHits']):
                dom, _ = cd.dominant(sec['hits'], kin)
                out.append({'toc': sec['id'], 'book': bid, 'index': sec['line'], 'head': sec['head'],
                            'chars': sec['chars'], 'counts': sec['hits'], 'band': 'none',
                            'dominant': dom, 'path': None, 'layer': None})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--strata', default='pilot', choices=sorted(STRATA))
    ap.add_argument('--only', default='')
    ap.add_argument('--candidates', default=os.path.join(DEV, 'candidates.json'))
    ap.add_argument('--scan', default=os.path.join(DEV, 'library-scan.json'))
    ap.add_argument('--tocs', default='', help='קובץ מזהי toc: שיפוט מחדש של אלה בלבד, בלי דגימה')
    ap.add_argument('--in-dir', default=IN_DIR)
    ap.add_argument('--sample', default=SAMPLE)
    ap.add_argument('--recall', default=os.path.join(DEV, 'recall', 'recall-candidates.json'),
                    help='יחידות הפס recall (המסנן הנלמד), לסטרטה recall')
    a = ap.parse_args()

    build = common.load_dev('buildlib', 'build-topics.py')
    nx = common.load_dev('nidonx', 'nidon-extract.py')
    kin = build.KIN
    con = library.connect(build.DB)
    onto = ontology.load(common.ONTOLOGY)
    topics = onto['topics']
    policy = onto.get('policy', {})
    scopes = common.load_json(common.SCOPES)
    titles = dict(con.execute('SELECT id, title FROM book'))
    layer_of, _ = layers.build(con)

    data = json.load(open(a.candidates, encoding='utf-8'))
    units = list(data['units'])
    free = selection.free_books(con, policy.get('open_categories', ()))
    scan = json.load(open(a.scan, encoding='utf-8'))
    keys = {(u['book'], u['toc']) for u in units}
    units += non_candidates(scan, free, keys, kin)
    if os.path.exists(a.recall):
        units += [u for u in json.load(open(a.recall, encoding='utf-8'))['units']
                  if (u['book'], u['toc']) not in keys]
    # --only: המועדים המפורשים בלבד (בלי הרחבה למשפחה).
    per_moed = {m.strip() for m in a.only.split(',') if m.strip()} if a.only else None
    if a.tocs:
        wanted = {int(x) for x in open(a.tocs, encoding='utf-8').read().split()}
        seen, chosen = set(), []
        for u in units:
            if u['toc'] in wanted and u['toc'] not in seen:
                seen.add(u['toc'])
                chosen.append(u)
    else:
        chosen = sample(units, STRATA[a.strata], per_moed, random.Random(SEED))

    os.makedirs(a.in_dir, exist_ok=True)
    for f in os.listdir(a.in_dir):
        os.remove(os.path.join(a.in_dir, f))
    ex = common.load_dev('clsx', os.path.join('classify', 'extract.py'))
    meta, groups = {}, {}
    for u in chosen:
        moed = u.get('batch') or u.get('dominant') or 'none'
        groups.setdefault(moed, []).append(u)
        meta[str(u['toc'])] = {'band': u['band'], 'moed': moed, 'book': u['book'],
                               'index': u['index'], 'head': u['head'], 'title': titles.get(u['book'], '')}
    written = 0
    for moed, us in sorted(groups.items()):
        header = json.dumps(ex.header_for(moed, topics, kin, scopes), ensure_ascii=False) \
            if moed != 'none' else json.dumps({'hdr': {'moed': None, 'kin': [], 'topics': []}})
        for i in range(0, len(us), BATCH):
            name = '%s-%03d.jsonl' % (moed, i // BATCH)
            with open(os.path.join(a.in_dir, name), 'w', encoding='utf-8', newline='\n') as out:
                out.write(header + '\n')
                for u in us[i:i + BATCH]:
                    lines = [c for _, c in sections.lines(con, u['toc'], 600)]
                    text = nx.opening(lines, u['head'], TEXT_CHARS)
                    us_ = sections.book_units(con, u['book'])
                    out.write(json.dumps({
                        'toc': u['toc'], 'book': nx.mask(titles.get(u['book'], '')),
                        'cat': u.get('layer') or layer_of(u['book']), 'head': nx.mask(u['head']),
                        'path': [nx.mask(p) for p in (u.get('path') or sections.path_of(us_, u['toc']))],
                        'text': text, 'counts': u['counts']}, ensure_ascii=False) + '\n')
                    written += 1
    common.save_json(a.sample, {'strata': 'tocs' if a.tocs else a.strata, 'only': a.only, 'items': meta}, sort_keys=True)
    by_band = {}
    for u in chosen:
        by_band[u['band']] = by_band.get(u['band'], 0) + 1
    print('sampled=%d batches=%d %s' % (written, sum((len(v) + BATCH - 1) // BATCH for v in groups.values()),
                                        ' '.join('%s=%d' % kv for kv in sorted(by_band.items()))))


if __name__ == '__main__':
    main()
