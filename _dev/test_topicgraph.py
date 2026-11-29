# -*- coding: utf-8 -*-
"""בדיקות למנוע העניינים על ספרייה מלאכותית קטנה בזיכרון.

הרצה: python -m unittest _dev/test_topicgraph.py
"""

import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from topicgraph import graph, layers, ontology, profiles, selection  # noqa: E402

SCHEMA = '''
CREATE TABLE book (id INTEGER PRIMARY KEY, title TEXT, totalLines INTEGER);
CREATE TABLE line (id INTEGER PRIMARY KEY, bookId INTEGER, lineIndex INTEGER);
CREATE TABLE tocText (id INTEGER PRIMARY KEY, text TEXT);
CREATE TABLE tocEntry (id INTEGER PRIMARY KEY, bookId INTEGER, textId INTEGER,
                       level INTEGER, lineId INTEGER);
CREATE TABLE connection_type (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE link (id INTEGER PRIMARY KEY, sourceLineId INTEGER, targetLineId INTEGER,
                   connectionTypeId INTEGER);
'''
TYPES = {1: 'COMMENTARY', 9: 'EIN_MISHPAT', 14: 'OTHER'}


def library():
    """שו"ע (ספר 1) עם שני סימנים, גמרא (2), מפרש (3), מפרש-על-מפרש (4), סמ"ג (5).

    מזהה שורה = ספר*100 + מספר שורה.
    """
    con = sqlite3.connect(':memory:')
    con.executescript(SCHEMA)
    con.executemany('INSERT INTO connection_type VALUES (?,?)', TYPES.items())
    for bid, title, n in [(1, 'שולחן ערוך', 6), (2, 'גמרא', 40), (3, 'מפרש', 40),
                          (4, 'מפרש שני', 40), (5, 'סמג', 3)]:
        con.execute('INSERT INTO book VALUES (?,?,?)', (bid, title, n))
        con.executemany('INSERT INTO line VALUES (?,?,?)',
                        [(bid * 100 + i, bid, i) for i in range(n)])
    # שו"ע: סימן א = שורות 1–2, סימן ב = שורות 3–5.
    for tid, (text, level, line) in enumerate(
            [('שולחן ערוך', 0, 100), ('סימן א', 1, 101), ('סימן ב', 1, 103)], 1):
        con.execute('INSERT INTO tocText VALUES (?,?)', (tid, text))
        con.execute('INSERT INTO tocEntry VALUES (?,?,?,?,?)', (tid, 1, tid, level, line))
    return con


def link(con, a, b, t):
    con.execute('INSERT INTO link (sourceLineId, targetLineId, connectionTypeId) VALUES (?,?,?)',
                (a, b, t))


class Anchors(unittest.TestCase):
    def test_range_ends_at_next_heading(self):
        con = library()
        self.assertEqual(ontology.resolve(con, {'book': 'שולחן ערוך', 'from': 'סימן א'}),
                         (1, 1, 3))
        self.assertEqual(ontology.resolve(con, {'book': 'שולחן ערוך', 'from': 'סימן א',
                                                'to': 'סימן ב'}), (1, 1, 6))

    def test_missing_anchor_is_an_error(self):
        con = library()
        with self.assertRaises(ontology.AnchorError):
            ontology.resolve(con, {'book': 'שולחן ערוך', 'from': 'סימן ג'})
        with self.assertRaises(ontology.AnchorError):
            ontology.resolve(con, {'book': 'אין ספר כזה'})

    def test_seif_narrows_to_its_lines(self):
        # סימן קלא בט"ו בשבט: רק סעיף ו מזכיר את היום; כל הסימן משך גשרים
        # על נפילת אפים (מגילה כב:, רמב"ם עבודה זרה ו).
        con = library()
        con.execute('ALTER TABLE line ADD COLUMN content TEXT')
        for i, label in [(3, 'א'), (4, 'ב'), (5, 'ג')]:
            con.execute('UPDATE line SET content = ? WHERE bookId = 1 AND lineIndex = ?',
                        ('(%s) <i data-label="%s"></i>טקסט' % (label, label), i))
        sa = {'book': 'שולחן ערוך', 'from': 'סימן ב'}
        self.assertEqual(ontology.resolve(con, dict(sa, seif='ב')), (1, 4, 5))
        self.assertEqual(ontology.resolve(con, dict(sa, seif='א', seif_to='ב')), (1, 3, 5))
        with self.assertRaises(ontology.AnchorError):
            ontology.resolve(con, dict(sa, seif='ד'))
        with self.assertRaises(ontology.AnchorError):  # סעיף מסימן אחר
            ontology.resolve(con, {'book': 'שולחן ערוך', 'from': 'סימן א', 'seif': 'א'})

    def test_ref_narrows_a_daf_to_its_lines(self):
        # תענית ז.–ח: בשאלת גשמים: דף שלם משך דרך עין משפט את חגיגה טו: (רבי מאיר
        # ואחר) ואת טור יו"ד רמו — אגדות תלמוד תורה שבאותו דף. העוגן לפי heRef.
        con = library()
        con.execute('ALTER TABLE line ADD COLUMN heRef TEXT')
        for i, label in [(3, 'א'), (4, 'ב'), (5, 'ג')]:
            con.execute('UPDATE line SET heRef = ? WHERE bookId = 1 AND lineIndex = ?',
                        ('שולחן ערוך, ב, %s' % label, i))
        sa = {'book': 'שולחן ערוך', 'from': 'סימן ב'}
        self.assertEqual(ontology.resolve(con, dict(sa, ref='ב')), (1, 4, 5))
        self.assertEqual(ontology.resolve(con, dict(sa, ref='ב', ref_to='ג')), (1, 4, 6))
        with self.assertRaises(ontology.AnchorError):
            ontology.resolve(con, dict(sa, ref='ד'))


