# -*- coding: utf-8 -*-
"""בדיקות למדידה מול סט הזהב (eval-topics.py): חשבון המדדים, וספי האיכות כשיש נתונים.

הרצה: python -m unittest _dev/test_eval.py
"""

import importlib.util
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('ev', os.path.join(HERE, 'eval-topics.py'))
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)

KIN = {'yom-tov': ('pesach', 'sukkot'), 'erev-pesach': ('pesach',)}
MOED_OF = {'suk-a': 'sukkot', 'suk-b': 'sukkot', 'pes-a': 'pesach', 'yt-a': 'yom-tov',
           'sukkot-misc': 'sukkot'}
MISC = {'sukkot': 'sukkot-misc'}


def gold(toc, moed, topic=None, band='llm', kind='din', secondary=None):
    return {'toc': toc, 'moed': moed, 'topic': topic, 'secondary': secondary, 'band': band, 'kind': kind}


class Measure(unittest.TestCase):
    def test_arithmetic(self):
        items = [gold(1, 'sukkot', 'suk-a'),                 # נמצא, עניין נכון
                 gold(2, 'sukkot', 'suk-a'),                 # נמצא במועד, עניין שגוי
                 gold(3, 'pesach', 'pes-a', band='none'),     # לא נמצא
                 gold(4, None, None, kind='mention'),         # לא על מועד, המנוע שם אותו → FP
                 gold(5, 'pesach', 'pes-a'),                  # נמצא דרך עניין של יום טוב (משפחה)
                 gold(6, 'sukkot', None),                     # בלי עניין בזהב: "שונות" נכון
                 gold(7, 'sukkot', None, kind='seder'),       # סיכום הלכות טהור ומוצג → זליגה
                 gold(8, 'sukkot', 'suk-b', kind='seder'),    # "על הסדר" עם עניין — לא זליגה
                 gold(9, 'sukkot', None),                     # הזהב: אין עניין; המנוע: עניין קיים → הצבה
                 gold(10, 'sukkot', 'suk-a')]                 # הזהב: עניין; המנוע: "שונות" → הצבה
        pred = {1: {'suk-a'}, 2: {'suk-b'}, 4: {'pes-a'}, 5: {'yt-a'}, 6: {'sukkot-misc'},
                7: {'sukkot-misc'}, 8: {'suk-b'}, 9: {'suk-b'}, 10: {'sukkot-misc'}}
        m = ev.measure(items, pred, MOED_OF, KIN, MISC)
        self.assertEqual((m['positives'], m['correct_moed']), (9, 8))
        self.assertEqual((m['gold_moed'], m['found']), (9, 8))
        # 5 נמצא במועד דרך משפחה (יום טוב) אבל לא בעניין של הזהב — נכון במועד, שגוי בעניין.
        # 2 ו-5 טעויות בין עניינים; 9 ו-10 הצבות (ויכוח על עץ העניינים).
        self.assertEqual((m['topic_cases'], m['topic_correct'], m['placed']), (8, 4, 2))
        self.assertEqual(m['precision'], round(8 / 9, 3))
        self.assertEqual(m['recall'], round(8 / 9, 3))
        self.assertEqual(m['topic_accuracy'], round(4 / 8, 3))
        self.assertEqual(m['topic_strict'], round(4 / 6, 3))
        self.assertEqual(m['leak'], 1)
        self.assertEqual(m['by_band']['none'], {'gold': 1, 'found': 0})
        self.assertEqual(m['by_band']['llm'], {'gold': 8, 'found': 8})

    def test_out_of_scope_kinds_are_neutral(self):
        """תפילה/פיוט (other) וסיכום על הסדר (seder): לא מוסיפים, ולא נספרים (4.10.2026)."""
        items = [gold(1, 'sukkot', 'suk-a', kind='other'),    # חסר → לא פספוס
                 gold(2, 'sukkot', 'suk-a', kind='seder'),    # מוצג בעניין → לא טעות
                 gold(4, 'sukkot', None, kind='seder'),       # סיכום טהור ומוצג → זליגה
                 gold(3, 'sukkot', 'suk-a')]                  # רגיל, נמצא
        pred = {2: {'suk-a'}, 3: {'suk-a'}, 4: {'sukkot-misc'}}
        m = ev.measure(items, pred, MOED_OF, KIN, MISC, ev.OUT_OF_SCOPE)
        self.assertEqual((m['gold_moed'], m['found'], m['positives']), (1, 1, 1))
        self.assertEqual((m['recall'], m['precision']), (1.0, 1.0))
        self.assertEqual((m['neutral'], m['leak']), (3, 1))

    def test_secondary_topic_counts(self):
        m = ev.measure([gold(1, 'sukkot', 'suk-a', secondary='suk-b')], {1: {'suk-b'}}, MOED_OF, KIN, MISC)
        self.assertEqual(m['topic_accuracy'], 1.0)

    def test_predictions_only_free_sources(self):
        data = {'topics': [{'id': 'suk-a', 'moed': 'sukkot', 'sources': [
            {'kind': 'free', 'toc': 1}, {'kind': 'makor', 'toc': 2}, {'kind': 'free', 'toc': None}]}]}
        self.assertEqual(ev.predictions(data, KIN), {1: {'suk-a'}})


class Thresholds(unittest.TestCase):
    """רץ רק כשיש זהב ופלט מנוע (topics-out.json אינו בגיט)."""

    GOLD = os.path.join(HERE, 'gold', 'moadim-gold.json')
    OUT = os.path.join(HERE, 'topics-out.json')
    MIN_PRECISION, MIN_RECALL, MIN_TOPIC = 0.90, 0.80, 0.80
    MAX_LEAK = 2          # סיכומי הלכות טהורים שמוצגים; השיפוט "על הסדר" סובייקטיבי

    def test_engine_meets_the_gold_thresholds(self):
        if not (os.path.exists(self.GOLD) and os.path.exists(self.OUT)):
            self.skipTest('אין סט זהב או פלט מנוע')
        gold_data = json.load(open(self.GOLD, encoding='utf-8'))
        if len(gold_data.get('items', [])) < 50:
            self.skipTest('סט הזהב קטן מדי למדידה')
        build = ev.load('build', 'build-topics.py')
        emit = ev.load('emit', 'emit-topics-js.py')
        data = json.load(open(self.OUT, encoding='utf-8'))
        moed_of = {t['id']: t['moed'] for t in data['topics']}
        misc_of = {t['moed']: t['id'] for t in data['topics'] if t.get('content_only')}
        items = gold_data['items']
        candidates = [it for it in items if it.get('band') in ('llm', 'in:graph', 'in:profile')]
        m = ev.measure(items, ev.predictions(data, build.KIN, emit.pick), moed_of, build.KIN, misc_of, ev.OUT_OF_SCOPE)
        c = ev.measure(candidates, ev.predictions(data, build.KIN), moed_of, build.KIN, misc_of, ev.OUT_OF_SCOPE)
        self.assertGreaterEqual(m['precision'], self.MIN_PRECISION)
        self.assertGreaterEqual(c['recall'], self.MIN_RECALL)
        self.assertGreaterEqual(m['topic_strict'], self.MIN_TOPIC)      # בלי ויכוחי "שונות"
        self.assertLessEqual(m['leak'], self.MAX_LEAK)


if __name__ == '__main__':
    unittest.main()
