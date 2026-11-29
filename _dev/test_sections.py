# -*- coding: utf-8 -*-
"""בדיקות ליחידת הסעיף האחידה (topicgraph/sections.py) על ספר מלאכותי בזיכרון.

הרצה: python -m unittest _dev/test_sections.py
"""

import importlib.util
import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from topicgraph import sections  # noqa: E402

SCHEMA = '''
CREATE TABLE line (id INTEGER PRIMARY KEY, bookId INTEGER, lineIndex INTEGER, charCount INTEGER,
                   content TEXT);
CREATE TABLE line_toc (lineId INTEGER PRIMARY KEY, tocEntryId INTEGER);
CREATE TABLE tocText (id INTEGER PRIMARY KEY, text TEXT);
CREATE TABLE tocEntry (id INTEGER PRIMARY KEY, bookId INTEGER, parentId INTEGER, textId INTEGER,
                       level INTEGER, lineId INTEGER);
'''


def book(entries):
    """entries: [(toc, parent, level, head, [charCount per line])] — השורות רצופות."""
    con = sqlite3.connect(':memory:')
    con.executescript(SCHEMA)
    line = 0
    for toc, parent, level, head, chars in entries:
        con.execute('INSERT INTO tocText VALUES (?,?)', (toc, head))
        first = line
        for c in chars:
            con.execute('INSERT INTO line VALUES (?,?,?,?,?)', (1000 + line, 1, line, c, 'ל%d' % line))
            con.execute('INSERT INTO line_toc VALUES (?,?)', (1000 + line, toc))
            line += 1
        con.execute('INSERT INTO tocEntry VALUES (?,?,?,?,?,?)',
                    (toc, 1, parent, toc, level, 1000 + first if chars else None))
    return con


def chasidut():
    """ספר חסידות: שער (2) עם שלוש פסקאות קטנות, ודרוש ארוך (6) לעצמו. שורות 0–7."""
    return book([
        (1, None, 0, 'ספר', [50]),
        (2, 1, 1, 'שער א', [100]),
        (3, 2, 2, 'פסקה א', [400, 300]),
        (4, 2, 2, 'פסקה ב', [500]),
        (5, 2, 2, 'פסקה ג', [200]),
        (6, 1, 1, 'דרוש לחנוכה', [900, 800]),
        (7, 1, 1, 'ריק', []),
    ])


class Units(unittest.TestCase):
    def setUp(self):
        self.con = chasidut()
        self.u = sections.units(self.con, 1)

    def test_own_and_subtree_counts(self):
        self.assertEqual((self.u[3]['chars'], self.u[3]['lines']), (700, 2))
        self.assertEqual(self.u[2]['chars'], 100)
        self.assertEqual(self.u[2]['sub_chars'], 100 + 700 + 500 + 200)
        self.assertEqual(self.u[1]['sub_chars'], 50 + 1500 + 1700)
        self.assertEqual(self.u[1]['children'], [2, 6, 7])

    def test_tiny_leaf_climbs_to_its_parent(self):
        self.assertEqual(sections.unit_of(self.u, 3), (2, ''))

    def test_siblings_share_the_parent_unit(self):
        self.assertEqual(sections.unit_of(self.u, 4)[0], sections.unit_of(self.u, 5)[0])

    def test_big_leaf_stays_itself(self):
        self.assertEqual(sections.unit_of(self.u, 6), (6, ''))

    def test_index_is_the_first_line_of_the_unit(self):
        self.assertEqual(self.u[2]['index'], 1)
        self.assertEqual(self.u[6]['index'], 6)

    def test_empty_entry_has_no_index(self):
        self.assertEqual(self.u[7]['index'], -1)

    def test_unknown_entry(self):
        self.assertEqual(sections.unit_of(self.u, 99), (99, 'unknown'))

    def test_path_skips_the_book_root(self):
        self.assertEqual(sections.path_of(self.u, 3), ['שער א'])
        self.assertEqual(sections.path_of(self.u, 6), [])

    def test_members_are_the_unit_and_what_climbed_into_it(self):
        self.assertEqual(sorted(sections.members(self.u, 2)), [2, 3, 4, 5])
        self.assertEqual(sections.members(self.u, 6), [6])
        # השורש: הפסקאות טיפסו לשער, והשער (1,500) והדרוש הם יחידות לעצמם.
        self.assertEqual(sorted(sections.members(self.u, 1)), [1, 7])

    def test_lines_of_a_unit_include_its_members(self):
        self.assertEqual([i for i, _ in sections.lines(self.con, 2)], [1, 2, 3, 4, 5])
        self.assertEqual([i for i, _ in sections.lines(self.con, 6)], [6, 7])
        self.assertEqual([i for i, _ in sections.lines(self.con, 2, limit=2)], [1, 2])
        self.assertEqual(sections.lines(self.con, 7), [])
        self.assertEqual(sections.lines(self.con, 99), [])