class Spread(unittest.TestCase):
    def test_bridge_then_commentary_then_second(self):
        con = library()
        link(con, 210, 101, 9)     # גמרא שורה 10 —עין משפט→ סימן א
        link(con, 210, 310, 1)     # מפרש על אותה שורה
        link(con, 410, 310, 14)    # מפרש שני על המפרש
        got = graph.spread(con, [101, 102], TYPES)
        self.assertEqual(got[210][1], 'bridge')
        self.assertAlmostEqual(got[310][0], 0.9)            # 0.9 גשר × 1.0 פירוש
        self.assertAlmostEqual(got[410][0], 0.9 * 0.45)     # צעד שני, מוחלש
        self.assertNotIn(220, got)

    def test_hub_does_not_carry_the_topic(self):
        con = library()
        link(con, 500, 101, 9)                 # שורת סמ"ג אחת מקושרת לסימן א…
        for i in range(30):                    # …ולעוד שלושים מקומות בגמרא
            link(con, 200 + i, 500, 9)
        got = graph.spread(con, [101], TYPES)
        self.assertIn(500, got)
        self.assertFalse([l for l in got if 200 <= l < 300])

    def test_line_keeps_only_leading_topics(self):
        by_line = graph.assign({'a': {7: (0.9, 'x')}, 'b': {7: (0.5, 'x')},
                                'c': {7: (0.8, 'x')}})
        self.assertEqual([t for t, _, _ in by_line[7]], ['a', 'c'])


class Passages(unittest.TestCase):
    def test_adjacent_lines_merge_and_far_ones_split(self):
        info = {i: (3, i, 77) for i in (10, 11, 13, 30)}
        by_line = {i: [('a', 0.9, 'COMMENTARY')] for i in info}
        got = sorted(graph.passages(info, by_line), key=lambda p: p['index'])
        self.assertEqual([(p['index'], p['lines']) for p in got], [(10, 3), (30, 1)])

    def test_topics_do_not_merge(self):
        info = {10: (3, 10, 77), 11: (3, 11, 77)}
        by_line = {10: [('a', 0.9, 'x')], 11: [('b', 0.9, 'x')]}
        self.assertEqual(len(graph.passages(info, by_line)), 2)

    def test_anchored_passage_opens_at_the_first_anchor_line(self):
        # שבת כג.: שורות 478 ו-481 מקושרות כגשר, העוגן בשורות 483–486 (12.11.2026).
        info = {i: (104, i, 1726) for i in (478, 481, 483, 484, 485, 486)}
        by_line = {i: [('ch-brachot', 0.6, 'bridge', i)] for i in (478, 481)}
        by_line.update({i: [('ch-brachot', 1.0, 'anchor', i)] for i in (483, 484, 485, 486)})
        (p,) = graph.passages(info, by_line)
        self.assertEqual((p['index'], p['lines'], p['via']), (483, 6, 'anchor'))

    def test_passage_without_anchor_lines_still_opens_at_its_first_line(self):
        info = {i: (104, i, 1726) for i in (478, 481, 483)}
        by_line = {i: [('a', 0.6, 'bridge', i)] for i in info}
        (p,) = graph.passages(info, by_line)
        self.assertEqual(p['index'], 478)


