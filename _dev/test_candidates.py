# -*- coding: utf-8 -*-
"""בדיקות לפסי ההחלטה של המועמדים (topicgraph/candidates.py), על יחידות מלאכותיות.

הרצה: python -m unittest _dev/test_candidates.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from topicgraph import candidates as cd  # noqa: E402

KIN = {'chol-hamoed': ('sukkot', 'pesach'), 'erev-pesach': ('pesach',), 'pesach': ('erev-pesach',)}
MOED_OF = {'suk-gova': 'sukkot', 'suk-schach': 'sukkot', 'pes-chametz': 'pesach',
           'chm-melacha': 'chol-hamoed'}


def unit(**kw):
    u = {'toc': 1, 'book': 100, 'chars': 4000, 'free': True, 'seder': False, 'counts': {},
         'head_counts': {}, 'path_counts': {}, 'title_moed': None, 'graph': [], 'prof': [],
         'dens': 0.0, 'dominant': None, 'share': 0.0, 'moeds': []}
    u.update(kw)
    if 'counts' in kw and 'dominant' not in kw:
        u['dominant'], u['share'] = cd.dominant(u['counts'], KIN)
        u['dens'] = sum(u['counts'].values()) * 1000.0 / u['chars']
    return u


def g(topic, score=0.8, refs=3, sim=0.2, rival_same=0.0, ambiguous=False):
    return {'topic': topic, 'score': score, 'refs': refs, 'sim': sim, 'rival': 0.0,
            'rival_same': rival_same, 'ambiguous': ambiguous}


def band(**kw):
    return cd.band_of(unit(**kw), KIN, MOED_OF)


class Dominant(unittest.TestCase):
    def test_family_counts_together(self):
        # פסח 5 + ערב פסח 4 = משפחה של 9 מול סוכות 6.
        self.assertEqual(cd.dominant({'pesach': 5, 'erev-pesach': 4, 'sukkot': 6}, KIN),
                         ('pesach', 0.6))

    def test_empty(self):
        self.assertEqual(cd.dominant({}, KIN), (None, 0.0))


class Bands(unittest.TestCase):
    def test_attached_or_on_the_seder_is_out(self):
        self.assertEqual(band(free=False, counts={'sukkot': 30})[0], 'out:attached')
        self.assertEqual(band(seder=True, counts={'sukkot': 30})[0], 'out:attached')

    def test_size_limits(self):
        self.assertEqual(band(chars=90000, counts={'sukkot': 30})[0], 'out:huge')
        self.assertEqual(band(chars=300, counts={'sukkot': 3})[0], 'out:tiny')

    def test_passing_mention(self):
        # 3 אזכורים מעורבים ב-8,000 תווים, בלי כותרת ובלי גרף.
        self.assertEqual(band(chars=8000, counts={'sukkot': 1, 'pesach': 1, 'purim': 1})[0],
                         'out:passing')
        # אותם 3 אזכורים, כולם של מועד אחד: לא "מעורב", ולכן עדיין בספק.
        self.assertEqual(band(chars=8000, counts={'sukkot': 3})[0], 'llm')

    def test_heading_saves_a_sparse_unit(self):
        self.assertEqual(band(chars=8000, counts={'sukkot': 2, 'pesach': 1},
                              path_counts={'sukkot': 1})[0], 'llm')

    def test_graph_certain(self):
        self.assertEqual(band(counts={'sukkot': 12}, graph=[g('suk-gova')]), ('in:graph', 'suk-gova'))

    def test_graph_below_shelf_is_still_a_candidate(self):
        self.assertEqual(band(counts={'sukkot': 12}, graph=[g('suk-gova', score=0.4)])[0], 'llm')

    def test_graph_with_same_moed_twin_is_uncertain(self):
        self.assertEqual(band(counts={'sukkot': 12},
                              graph=[g('suk-gova'), g('suk-schach', score=0.7)])[0], 'llm')
        self.assertEqual(band(counts={'sukkot': 12}, graph=[g('suk-gova', rival_same=0.3)])[0], 'llm')
        self.assertEqual(band(counts={'sukkot': 12}, graph=[g('suk-gova', ambiguous='lead')])[0], 'llm')

    def test_graph_against_the_dominant_moed_is_uncertain(self):
        # הגרף אומר סוכה, הטקסט מלא פסח.
        self.assertEqual(band(counts={'pesach': 20, 'sukkot': 1}, graph=[g('suk-gova')])[0], 'llm')
        # חול המועד הוא משפחה של סוכות: מסתדר.
        self.assertEqual(band(counts={'sukkot': 20}, graph=[g('chm-melacha')])[0], 'in:graph')

    def test_profile_certain_needs_a_lead(self):
        self.assertEqual(band(counts={'sukkot': 12}, prof=[('suk-gova', 0.3), ('suk-schach', 0.1)]),
                         ('in:profile', 'suk-gova'))
        self.assertEqual(band(counts={'sukkot': 12}, prof=[('suk-gova', 0.3), ('suk-schach', 0.25)])[0],
                         'llm')
        self.assertEqual(band(counts={'sukkot': 12}, prof=[('suk-gova', 0.2), ('suk-schach', 0.05)])[0],
                         'llm')


class Moeds(unittest.TestCase):
    def test_share_then_headings_then_graph_then_title(self):
        u = unit(counts={'sukkot': 8, 'pesach': 1, 'chanuka': 3}, head_counts={'purim': 1},
                 graph=[g('pes-chametz')], title_moed='rosh-hashana')
        self.assertEqual(cd.moeds_for(u, MOED_OF), ['sukkot', 'chanuka', 'purim', 'pesach', 'rosh-hashana'])


class Cap(unittest.TestCase):
    def test_excess_per_book_and_moed_is_capped_by_density(self):
        topics_per_moed = {'sukkot': 2, 'chol-hamoed': 1}
        us = [unit(toc=i, counts={'sukkot': 10 + i}, band='llm', moeds=['sukkot']) for i in range(10)]
        # 2 × (2 + 0) = 4 ליחידות סוכות; משפחת סוכות אינה כוללת חול המועד (KIN חד-כיווני)
        capped = cd.cap(us, KIN, topics_per_moed)
        self.assertEqual(capped, 6)
        kept = sorted(u['toc'] for u in us if u['band'] == 'llm')
        self.assertEqual(kept, [6, 7, 8, 9])          # הצפופים ביותר נשארים


class GraphSources(unittest.TestCase):
    def test_verdict_born_sources_are_not_graph_evidence(self):
        out = {'topics': [{'id': 'pes-a', 'sources': [
            {'kind': 'makor', 'head': 'h', 'bookId': 1, 'toc': 1, 'index': 0, 'score': 1, 'via': 'anchor'},
            {'kind': 'free', 'bookId': 2, 'toc': 20, 'index': 5, 'score': 0.8, 'via': 'LINKER'},
            {'kind': 'free', 'bookId': 2, 'toc': 21, 'index': 9, 'score': 0.9, 'via': 'llm',
             'origin': 'llm'},
            {'kind': 'free', 'bookId': 2, 'toc': 22, 'index': 12, 'score': 0.7, 'via': 'LINKER',
             'origin': 'llm'}]}]}                                # אושר בפסק — עדיין לא ראיה
        graph_of, seder_heads = cd.graph_sources(out)
        self.assertEqual(sorted(graph_of), [(2, 20)])
        self.assertEqual(graph_of[(2, 20)][0]['origin'], 'graph')
        self.assertEqual(seder_heads, {'pes-a': {'h'}})

if __name__ == '__main__':
    unittest.main()