class Limits(unittest.TestCase):
    def test_leaf_under_a_huge_parent_stays_tiny(self):
        con = book([(1, None, 1, 'חלק', [sections.MAX_UNIT + 10]),
                    (2, 1, 2, 'פסקה', [300])])
        u = sections.units(con, 1)
        self.assertEqual(sections.unit_of(u, 2), (2, 'tiny'))
        self.assertEqual(sections.members(u, 1), [1])       # הפסקה לא טיפסה

    def test_small_book_is_one_unit(self):
        con = book([(1, None, 0, 'ספר', [10]), (2, 1, 1, 'פרק', [400]), (3, 1, 1, 'פרק', [500])])
        u = sections.units(con, 1)
        self.assertEqual(sections.unit_of(u, 2), (1, 'tiny'))

    def test_huge_unit_is_flagged(self):
        con = book([(1, None, 1, 'חלק', [sections.MAX_UNIT + 10])])
        u = sections.units(con, 1)
        self.assertEqual(sections.unit_of(u, 1), (1, 'huge'))


class ToUnits(unittest.TestCase):
    """build-topics מעביר קטעים של ספר חופשי אל יחידת הסעיף שלהם."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('bt', os.path.join(HERE, 'build-topics.py'))
        cls.bt = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.bt)

    def test_free_passage_moves_to_its_unit(self):
        con = chasidut()
        found = [{'bookId': 1, 'toc': 3, 'index': 2, 'topic': 'a'},
                 {'bookId': 1, 'toc': 6, 'index': 7, 'topic': 'a'},
                 {'bookId': 2, 'toc': 3, 'index': 2, 'topic': 'a'}]
        out = self.bt.to_units(con, found, free={1})
        self.assertEqual([(p['toc'], p['index']) for p in out], [(2, 1), (6, 6), (3, 2)])
        self.assertNotIn('unit', out[0])

    def test_bridge_passage_keeps_its_linked_line(self):
        # סמ"ג עשה כז: הסעיף פותח בברכת המזון, ובסופו ברכת הלבנה — שאליה מפנה
        # עין משפט בסנהדרין מב. הקטע עובר ליחידה אבל נפתח בשורה המקושרת, כדי
        # שהנידון, האימות והקישור יעסקו בה (דיווח 6.10.2026).
        con = chasidut()
        found = [{'bookId': 1, 'toc': 3, 'index': 2, 'topic': 'a', 'via': 'bridge'}]
        out = self.bt.to_units(con, found, free={1})
        self.assertEqual([(p['toc'], p['index']) for p in out], [(2, 2)])

    def test_huge_unit_passage_keeps_its_linked_line(self):
        # ספר קושיות: ספר שלם בלי סעיפים הוא יחידה ענקית אחת; קטע שעבר לשורת
        # הפתיחה שלה נפתח בדף השער, לא בקושיה המקושרת (דיווח 18.10.2026).
        con = book([(1, None, 1, 'ספר קושיות', [sections.MAX_UNIT + 10, 300, 300])])
        found = [{'bookId': 1, 'toc': 1, 'index': 2, 'topic': 'a', 'via': 'LINKER'}]
        out = self.bt.to_units(con, found, free={1})
        self.assertEqual([(p['toc'], p['index'], p['unit']) for p in out], [(1, 2, 'huge')])


if __name__ == '__main__':
    unittest.main()