class Refine(unittest.TestCase):
    """קטע גשר על פתיחת סעיף-צומת עובר לשורה שמקושרת לעניין (סמ"ג עשה כז, 6.10.2026)."""

    def lib(self):
        con = library()
        con.execute('CREATE TABLE line_toc (lineId INTEGER, tocEntryId INTEGER)')
        # סמ"ג (ספר 6), סעיף 50: כותרת 0, פתיחה 1 (ברכת המזון), שורות 2–5, ברכת הלבנה 6.
        con.execute("INSERT INTO book VALUES (6, 'סמג', 7)")
        con.executemany('INSERT INTO line VALUES (?,?,?)', [(600 + i, 6, i) for i in range(7)])
        con.executemany('INSERT INTO line_toc VALUES (?,?)', [(600 + i, 50) for i in range(7)])
        link(con, 101, 601, 9)                # העוגן מפנה אל הפתיחה
        for i in range(20):                   # …וכך עוד עשרים הלכות: צומת
            link(con, 300 + i, 601, 9)
        link(con, 210, 606, 9)                # שורת הגמרא של העניין → ברכת הלבנה
        return con

    def per_topic(self):
        return {'a': {101: (1.0, 'anchor', 101), 210: (0.9, 'bridge', 210), 601: (0.9, 'bridge', 601)}}

    def test_hub_opening_moves_to_the_topic_line(self):
        con = self.lib()
        found = [{'topic': 'a', 'bookId': 6, 'toc': 50, 'index': 1, 'via': 'bridge'}]
        self.assertEqual(graph.refine(con, found, self.per_topic()), 1)
        self.assertEqual(found[0]['index'], 6)

    def test_quiet_opening_stays(self):
        con = self.lib()
        con.execute('DELETE FROM link WHERE sourceLineId BETWEEN 300 AND 319')
        found = [{'topic': 'a', 'bookId': 6, 'toc': 50, 'index': 1, 'via': 'bridge'}]
        self.assertEqual(graph.refine(con, found, self.per_topic()), 0)
        self.assertEqual(found[0]['index'], 1)

    def test_no_topic_line_in_the_section_stays(self):
        con = self.lib()
        con.execute('DELETE FROM link WHERE targetLineId = 606')
        found = [{'topic': 'a', 'bookId': 6, 'toc': 50, 'index': 1, 'via': 'bridge'}]
        graph.refine(con, found, self.per_topic())
        self.assertEqual(found[0]['index'], 1)

def psg(book, toc, via='REFERENCE', topic='a', cores=(1,), head='', lines=1, score=0.6):
    return {'topic': topic, 'bookId': book, 'toc': toc, 'index': toc * 10, 'lines': lines,
            'score': score, 'via': via, 'cores': list(cores), 'head': head}


