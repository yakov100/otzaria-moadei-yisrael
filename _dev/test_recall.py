# -*- coding: utf-8 -*-
"""בדיקות למסנן הנלמד (_dev/recall): מיסוך שמות, תכונות, אימון דטרמיניסטי, מושגים,
כיול ותאימות השורות לצנרת הסיווג.

הרצה: python -m unittest _dev/test_recall.py
"""

import importlib.util
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REC = os.path.join(HERE, 'recall')
sys.path.insert(0, HERE)
sys.path.insert(0, REC)
sys.path.insert(0, os.path.join(HERE, 'classify'))

import features  # noqa: E402
import model as mdl  # noqa: E402
import calibrate  # noqa: E402
import moed_terms as mt  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class MaskTest(unittest.TestCase):
    def test_every_term_is_masked(self):
        for moed, terms in mt.TERMS:
            for t in terms:
                words = features.masked_words('אמר ' + t + ' שם')
                self.assertNotIn(t, ' '.join(words), (moed, 'term leaked'))
                self.assertIn(features.MOED, words)

    def test_prefixed_term_is_masked_and_counted(self):
        counts = {}
        words = features.masked_words('ובפסח שותים כוס', counts)
        self.assertEqual(words[0], features.MOED)
        self.assertEqual(counts, {'pesach': 1})
        self.assertIn('כוס', words)

    def test_final_letters_and_quotes_normalized(self):
        words = features.masked_words('ש"ס מים')
        self.assertIn('שס', words)
        self.assertIn('מימ', words)

    def test_no_moed_feature_survives_in_concepts(self):
        bags = [features.bag(features.masked_words('בפסח אוכלים מצה ושותים כוס')) for _ in range(10)]
        vocab = mdl.vocabulary(bags, min_df=1)
        conc = mdl.concepts(bags, ['pesach'] * 5 + [None] * 5, vocab, min_df=1)
        for lo in conc.values():
            self.assertFalse([k for k in lo if 'MOED' in k])


class BagTest(unittest.TestCase):
    def test_pairs_need_repetition(self):
        b = features.bag(['א1', 'ב1', 'ג1'])
        self.assertNotIn('א1 ב1', b)
        b = features.bag(['נר', 'איש', 'נר', 'איש'])
        self.assertIn('נר איש', b)

    def test_moed_pair_dropped(self):
        b = features.bag(['MOED', 'MOED', 'MOED', 'MOED'])
        self.assertNotIn('MOED MOED', b)


def toy():
    pos = [{'שופר': 1.0, 'תקיעה': 1.0, 'אמר': 0.5}] * 20
    neg = [{'שור': 1.0, 'נזק': 1.0, 'אמר': 0.5}] * 20
    return pos + neg, [1] * 20 + [0] * 20


class ModelTest(unittest.TestCase):
    def test_training_is_deterministic(self):
        xs, ys = toy()
        self.assertEqual(mdl.train_relevance(xs, ys), mdl.train_relevance(xs, ys))

    def test_relevance_separates(self):
        xs, ys = toy()
        w, b = mdl.train_relevance(xs, ys)
        m = {'w': w, 'bias': b, 'vocab_set': {'שופר', 'תקיעה', 'אמר', 'שור', 'נזק'}}
        self.assertGreater(mdl.relevance(m, {'שופר': 1.0}), 0.5)
        self.assertLess(mdl.relevance(m, {'נזק': 1.0}), 0.5)
        self.assertLess(mdl.relevance(m, {'לא ידוע': 1.0}), 0.99)

    def test_concepts_and_why(self):
        xs, _ = toy()
        moeds = ['rosh-hashana'] * 20 + [None] * 20
        vocab = mdl.vocabulary(xs, min_df=1)
        conc = mdl.concepts(xs, moeds, vocab, min_df=5)
        self.assertEqual(set(conc), {'rosh-hashana'})
        self.assertIn('שופר', conc['rosh-hashana'])
        self.assertNotIn('אמר', conc['rosh-hashana'])           # מופיעה בשני הצדדים
        m = {'concepts': conc}
        self.assertEqual(mdl.moed_scores(m, {'שופר': 1.0})[0][0], 'rosh-hashana')
        self.assertEqual(mdl.why(m, {'שופר': 1.0, 'נזק': 1.0}, 'rosh-hashana'), ['שופר'])

    def test_auc(self):
        self.assertEqual(mdl.auc([0.9, 0.8, 0.1, 0.2], [1, 1, 0, 0]), 1.0)
        self.assertEqual(mdl.auc([0.5, 0.5], [1, 0]), 0.5)

    def test_reject_removes_feature(self):
        xs, _ = toy()
        self.assertNotIn('שופר', mdl.vocabulary(xs, min_df=1, reject=['שופר']))


