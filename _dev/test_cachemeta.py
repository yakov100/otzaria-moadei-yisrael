# -*- coding: utf-8 -*-
"""בדיקות למטא של פסקים ישנים (classify/cache-meta.py) ולארכיון המטא שבין הסבבים.

המקרה שהוליד את הבדיקות (12.11.2026, גרסה 0.17.4): קובץ מועמדי ה-recall נבנה מחדש,
יחידות עם פסק חיובי מסבבים קודמים נשארו בלי ספר ושורה, והבנייה דילגה עליהן — 277
מקורות חופשיים נשרו מהקטלוג בלי שאף בדיקה התריעה.

הרצה: python -m unittest _dev/test_cachemeta.py
"""

import importlib.util
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    'cachemeta', os.path.join(HERE, 'classify', 'cache-meta.py'))
cm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cm)


def unit(toc, index=10, head='סימן א', band='recall', **extra):
    u = {'toc': toc, 'book': 7, 'title': 'ספר', 'index': index, 'head': head, 'chars': 100,
         'counts': {}, 'band': band, 'layer': 'drush', 'cat': '', 'path': [], 'level': 2}
    u.update(extra)
    return u


class MergeMeta(unittest.TestCase):
    def test_unit_that_left_the_candidate_file_gets_meta_from_archive(self):
        # סבב קודם: היחידה הייתה מועמדת recall עם פסק חיובי.
        _, archive, _, _, _ = cm.merge_meta({1}, [unit(1, index=42)], [], {})
        # הסבב הזה: היא אינה באף קובץ מועמדים ואינה בסריקה.
        units, archive, n_scan, n_arch, missing = cm.merge_meta({1}, [], [], archive)
        self.assertEqual([(u['toc'], u['index']) for u in units], [(1, 42)])
        self.assertEqual((n_scan, n_arch, missing), (0, 1, 0))

    def test_current_candidate_is_not_duplicated(self):
        units, _, _, _, _ = cm.merge_meta({1}, [unit(1)], [unit(1, band='cache')], {1: unit(1)})
        self.assertEqual(units, [])

    def test_negative_verdict_never_enters(self):
        # בארכיון יש מטא, אבל הפסק של היום אינו חיובי.
        units, _, _, _, missing = cm.merge_meta(set(), [], [], {1: unit(1)})
        self.assertEqual(units, [])
        self.assertEqual(missing, 0)

    def test_scan_wins_over_archive(self):
        units, archive, n_scan, n_arch, _ = cm.merge_meta(
            {1}, [], [unit(1, index=99, band='cache')], {1: unit(1, index=42)})
        self.assertEqual(units[0]['index'], 99)
        self.assertEqual((n_scan, n_arch), (1, 0))
        self.assertEqual(archive[1]['index'], 99)

    def test_candidate_meta_refreshes_the_archive(self):
        _, archive, _, _, _ = cm.merge_meta({1}, [unit(1, index=50)], [], {1: unit(1, index=42)})
        self.assertEqual(archive[1]['index'], 50)

    def test_verdict_that_turned_negative_and_back_keeps_its_meta(self):
        _, archive, _, _, _ = cm.merge_meta({1}, [unit(1, index=42)], [], {})
        _, archive, _, _, _ = cm.merge_meta(set(), [], [], archive)       # נהפך לשלילי
        units, _, _, n_arch, _ = cm.merge_meta({1}, [], [], archive)      # חזר להיות חיובי
        self.assertEqual((units[0]['index'], n_arch), (42, 1))

    def test_positive_without_any_meta_is_counted_missing(self):
        units, _, _, _, missing = cm.merge_meta({1, 2}, [], [], {1: unit(1)})
        self.assertEqual([u['toc'] for u in units], [1])
        self.assertEqual(missing, 1)

    def test_archive_keeps_only_the_fields_the_build_needs(self):
        _, archive, _, _, _ = cm.merge_meta({1}, [unit(1, score=0.7, prof={'x': 1})], [], {})
        self.assertEqual(set(archive[1]), set(cm.KEEP))


class PositiveTocs(unittest.TestCase):
    def test_out_of_scope_kinds_are_not_positive(self):
        cache = {'1': {'m': 'pesach', 'k': 'drush'}, '2': {'m': None, 'k': 'drush'},
                 '3': {'m': 'pesach', 'k': cm.common.KINDS[3]}}
        self.assertEqual(cm.positive_tocs(cache), {1})


if __name__ == '__main__':
    unittest.main()