class Selection(unittest.TestCase):
    """מה מוצג: מקור הדין, ספרים חופשיים, ומפרשים רק על נקודה חמה בגמרא."""
    FREE = set(range(100, 200))          # ספרי שו"ת ודרוש; 1–99 הם צמודים

    def kinds(self, passages, talmudic=None):
        return {(p['bookId'], p['kind']) for p in
                selection.select(passages, self.FREE, talmudic)}

    def test_commentary_on_a_quiet_line_is_dropped(self):
        got = self.kinds([psg(5, 1, via='COMMENTARY'), psg(101, 2)])
        self.assertEqual(got, {(101, 'free')})

    def test_commentary_on_a_hot_talmud_line_is_kept(self):
        many = [psg(100 + i, i) for i in range(selection.HOT)]
        got = self.kinds(many + [psg(5, 1, via='COMMENTARY')], talmudic={1})
        self.assertIn((5, 'mefarshim'), got)

    def test_nosei_kelim_are_dropped_even_when_hot(self):
        many = [psg(100 + i, i) for i in range(selection.HOT)]
        got = self.kinds(many + [psg(5, 1, via='COMMENTARY')], talmudic=set())
        self.assertNotIn((5, 'mefarshim'), got)

    def test_source_itself_is_kept_as_makor(self):
        self.assertEqual(self.kinds([psg(1, 1, via='anchor')]), {(1, 'makor')})

    def test_free_book_on_the_seder_is_not_free(self):
        # "ערוך השולחן · סימן תרלג" מול העוגן "סימן תרלג": יושב על הסדר.
        got = self.kinds([psg(1, 1, via='anchor', head='סימן תרלג'),
                          psg(150, 2, head='סימן תרלג'), psg(151, 3, head='סימן יח')])
        self.assertEqual(got, {(1, 'makor'), (151, 'free')})

    def test_one_teshuva_is_one_source(self):
        out = selection.select([psg(101, 7, lines=2), psg(101, 7, lines=1)], self.FREE)
        self.assertEqual([(p['refs'], p['kind']) for p in out], [(3, 'free')])

    def test_huge_unit_opens_at_its_strongest_line(self):
        # ספר קושיות תחת "זמן שאלת טל ומטר": ארבע קושיות מקושרות בספר בלי סעיפים.
        # המקור האחד נפתח בשורה שציונה הגבוה ביותר, המוקדמת בשוויון — לא בשורה
        # הראשונה (דף השער או קושיה אגבית) (דיווח 18.10.2026).
        lines = [(29, 0.45), (99, 0.5), (214, 0.425), (568, 0.5)]
        found = [dict(psg(101, 7, via='LINKER', score=s), index=i, unit='huge') for i, s in lines]
        out = selection.select(found, self.FREE)
        self.assertEqual([(p['index'], p['refs']) for p in out], [(99, 4)])
        # יחידה רגילה: כל הקטעים כבר בשורת הפתיחה, והמוקדמת נשארת.
        plain = [dict(psg(101, 7, score=s), index=i) for i, s in [(70, 0.4), (70, 0.9)]]
        self.assertEqual([p['index'] for p in selection.select(plain, self.FREE)], [70])

    def test_passing_mention_falls_and_discussion_ranks_higher(self):
        a = dict(psg(101, 1), kind='free', refs=1, sim=0.01)
        b = dict(psg(102, 2), kind='free', refs=1, sim=0.30)
        c = dict(psg(103, 3), kind='free', refs=4, sim=0.30)
        out = {p['bookId']: p['score'] for p in selection.rank_free([a, b, c])}
        self.assertNotIn(101, out)
        self.assertGreater(out[103], out[102])


    def test_section_that_belongs_to_another_family_falls(self):
        # תשובה על ביטול חמץ שמצטטת אגב את סוכה דף ד.
        quote = dict(psg(101, 1), kind='free', refs=1, sim=0.20, rival=0.45)
        ours = dict(psg(102, 2), kind='free', refs=1, sim=0.20, rival=0.10)
        deep = dict(psg(103, 3), kind='free', refs=5, sim=0.20, rival=0.45)
        kept = {p['bookId'] for p in selection.rank_free([quote, ours, deep])}
        self.assertEqual(kept, {102, 103})

    def test_same_moed_rival_marks_ambiguous(self):
        # שני עניינים של סוכות: הסעיף דומה יותר לעניין השכן. המועד נכון, העניין
        # לא בטוח — נשאר, ומסומן כדי שסיווג מדויק יותר יכריע.
        a = dict(psg(101, 1), kind='free', refs=1, sim=0.20, rival=0.05, rival_same=0.30)
        b = dict(psg(102, 2), kind='free', refs=1, sim=0.20, rival=0.05, rival_same=0.22)
        c = dict(psg(103, 3), kind='free', refs=5, sim=0.20, rival=0.05, rival_same=0.30)
        out = {p['bookId']: p for p in selection.rank_free([a, b, c])}
        self.assertEqual(set(out), {101, 102, 103})
        self.assertEqual(out[101].get('ambiguous'), 'rival')
        self.assertFalse(out[102].get('ambiguous'))
        self.assertFalse(out[103].get('ambiguous'))
        self.assertEqual(out[101]['score'], out[102]['score'])

    def test_second_hop_through_a_bridge_needs_the_topic(self):
        # "מאי חנוכה" → טור חו"מ תיח (גשר, נזקי אש) → אמרי בינה על סם לזבובים.
        bridge = dict(psg(1, 1, via='bridge', cores=(9,)), kind='makor')
        grama = dict(psg(101, 2, via='LINKER', cores=(9,)), kind='free', refs=1,
                     sim=0.051, rival=0.046, marks={})
        chanuka = dict(psg(102, 3, via='LINKER', cores=(9,)), kind='free', refs=1,
                       sim=0.05, rival=0.02, marks={'chanuka': 21})
        similar = dict(psg(103, 4, via='LINKER', cores=(9,)), kind='free', refs=1,
                       sim=0.24, rival=0.02, marks={})
        on_anchor = dict(psg(104, 5, cores=(8,)), kind='free', refs=1,
                         sim=0.051, rival=0.02, marks={})
        kept = {p['bookId'] for p in selection.rank_free(
            [dict(psg(1, 0, via='anchor', cores=(8,)), kind='makor'),
             bridge, grama, chanuka, similar, on_anchor])}
        self.assertEqual(kept, {1, 102, 103, 104})