class CalibrateTest(unittest.TestCase):
    def test_table(self):
        gold = [{'band': 'none', 'moed': 'purim', 'rel': 0.9},
                {'band': 'none', 'moed': 'purim', 'rel': 0.4},
                {'band': 'llm', 'moed': None, 'rel': 0.95}]
        rows = calibrate.table(gold, [0.1, 0.5, 0.92], thresholds=[0.5, 0.9])
        t, per, neg, lib = rows[0]
        self.assertEqual((t, per['none'], per['llm'], neg, lib), (0.5, (1, 2), (0, 0), 1, 2))
        self.assertEqual(rows[1][3], 1)


class PipelineCompatTest(unittest.TestCase):
    def setUp(self):
        self.score = load('recall_score', os.path.join(REC, 'score.py'))
        self.extract = load('extract', os.path.join(HERE, 'classify', 'extract.py'))

    def keep(self, **kw):
        k = {'toc': 11, 'rel': 0.91, 'chars': 4000, 'moed': 'chanuka', 'alt': ['purim'],
             'why': ['נר'], 'counts': {}, 'head': 'סימן א', 'index': 3, 'level': 2,
             'parent': 10, 'path': ['חלק א']}
        k.update(kw)
        return k

    def test_row_shape_matches_candidates(self):
        u = self.score.row_for(self.keep(), 5, 'ספר', 'shut', ['שו"ת'], '')
        for key in ('toc', 'book', 'title', 'index', 'chars', 'head', 'path', 'layer', 'counts',
                    'graph', 'prof', 'moeds', 'batch', 'band', 'free', 'seder'):
            self.assertIn(key, u)
        self.assertEqual((u['band'], u['batch']), ('recall', 'chanuka'))

    def test_row_goes_to_its_moed_batch(self):
        u = self.score.row_for(self.keep(), 5, 'ספר', 'shut', [], '')
        self.assertEqual(self.extract.group_units([u], {}), {'chanuka': [u]})

    def test_row_makes_an_item(self):
        u = self.score.row_for(self.keep(counts={'chanuka': 1}), 5, 'ספר', 'shut', [], '')
        item = self.extract.item_for(u, [(3, 'שורה')], None, lambda s: s, lambda s: s,
                                     lambda raw, head, n: ' '.join(raw)[:n], {})
        self.assertEqual((item['toc'], item['counts'], item['hint']), (11, {'chanuka': 1},
                                                                     {'g': [], 'p': []}))

    def test_extract_refuses_to_wipe_a_finished_run(self):
        import tempfile
        root = tempfile.mkdtemp()
        ind, outd = os.path.join(root, 'in7'), os.path.join(root, 'out7')
        os.makedirs(ind)
        os.makedirs(outd)
        open(os.path.join(ind, 'old.jsonl'), 'w').close()
        open(os.path.join(outd, 'old.json'), 'w').close()
        args = ({}, 25, [], {}, {}, lambda u: u, ind)
        with self.assertRaises(SystemExit):
            self.extract.write_batches(*args)
        self.assertTrue(os.path.exists(os.path.join(ind, 'old.jsonl')))
        self.extract.write_batches(*args, overwrite=True)               # במפורש — מותר
        self.assertFalse(os.path.exists(os.path.join(ind, 'old.jsonl')))
        os.remove(os.path.join(outd, 'old.json'))
        self.assertEqual(self.extract.out_dir_of(ind), outd)

    def test_handled_bands_are_skipped(self):
        import json
        import tempfile
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
            json.dump({'units': [{'toc': 1, 'band': 'llm'}, {'toc': 2, 'band': 'out:passing'},
                                 {'toc': 3, 'band': 'llm:capped'}]}, f)
        try:
            self.assertEqual(self.score.skip_set({'9': {}}, f.name), {1, 3, 9})
        finally:
            os.remove(f.name)


if __name__ == '__main__':
    unittest.main()
