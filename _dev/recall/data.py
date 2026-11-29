# -*- coding: utf-8 -*-
"""קלט משותף למסנן הנלמד: הספרייה, הספרים החופשיים, יחידות של ספר, מטמון וזהב."""

import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # _dev
RECALL = os.path.join(HERE, 'recall')
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from topicgraph import ontology, sections, selection  # noqa: E402
from topicgraph.library import DB, connect  # noqa: E402,F401
ONTOLOGY = os.path.join(HERE, 'topics', 'moadim.json')
CACHE = os.path.join(HERE, 'classify', 'cache.json')
GOLD = os.path.join(HERE, 'gold', 'moadim-gold.json')
CANDIDATES = os.path.join(HERE, 'candidates.json')


def free_books(con, onto_path=ONTOLOGY):
    policy = ontology.load(onto_path).get('policy', {})
    return selection.free_books(con, policy.get('open_categories', ()))


def book_unit_roots(con, bid, us=None):
    """[(toc, chars)] — יחידות רגילות של הספר (לא זעירות ולא ענקיות), לפי סדר הספר."""
    us = us if us is not None else sections.units(con, bid)
    roots = {}
    for toc in us:
        root, flag = sections.unit_of(us, toc)
        if flag == '' and root not in roots and us[root]['index'] >= 0:
            roots[root] = sections.unit_chars(us, root)
    return sorted(roots.items(), key=lambda kv: us[kv[0]]['index'])


def load_cache(path=CACHE):
    return json.load(open(path, encoding='utf-8'))


def gold_tocs(path=GOLD):
    g = json.load(open(path, encoding='utf-8'))
    return {int(x['toc']) for x in g['items']}


def gold_items(path=GOLD):
    return json.load(open(path, encoding='utf-8'))['items']