class Policy(unittest.TestCase):
    """רשימות המדיניות תופסות כותר שלם או תחילית שנגמרת בגבול מילה."""

    def test_prefix_is_a_word(self):
        self.assertTrue(ontology.policy_match('טור', ['טור']))
        self.assertTrue(ontology.policy_match('טור, אורח חיים', ['טור']))
        self.assertTrue(ontology.policy_match('משנה ברורה חלק א', ['משנה ברורה']))
        self.assertFalse(ontology.policy_match('טורי אבן', ['טור']))      # ספר למדנות חופשי
        self.assertFalse(ontology.policy_match('טורים', ['טור']))

    def test_except_list_wins(self):
        self.assertFalse(ontology.policy_match('טור, אורח חיים', ['טור'], ['טור, אורח חיים']))
        self.assertTrue(ontology.policy_match('טור, יורה דעה', ['טור'], ['טור, אורח חיים']))

    def test_ontology_except_covers_turei_even(self):
        import json
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, 'topics', 'moadim.json'), encoding='utf-8') as f:
            pol = json.load(f)['policy']
        self.assertFalse(ontology.policy_match('טורי אבן', pol['systematic'], pol.get('except', [])))


class Profiles(unittest.TestCase):
    """מוביל בלי יתרון ברור אינו נזרק אלא מסומן דו-משמעי, מתחת לסף התצוגה."""

    def test_no_lead_is_ambiguous_not_dropped(self):
        self.assertEqual(profiles.decide({'a': 0.30, 'b': 0.26}), ('a', 0.30, True))
        self.assertEqual(profiles.decide({'a': 0.30, 'b': 0.10}), ('a', 0.30, False))
        self.assertIsNone(profiles.decide({'a': 0.10, 'b': 0.05}))

    def test_ambiguous_profile_passage_stays_below_the_shelf(self):
        p = dict(psg(101, 1, via='profile'), kind='free', refs=1, sim=0.5, ambiguous='lead')
        q = dict(psg(102, 2, via='profile'), kind='free', refs=1, sim=0.5)
        out = {x['bookId']: x['score'] for x in selection.rank_free([p, q])}
        self.assertLessEqual(out[101], selection.AMBIGUOUS_MAX)
        self.assertGreater(out[102], 0.45)


CATALOG_SCHEMA = '''
CREATE TABLE book (id INTEGER PRIMARY KEY, title TEXT, categoryId INTEGER);
CREATE TABLE book_base_text (bookId INTEGER, baseBookId INTEGER);
CREATE TABLE connection_type (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE link (id INTEGER PRIMARY KEY, targetBookId INTEGER, connectionTypeId INTEGER);
CREATE TABLE book_generation (bookId INTEGER, generationId INTEGER);
CREATE TABLE generation (id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE category (id INTEGER PRIMARY KEY, parentId INTEGER, title TEXT);
CREATE TABLE category_closure (ancestorId INTEGER, descendantId INTEGER);
'''


