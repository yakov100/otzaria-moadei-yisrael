# -*- coding: utf-8 -*-
"""בדיקות לשכבת הפסקים (topicgraph/overlay.py): פסק של הסיווג גובר על הגרף.

הרצה: python -m unittest _dev/test_overlay.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from topicgraph import overlay  # noqa: E402

TOPICS = [{'id': 'suk-gova', 'moed': 'sukkot'}, {'id': 'suk-schach', 'moed': 'sukkot'},
          {'id': 'pes-chametz', 'moed': 'pesach'},
          {'id': 'sukkot-misc', 'moed': 'sukkot', 'content_only': True}]


def psg(topic, toc, book=100, score=0.6, kind='free'):
    return {'topic': topic, 'bookId': book, 'toc': toc, 'index': toc * 10, 'score': score,
            'kind': kind, 'via': 'LINKER', 'refs': 1, 'head': 'סימן', 'marks': {}}


def v(m='sukkot', t='suk-gova', s=None, main=1, conf=3, k='din'):
    return {'m': m, 't': t, 's': s, 'main': main, 'conf': conf, 'k': k, 'new': ''}


class Reject(unittest.TestCase):
    def test_null_or_mention_removes_the_unit_everywhere(self):
        found = [psg('suk-gova', 1), psg('pes-chametz', 1), psg('suk-gova', 2),
                 psg('suk-gova', 1, kind='makor')]
        out, st = overlay.apply(found, {'1': v(m=None, t=None, k='mention')}, TOPICS)
        self.assertEqual([(p['topic'], p['toc'], p['kind']) for p in out],
                         [(('suk-gova'), 2, 'free'), ('suk-gova', 1, 'makor')])
        self.assertEqual((st['removed'], st['units']), (2, 1))

    def test_seder_kind_is_rejected_even_with_a_topic(self):
        out, st = overlay.apply([psg('suk-gova', 1, score=0.9)], {'1': v(k='seder')}, TOPICS)
        self.assertEqual(out, [])
        self.assertEqual(st['conflicts'], 1)


class Retarget(unittest.TestCase):
    def test_same_unit_collapses_to_the_verdict_topic(self):
        found = [psg('suk-gova', 1, score=0.8), psg('suk-schach', 1, score=0.5)]
        out, st = overlay.apply(found, {'1': v(t='suk-schach', conf=2)}, TOPICS)
        self.assertEqual([p['topic'] for p in out], ['suk-schach'])
        p = out[0]
        self.assertEqual((p['score'], p['origin'], p['llm']), (0.8, 'llm', 'confirm'))
        self.assertEqual((st['removed'], st['confirmed'], st['conflicts']), (1, 1, 1))

    def test_confirmed_low_passage_rises_to_the_verdict_score(self):
        out, _ = overlay.apply([psg('suk-gova', 1, score=0.3)], {'1': v(conf=3, main=1)}, TOPICS)
        self.assertEqual(out[0]['score'], 0.95)


class Add(unittest.TestCase):
    def test_new_passage_from_unit_meta(self):
        meta = {5: {'book': 200, 'index': 42, 'head': 'סימן ה'}}
        out, st = overlay.apply([], {'5': v(conf=2, main=1)}, TOPICS, meta)
        self.assertEqual(len(out), 1)
        p = out[0]
        self.assertEqual((p['topic'], p['bookId'], p['toc'], p['index'], p['head']),
                         ('suk-gova', 200, 5, 42, 'סימן ה'))
        self.assertEqual((p['score'], p['origin'], p['llm'], p['kind'], p['refs']),
                         (0.8, 'llm', 'add', 'free', 4))
        self.assertEqual(st['added'], 1)

    def test_pure_addition_needs_main_topic(self):
        meta = {5: {'book': 200, 'index': 42, 'head': 'סימן ה', 'hits': 4}}
        out, st = overlay.apply([], {'5': v(conf=2, main=0)}, TOPICS, meta)   # אגבי ביחידה דלה
        self.assertEqual((len(out), st['weak'], st['added']), (0, 1, 0))
        out, st = overlay.apply([], {'5': v(conf=2, main=1)}, TOPICS, meta)   # ראשי → נכנס
        self.assertEqual((len(out), st['weak']), (1, 0))
        meta[5]['hits'] = 9
        out, st = overlay.apply([], {'5': v(conf=2, main=0)}, TOPICS, meta)   # גם ביחידה עשירה (4.10.2026)
        self.assertEqual((len(out), st['weak']), (0, 1))
        meta[5]['hits'] = 0                                                   # הגרף הביא → לא הוספה טהורה
        out, st = overlay.apply([psg('suk-schach', 5, book=200)], {'5': v(conf=2, main=0)}, TOPICS, meta)
        self.assertEqual(([p['topic'] for p in out], st['weak']), (['suk-gova'], 0))

    def test_secondary_topic_scores_lower(self):
        meta = {5: {'book': 200, 'index': 42, 'head': ''}}
        out, st = overlay.apply([], {'5': v(s='suk-schach')}, TOPICS, meta)
        scores = {p['topic']: p['score'] for p in out}
        self.assertEqual(scores, {'suk-gova': 0.95, 'suk-schach': 0.85})
        self.assertEqual((st['added'], st['secondary']), (1, 1))

    def test_meta_from_an_existing_passage_of_the_unit(self):
        out, _ = overlay.apply([psg('suk-schach', 1, book=7)], {'1': v(t='suk-gova')}, TOPICS)
        self.assertEqual([(p['topic'], p['bookId'], p['index']) for p in out], [('suk-gova', 7, 10)])

    def test_line_pin_moves_only_its_topic(self):
        # סעיף בשני עניינים: בעניין שנעוץ לשורה הוא נפתח בה, בשני — בראש הסעיף
        meta = {5: {'book': 200, 'index': 42, 'head': ''}}
        verdict = dict(v(s='suk-schach'), ln={'suk-schach': 47})
        out, _ = overlay.apply([], {'5': verdict}, TOPICS, meta)
        got = {p['topic']: (p['index'], p.get('pin')) for p in out}
        self.assertEqual(got, {'suk-gova': (42, None), 'suk-schach': (47, 1)})

    def test_line_pin_on_a_confirmed_passage(self):
        out, _ = overlay.apply([psg('suk-gova', 1)], {'1': dict(v(), ln={'suk-gova': 13})}, TOPICS)
        self.assertEqual([(p['index'], p['pin']) for p in out], [(13, 1)])

    def test_without_meta_nothing_is_added(self):
        out, st = overlay.apply([], {'9': v()}, TOPICS)
        self.assertEqual((out, st['no_meta'], st['units']), ([], 1, 0))


class Misc(unittest.TestCase):
    def test_moed_without_topic_goes_to_misc(self):
        meta = {5: {'book': 200, 'index': 42, 'head': ''}}
        out, st = overlay.apply([], {'5': v(t=None)}, TOPICS, meta)
        self.assertEqual([p['topic'] for p in out], ['sukkot-misc'])
        self.assertEqual(st['misc'], 1)

    def test_moed_without_misc_topic_removes_only(self):
        out, st = overlay.apply([psg('pes-chametz', 5)], {'5': v(m='pesach', t=None)}, TOPICS)
        self.assertEqual((out, st['removed']), ([], 1))


class Score(unittest.TestCase):
    def test_formula(self):
        self.assertEqual(overlay.verdict_score({'conf': 1, 'main': 0}), 0.55)
        self.assertEqual(overlay.verdict_score({'conf': 2, 'main': 1}), 0.8)
        self.assertEqual(overlay.verdict_score({'conf': 3, 'main': 1}), 0.95)


class Bounced(unittest.TestCase):
    KIN = {'sukkot': ('shemini-atzeret',)}

    def test_verdict_outside_the_header_family_waits(self):
        meta = {5: {'book': 200, 'index': 42, 'head': 'סימן ה', 'hits': 9}}
        bounced = dict(v(m='pesach', t=None, main=1), hm='sukkot')
        out, st = overlay.apply([psg('suk-gova', 5, book=200)], {'5': bounced}, TOPICS, meta, self.KIN)
        self.assertEqual((out, st['bounced'], st['removed']), ([], 1, 1))   # קטע הגרף הוסר, כלום לא נוסף

    def test_family_moed_is_not_bounced(self):
        meta = {5: {'book': 200, 'index': 42, 'head': 'סימן ה', 'hits': 9}}
        kin = dict(self.KIN, pesach=('sukkot',))
        out, st = overlay.apply([], {'5': dict(v(m='pesach', t='pes-chametz'), hm='sukkot')}, TOPICS, meta, kin)
        self.assertEqual(([p['topic'] for p in out], st['bounced']), (['pes-chametz'], 0))

    def test_without_header_moed_nothing_is_bounced(self):
        self.assertFalse(overlay.bounced(v(m='pesach'), self.KIN))

if __name__ == '__main__':
    unittest.main()
