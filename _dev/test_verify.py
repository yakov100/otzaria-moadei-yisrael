# -*- coding: utf-8 -*-
"""בדיקות לשלב אימות מקורות הגרף (_dev/verify)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'verify'))
import vcommon as vc  # noqa: E402
import merge as vm  # noqa: E402

MOED_OF = {'sg-gdula': 'sheelat-geshamim', 'sg-zman': 'sheelat-geshamim', 'suk-yeshiva': 'sukkot'}


def passage(topic='sg-gdula', **kw):
    p = {'topic': topic, 'book': 'חגיגה', 'head': 'דף טו:', 'bookId': 114, 'index': 449,
         'lines': 5, 'score': 1.89, 'via': 'bridge', 'kind': 'makor', 'origin': 'graph'}
    p.update(kw)
    return p


class Key(unittest.TestCase):
    def test_key_ignores_line_numbers_and_nikud(self):
        # עדכון ספרייה מחליף מזהי toc ומזיז שורות; המפתח נשען על ספר, עניין, כותרת ופתיחה.
        a = vc.key('חגיגה', 'sg-gdula', 'דף טו:', 'וְרַבִּי מֵאִיר הֵיכִי גְּמַר תּוֹרָה')
        b = vc.key('חגיגה ', 'sg-gdula', 'דף  טו:', '<b>ורבי</b> מאיר היכי גמר תורה')
        self.assertEqual(a, b)
        self.assertNotEqual(a, vc.key('חגיגה', 'sg-zman', 'דף טו:', 'ורבי מאיר היכי גמר תורה'))

    def test_wanted_is_bridge_or_commentary_from_graph(self):
        self.assertTrue(vc.wanted(passage()))
        self.assertTrue(vc.wanted(passage(via='COMMENTARY', kind='mefarshim')))
        self.assertFalse(vc.wanted(passage(via='anchor')))
        self.assertFalse(vc.wanted(passage(origin='llm', kind='free', via='llm')))


class Apply(unittest.TestCase):
    def run_apply(self, verdict, p=None):
        p = p or passage()
        k = 'k1'
        found, stats = vc.apply([p, passage(via='anchor', book='תענית')], {k: verdict}, MOED_OF,
                                keys={id(p): k})
        return found, stats

    def test_no_with_confidence_drops(self):
        found, stats = self.run_apply({'r': 'no', 'conf': 3, 't': None})
        self.assertEqual([p['book'] for p in found], ['תענית'])
        self.assertEqual(stats['dropped'], 1)

    def test_no_as_a_guess_only_caps(self):
        found, stats = self.run_apply({'r': 'no', 'conf': 1, 't': None})
        self.assertEqual(len(found), 2)
        self.assertLessEqual(found[0]['score'], 0.44)
        self.assertEqual(stats['partial'], 1)

    def test_partial_caps_below_display(self):
        found, _ = self.run_apply({'r': 'partial', 'conf': 3, 't': None})
        self.assertLessEqual(found[0]['score'], 0.44)
        self.assertEqual(found[0]['ambiguous'], 'verify')

    def test_sibling_topic_moves_the_passage(self):
        found, stats = self.run_apply({'r': 'yes', 'conf': 3, 't': 'sg-zman'})
        self.assertEqual(found[0]['topic'], 'sg-zman')
        self.assertEqual(stats['moved'], 1)

    def test_no_with_sibling_topic_is_a_move_not_a_drop(self):
        # "לא כאן, אלא שם": הקטע עובר לעניין האח ונשאר מוצג.
        found, stats = self.run_apply({'r': 'no', 'conf': 3, 't': 'sg-zman'})
        self.assertEqual(found[0]['topic'], 'sg-zman')
        self.assertEqual((stats['moved'], stats['dropped'], stats['kept']), (1, 0, 1))

    def test_other_festival_topic_does_not_move(self):
        found, stats = self.run_apply({'r': 'yes', 'conf': 3, 't': 'suk-yeshiva'})
        self.assertEqual(found[0]['topic'], 'sg-gdula')
        self.assertEqual(stats['moved'], 0)

    def test_unread_passes_through(self):
        p = passage()
        found, stats = vc.apply([p], {}, MOED_OF, keys={id(p): 'none'})
        self.assertEqual(len(found), 1)
        self.assertEqual(stats['unread'], 1)


class Choose(unittest.TestCase):
    def topics(self, n):
        # n מפרשים בציון יורד; האחרון הוא זה שהתצוגה בוחרת אחרי שדילגה על ספרים מלאים.
        src = [passage(topic='nis-bedika-zman', via='COMMENTARY', kind='mefarshim',
                       bookId=1000 + i, index=i, score=1.0 - i * 0.01) for i in range(n)]
        return {'topics': [{'id': 'nis-bedika-zman', 'moed': 'chodesh-nisan', 'sources': src}]}

    def test_top_per_topic_by_score(self):
        got = vc.choose(self.topics(30))['nis-bedika-zman']
        self.assertEqual([p['index'] for p in got], list(range(vc.PER_TOPIC['mefarshim'])))

    def test_displayed_passage_below_the_top_is_read_too(self):
        # 12.11.2026: מפרש בציון נמוך הוצג בלי שנקרא, כי לא היה בין המובילים.
        got = vc.choose(self.topics(30), shown=lambda t: {(1029, 29)})['nis-bedika-zman']
        self.assertEqual([p['index'] for p in got], list(range(vc.PER_TOPIC['mefarshim'])) + [29])

    def test_shown_only_sends_just_what_is_displayed(self):
        got = vc.choose(self.topics(30), shown=lambda t: {(1003, 3), (1029, 29)}, shown_only=True)
        self.assertEqual([p['index'] for p in got['nis-bedika-zman']], [3, 29])

    def test_anchor_and_free_are_never_sent(self):
        data = {'topics': [{'id': 'a', 'moed': 'm', 'sources': [
            passage(via='anchor'), passage(origin='llm', kind='free', via='llm', index=7)]}]}
        self.assertEqual(vc.choose(data, shown=lambda t: {(114, 449), (114, 7)}), {})


class Merge(unittest.TestCase):
    def test_opus_beats_sonnet_and_unknown_ids_drop(self):
        hdr = {'moed': 'sheelat-geshamim', 'topics': [{'id': 'sg-gdula'}, {'id': 'sg-zman'}]}
        items = [{'id': 'a', 'topic': 'sg-gdula'}, {'id': 'b', 'topic': 'sg-gdula'}]
        cache = {}
        vm.merge(cache, [('x', hdr, items, {'a': {'r': 'yes', 'conf': 2}, 'zzz': {'r': 'no', 'conf': 3},
                                              'b': {'r': 'no', 'conf': 3, 't': 'suk-yeshiva'}}, 'sonnet')])
        self.assertEqual(set(cache), {'a'})          # zzz לא נשלח; b עם עניין זר
        vm.merge(cache, [('x', hdr, items, {'a': {'r': 'no', 'conf': 3}}, 'opus')])
        self.assertEqual(cache['a']['by'], 'opus')
        vm.merge(cache, [('x', hdr, items, {'a': {'r': 'yes', 'conf': 3}}, 'sonnet')])
        self.assertEqual(cache['a']['r'], 'no')      # sonnet לא דורס opus

    def test_report_verdict_is_never_overwritten(self):
        # פסק מדיווח משתמש (15.11.2026, תפארת שלמה בחנוכה) נבדק ביד; סבב אימות לא דורס אותו.
        hdr = {'moed': 'chanuka', 'topics': [{'id': 'chanuka-mahut'}, {'id': 'ch-nes'}]}
        items = [{'id': 'a', 'topic': 'chanuka-mahut'}]
        cache = {'a': {'r': 'no', 'conf': 3, 't': 'ch-nes', 'by': 'report', 'v': 1, 'topic': 'chanuka-mahut'}}
        vm.merge(cache, [('x', hdr, items, {'a': {'r': 'yes', 'conf': 3}}, 'opus')])
        self.assertEqual((cache['a']['r'], cache['a']['by']), ('no', 'report'))


if __name__ == '__main__':
    unittest.main()