class FreeBooks(unittest.TestCase):
    """ספר צמוד אינו חופשי — אלא בקטגוריה פתוחה (סדר התפילה)."""

    def setUp(self):
        con = sqlite3.connect(':memory:')
        con.executescript(CATALOG_SCHEMA)
        con.executemany('INSERT INTO category VALUES (?,?,?)',
                        [(1, None, 'סדר התפילה'), (2, 1, 'מפרשים'), (3, None, 'שו״ת')])
        con.executemany('INSERT INTO category_closure VALUES (?,?)',
                        [(1, 1), (1, 2), (2, 2), (3, 3)])
        con.executemany('INSERT INTO book VALUES (?,?,?)',
                        [(10, 'סידור', 1), (11, 'פירוש על הסידור', 2), (12, 'שו״ת פלוני', 3)])
        con.execute('INSERT INTO book_base_text VALUES (11, 10)')
        con.execute("INSERT INTO connection_type VALUES (1, 'COMMENTARY')")
        self.con = con

    def test_attached_book_is_not_free(self):
        self.assertEqual(selection.free_books(self.con), {10, 12})

    def test_open_category_with_base_text_is_free(self):
        self.assertEqual(selection.free_books(self.con, ['סדר התפילה']), {10, 11, 12})


class Layers(unittest.TestCase):
    def test_layer_by_category_path(self):
        self.assertEqual(layers.layer_for(['אחרונים', 'שו״ת']), 'shut')
        self.assertEqual(layers.layer_for(['ספרים', 'חסידות']), 'drush')
        self.assertEqual(layers.layer_for(['מפרשים', 'סדר התפילה'], attached=True), 'mefarshim')
        self.assertEqual(layers.layer_for(['פיוטים', 'סדר התפילה']), 'drush')
        self.assertEqual(layers.layer_for(['אחרונים', 'הלכה']), 'lomdut')


class Misc(unittest.TestCase):
    """עניין "שונות" לכל מועד: אחרון בעניינים של המועד, בקבוצה קיימת, בלי עוגנים."""

    TOPICS = [{'id': 'a', 'moed': 'sukkot', 'group': 'g1', 'anchors': [1]},
              {'id': 'b', 'moed': 'pesach', 'group': 'g2', 'anchors': [1]},
              {'id': 'c', 'moed': 'sukkot', 'group': 'g3', 'anchors': [1]}]

    def test_misc_after_the_last_topic_of_each_moed(self):
        out = ontology.with_misc(self.TOPICS)
        self.assertEqual([t['id'] for t in out], ['a', 'b', 'pesach-misc', 'c', 'sukkot-misc'])
        misc = out[-1]
        self.assertEqual((misc['group'], misc['anchors'], misc['content_only'], misc['name']),
                         ('g1', [], True, ontology.MISC_NAME))

    def test_hand_written_misc_is_not_duplicated(self):
        topics = self.TOPICS + [{'id': 'sukkot-misc', 'moed': 'sukkot', 'group': 'g1', 'anchors': []}]
        self.assertEqual([t['id'] for t in ontology.with_misc(topics)],
                         ['a', 'b', 'pesach-misc', 'c', 'sukkot-misc'])

    def test_load_adds_misc_for_every_moed(self):
        here = os.path.dirname(os.path.abspath(__file__))
        data = ontology.load(os.path.join(here, 'topics', 'moadim.json'))
        moadim = {t['moed'] for t in data['topics']}
        misc = {t['moed'] for t in data['topics'] if t.get('content_only')}
        self.assertEqual(misc, moadim)
        plain = ontology.load(os.path.join(here, 'topics', 'moadim.json'), misc=False)
        self.assertEqual(len(data['topics']), len(plain['topics']) + len(moadim))


