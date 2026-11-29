# -*- coding: utf-8 -*-
"""בדיקות לבניית סט הזהב (_dev/gold): דגימה, מיזוג שני שופטים, הכרעות המשתמש.

הרצה: python -m unittest _dev/test_gold.py
"""

import importlib.util
import os
import random
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
GOLD = os.path.join(HERE, 'gold')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'classify'))


def load(name):
    spec = importlib.util.spec_from_file_location('gold_' + name, os.path.join(GOLD, name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


extract = load('extract')
merge = load('merge')
apply_ = load('apply')

TOPICS = [{'id': 'suk-a', 'name': 'א', 'moed': 'sukkot', 'group': 'g'},
          {'id': 'suk-b', 'name': 'ב', 'moed': 'sukkot', 'group': 'g'}]
BY_ID = {t['id']: t for t in TOPICS}
MOADIM = {'sukkot', 'pesach'}
HEADER = {'moed': 'sukkot', 'kin': [], 'topics': TOPICS}


def v(m='sukkot', t='suk-a', k='din', **kw):
    d = {'m': m, 't': t, 's': None, 'main': 1, 'conf': 3, 'k': k, 'new': ''}
    d.update(kw)
    return d


class Sample(unittest.TestCase):
    def units(self):
        out = []
        for i in range(40):
            band = ['llm', 'in:graph', 'out:passing', 'none'][i % 4]
            out.append({'toc': i, 'book': i % 3, 'band': band, 'dominant': 'sukkot' if i < 30 else 'pesach'})
        return out

    def test_stratified_and_deterministic(self):
        strata = {'llm': 3, 'in:graph': 2, 'out:passing': 1, 'none': 1}
        a = extract.sample(self.units(), strata, None, random.Random(1))
        b = extract.sample(self.units(), strata, None, random.Random(1))
        self.assertEqual([u['toc'] for u in a], [u['toc'] for u in b])
        per = {}
        for u in a:
            per[(u['dominant'], u['band'])] = per.get((u['dominant'], u['band']), 0) + 1
        self.assertEqual(per[('sukkot', 'llm')], 3)
        self.assertEqual(per[('pesach', 'in:graph')], 2)
        self.assertEqual(per[('sukkot', 'none')], 1)

    def test_only_filters_moadim(self):
        a = extract.sample(self.units(), {'llm': 5}, {'pesach'}, random.Random(1))
        self.assertTrue(all(u['dominant'] == 'pesach' for u in a))

    def test_non_candidates_are_sparse_free_units(self):
        scan = {'books': [{'dbId': 1, 'sections': [
            {'id': 10, 'hits': {'sukkot': 3}, 'chars': 3000, 'line': 5, 'headHits': {}, 'pathHits': {}, 'head': ''},
            {'id': 11, 'hits': {'sukkot': 9}, 'chars': 3000, 'line': 5, 'headHits': {}, 'pathHits': {}, 'head': ''},
            {'id': 12, 'hits': {'sukkot': 3}, 'chars': 3000, 'line': 5, 'headHits': {'sukkot': 1}, 'pathHits': {}, 'head': ''},
            {'id': 13, 'hits': {'sukkot': 3}, 'chars': 300, 'line': 5, 'headHits': {}, 'pathHits': {}, 'head': ''}]},
            {'dbId': 2, 'sections': [
            {'id': 20, 'hits': {'sukkot': 3}, 'chars': 3000, 'line': 5, 'headHits': {}, 'pathHits': {}, 'head': ''}]}]}
        out = extract.non_candidates(scan, free={1}, candidate_keys={(1, 11)}, kin={})
        self.assertEqual([u['toc'] for u in out], [10])
        self.assertEqual((out[0]['band'], out[0]['dominant']), ('none', 'sukkot'))


class Merge(unittest.TestCase):
    def test_agreement_disagreement_missing_invalid(self):
        items = [{'toc': 1, 'text': 'x'}, {'toc': 2, 'text': 'y'}, {'toc': 3}, {'toc': 4}]
        va = {'1': v(), '2': v(t='suk-a'), '3': v(), '4': v(t='nope')}
        vb = {'1': v(k='drush'), '2': v(t='suk-b'), '4': v()}
        agreed, review, stats = merge.merge([('sukkot-000', HEADER, items)], va, vb, MOADIM, BY_ID)
        self.assertEqual(set(agreed), {'1'})
        self.assertEqual(agreed['1']['k'], 'din')                 # השדות האחרים מהשופט א
        self.assertEqual([r['toc'] for r in review], [2, 3, 4])
        self.assertEqual(review[0]['text'], 'y')
        self.assertEqual((stats['agree'], stats['disagree'], stats['missing'], stats['invalid']), (1, 3, 1, 1))

    def test_agree_ignores_secondary_and_confidence(self):
        self.assertTrue(merge.agree(v(conf=1, s='suk-b'), v(conf=3)))
        self.assertFalse(merge.agree(v(m=None, t=None), v()))


class Apply(unittest.TestCase):
    def test_user_decision_wins_and_gold_accumulates(self):
        sample = {'strata': 'pilot', 'items': {'1': {'band': 'llm', 'book': 7}, '2': {'band': 'none', 'book': 8}}}
        agreed = {'1': v()}
        decisions = {'2': v(m=None, t=None, k='mention'), '1': v(t='suk-b')}
        items, added, updated = apply_.build([], agreed, decisions, sample)
        self.assertEqual((added, updated), (2, 0))
        by = {it['toc']: it for it in items}
        self.assertEqual((by[1]['topic'], by[1]['source'], by[1]['band'], by[1]['strata']), ('suk-b', 'user', 'llm', 'pilot'))
        self.assertEqual((by[2]['moed'], by[2]['kind'], by[2]['book']), (None, 'mention', 8))
        items2, added2, updated2 = apply_.build(items, {'3': v()}, {}, {'strata': 'full', 'items': {'3': {'band': 'in:graph'}}})
        self.assertEqual((len(items2), added2, updated2), (3, 1, 0))

    def test_tie_breaker_and_decisions_scoped_to_sample(self):
        old = [{'toc': 1, 'book': 7, 'moed': 'sukkot', 'topic': 'suk-a', 'secondary': None, 'main': 1,
                'kind': 'din', 'source': 'user', 'band': 'llm', 'strata': 'pilot'}]
        sample = {'strata': 'full', 'items': {'5': {'band': 'llm', 'book': 9}, '6': {'band': 'none', 'book': 9}}}
        decisions = {'1': v(t='suk-b'), '6': v(t='suk-b')}      # 1 — הכרעת פיילוט, לא נוגעים בה
        ties = {'5': v(t='suk-b'), '6': v()}
        items, added, updated = apply_.build(old, {}, decisions, sample, ties)
        by = {it['toc']: it for it in items}
        self.assertEqual((added, updated), (2, 0))
        self.assertEqual(by[1], old[0])
        self.assertEqual((by[5]['source'], by[5]['topic']), ('tie', 'suk-b'))
        self.assertEqual((by[6]['source'], by[6]['topic']), ('user', 'suk-b'))


if __name__ == '__main__':
    unittest.main()
