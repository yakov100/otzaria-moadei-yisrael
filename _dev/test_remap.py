# -*- coding: utf-8 -*-
"""בדיקות להעברת מפתחות toc למאגר חדש (_dev/remap-tocs.py) על ספרייה מלאכותית.

עדכון ספרייה של אוצריא מייבא ספרים מחדש: מזהי הסעיפים מתחלפים והשורות זזות
(5.10.2026, 11.10.2026). הקטלוג, המטמונים וקבצי המועמדים חייבים לעבור יחד.
"""

import os
import sqlite3
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from devload import load_script  # noqa: E402

rt = load_script('remap_tocs', 'remap-tocs.py')


def library(entries):
    """ספר אחד ('שות הרב', id 7). entries: [(tocId, parentId, כותרת, שורה)]."""
    con = sqlite3.connect(':memory:')
    con.executescript('''
        CREATE TABLE book (id INTEGER PRIMARY KEY, title TEXT);
        CREATE TABLE line (id INTEGER PRIMARY KEY, bookId INTEGER, lineIndex INTEGER);
        CREATE TABLE tocText (id INTEGER PRIMARY KEY, text TEXT);
        CREATE TABLE tocEntry (id INTEGER PRIMARY KEY, bookId INTEGER, parentId INTEGER,
                               textId INTEGER, lineId INTEGER);
    ''')
    con.execute("INSERT INTO book VALUES (7, 'שות הרב')")
    for eid, pid, text, li in entries:
        con.execute('INSERT INTO line VALUES (?,?,?)', (eid * 10, 7, li))
        con.execute('INSERT INTO tocText VALUES (?,?)', (eid, text))
        con.execute('INSERT INTO tocEntry VALUES (?,?,?,?,?)', (eid, 7, pid, eid, eid * 10))
    rt.book_index.__defaults__[0].clear()      # מטמון לפי ספר — בין בדיקות
    return con


class RemapLinePin(unittest.TestCase):
    # פרי עץ חיים פרק ח נעוץ לשורה 4229 תחת sa-geshem (0.16.5): העוגן זז עם הסעיף
    def test_pin_moves_with_the_section(self):
        v = {'t': 'sa-seder', 'ln': {'sa-geshem': 4229}}
        self.assertEqual(rt.remap_ln(v, (900, 5002, 4227))['ln'], {'sa-geshem': 5004})
        self.assertEqual(v['ln'], {'sa-geshem': 4229})          # המקור לא השתנה

    def test_pin_without_known_lines_is_dropped(self):
        self.assertNotIn('ln', rt.remap_ln({'t': 'x', 'ln': {'x': 5}}, (900, None, 3)))

    def test_verdict_without_pin_and_nidon_text_pass_through(self):
        self.assertEqual(rt.remap_ln({'t': 'x'}, (900, 10, 3)), {'t': 'x'})
        self.assertEqual(rt.remap_ln('נידון', (900, 10, 3)), 'נידון')


class RemapUnits(unittest.TestCase):
    def test_moved_unit_gets_new_toc_and_line(self):
        con = library([(501, None, 'סימן קיד', 130)])
        units = [{'toc': 11, 'title': 'שות הרב', 'head': 'סימן קיד', 'index': 120}]
        why = rt.remap_units(con, units)
        self.assertEqual((units[0]['toc'], units[0]['index']), (501, 130))
        self.assertEqual(why['path'], 1)             # סעיף עליון: נתיב ריק תואם

    def test_present_unit_is_untouched(self):
        con = library([(11, None, 'סימן קיד', 120)])
        units = [{'toc': 11, 'title': 'שות הרב', 'head': 'סימן קיד', 'index': 120}]
        rt.remap_units(con, units)
        self.assertEqual((units[0]['toc'], units[0]['index']), (11, 120))

    def test_repeated_head_goes_to_the_nearest_line(self):
        # "פרק א" בכל חלק; הספר זז בשלוש שורות — הקרוב בבירור נבחר.
        con = library([(601, None, 'פרק א', 13), (602, None, 'פרק א', 503)])
        units = [{'toc': 21, 'title': 'שות הרב', 'head': 'פרק א', 'index': 500}]
        why = rt.remap_units(con, units)
        self.assertEqual((units[0]['toc'], units[0]['index']), (602, 503))
        self.assertEqual(why['nearest'], 1)

    def test_repeated_head_without_a_clear_nearest_stays_ambiguous(self):
        con = library([(601, None, 'פרק א', 100), (602, None, 'פרק א', 160)])
        units = [{'toc': 21, 'title': 'שות הרב', 'head': 'פרק א', 'index': 130}]
        why = rt.remap_units(con, units)
        self.assertEqual(units[0]['toc'], 21)
        self.assertEqual(why['ambiguous'], 1)


if __name__ == '__main__':
    unittest.main()