class OntologyMatchesCatalog(unittest.TestCase):
    """עניין שמצביע על קבוצה שאינה בקטלוג נעלם מהתוסף בשקט — כל עניין חדש
    חייב לנחות על מועד וקבוצה קיימים, ובמזהה ייחודי."""

    def test_every_topic_lands_on_a_catalog_group(self):
        import json
        import re
        here = os.path.dirname(os.path.abspath(__file__))
        topics = json.load(open(os.path.join(here, 'topics', 'moadim.json'),
                                encoding='utf-8'))['topics']
        src = open(os.path.join(here, '..', 'moadei-yisrael', 'js', 'catalog.js'),
                   encoding='utf-8').read()
        groups = set()
        for moed, body in re.findall(r"id:\s*'([a-z0-9-]+)',\s*name:\s*'[^']*',\s*month:"
                                     r".*?groups:\s*\[(.*?)\]\s*\}", src, re.S):
            groups.update((moed, g) for g in re.findall(r"id:\s*'([a-z0-9-]+)'", body))
        self.assertGreater(len(groups), 50)
        ids = [t['id'] for t in topics]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual([t['id'] for t in topics if (t['moed'], t['group']) not in groups], [])
        # עניין שמוצג גם במועד נוסף (also) — גם שם הקבוצה חייבת להיות בקטלוג.
        self.assertEqual([t['id'] for t in topics for a in t.get('also', ())
                          if (a['moed'], a['group']) not in groups], [])
        also = {t['id']: t['also'] for t in topics if t.get('also')}
        self.assertEqual(also.get('sa-geshem'), [{'moed': 'sheelat-geshamim', 'group': 'hazkara'}])


class TextGate(unittest.TestCase):
    """מועד בלי מונחים במילון (יום טוב) עובר את שער המועד בכל סעיף "שקט" —
    ולכן חייב שער טקסט, אחרת כל תשובה בשחיטה נכנסת להלכות יום טוב."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        here = os.path.dirname(os.path.abspath(__file__))
        spec = importlib.util.spec_from_file_location('bt', os.path.join(here, 'build-topics.py'))
        cls.bt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.bt)

    def test_moed_without_terms_has_text_gate(self):
        import json
        import moed_terms as mt
        here = os.path.dirname(os.path.abspath(__file__))
        topics = json.load(open(os.path.join(here, 'topics', 'moadim.json'),
                                encoding='utf-8'))['topics']
        with_terms = {m for m, _ in mt.TERMS}
        bare = {t['moed'] for t in topics} - with_terms
        self.assertIn('yom-tov', bare)
        self.assertEqual(bare - set(self.bt.TEXT_GATE), set())

    def test_gate_patterns(self):
        import moed_terms as mt
        yt = self.bt.TEXT_GATE['yom-tov']
        self.assertTrue(yt.search(mt.normalize('ומותר לשחוט ביו״ט')))
        self.assertTrue(yt.search(mt.normalize('בְּיוֹם טוֹב')))
        self.assertFalse(yt.search(mt.normalize('השוחט צריך לבדוק את הסכין')))
        self.assertTrue(self.bt.TEXT_GATE['arba-tzomot'].search('ביום התענית'))
        # שם המחבר "תוספות יום טוב" אינו היום.
        self.assertFalse(yt.search(mt.normalize('כתב התוספות יום טוב במשנה')))
        self.assertTrue(yt.search(mt.normalize('הכנה מיום טוב לשבת')))
        chm = self.bt.TEXT_GATE['chol-hamoed']
        self.assertTrue(chm.search(mt.normalize('מלאכה בחול המועד')))
        self.assertTrue(chm.search(mt.normalize('דבר האבד במועד')))
        self.assertTrue(chm.search(mt.normalize('לצורך המועד')))
        self.assertTrue(chm.search(mt.normalize('כתיבה בחוה״מ')))
        self.assertFalse(chm.search(mt.normalize('הלך לבית המועד לכל חי')))
        self.assertFalse(chm.search(mt.normalize('מועדים לשמחה חגים וזמנים')))
        self.assertFalse(chm.search(mt.normalize('מסכת מועד קטן')))

    def test_ref_gate_for_rain(self):
        """מפרש או גשר של שאלת גשמים חייב להזכיר גשם: ההבדלה שבאותה משנה לא."""
        import moed_terms as mt
        g = self.bt.REF_GATE['sheelat-geshamim']
        self.assertIs(g, self.bt.REF_GATE['sa-geshem'])
        self.assertTrue(g.search(mt.normalize('מאימתי מזכירין גבורות גשמים')))
        self.assertTrue(g.search(mt.normalize('ותן טל ומטר לברכה')))
        self.assertTrue(g.search(mt.normalize('אם לא שאל מטר מחזירין אותו')))
        self.assertTrue(g.search(mt.normalize('בַּגְּשָׁמִים')))
        self.assertFalse(g.search(mt.normalize('הבדלה בחונן הדעת ונוסח החל עלינו')))
        self.assertFalse(g.search(mt.normalize('המטרה של נפילת אפיים')))


if __name__ == '__main__':
    unittest.main()
