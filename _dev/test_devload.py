# -*- coding: utf-8 -*-
"""devload: טעינת סקריפט במקף כמודול, פעם אחת לתהליך; והמודולים המשותפים kin ו-library."""

import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import devload  # noqa: E402
from topicgraph import kin, library  # noqa: E402

KIN = {'pesach': ('erev-pesach', 'chol-hamoed'), 'yom-tov': ('pesach', 'sukkot')}


class DevloadTest(unittest.TestCase):
    def test_same_file_loaded_once(self):
        a = devload.load_script('bt_a', 'build-topics.py')
        b = devload.load_script('bt_b', 'build-topics.py')
        self.assertIs(a, b)
        self.assertTrue(hasattr(a, 'KIN'))

    def test_path_is_normalized(self):
        a = devload.load_script('mt_a', 'moed_terms.py')
        b = devload.load_script('mt_b', os.path.join('.', 'moed_terms.py'))
        self.assertIs(a, b)


class KinTest(unittest.TestCase):
    def test_family_puts_moed_first(self):
        self.assertEqual(kin.family('pesach', KIN), ('pesach', 'erev-pesach', 'chol-hamoed'))
        self.assertEqual(kin.family('purim', KIN), ('purim',))

    def test_header_moadim_adds_reverse_kin(self):
        self.assertEqual(kin.header_moadim('pesach', KIN), ['pesach', 'erev-pesach', 'chol-hamoed', 'yom-tov'])

    def test_bounced_both_directions(self):
        self.assertFalse(kin.bounced({'hm': 'pesach', 'm': 'pesach'}, KIN))
        self.assertFalse(kin.bounced({'hm': 'pesach', 'm': 'erev-pesach'}, KIN))   # במשפחה
        self.assertFalse(kin.bounced({'hm': 'pesach', 'm': 'yom-tov'}, KIN))       # פסח במשפחת יום טוב
        self.assertTrue(kin.bounced({'hm': 'pesach', 'm': 'purim'}, KIN))
        self.assertFalse(kin.bounced({'hm': None, 'm': 'purim'}, KIN))


class LibraryTest(unittest.TestCase):
    def test_connect_is_read_only_uri(self):
        # קובץ שאינו קיים: חיבור mode=ro אינו יוצר אותו, וכישלון הוא בפתיחה — לא ביצירת קובץ.
        path = os.path.join(HERE, 'no-such-dir', 'seforim.db')
        with self.assertRaises(Exception):
            library.connect(path).execute('SELECT 1')
        self.assertFalse(os.path.exists(path))

    def test_default_db_under_appdata(self):
        self.assertTrue(library.DB.endswith(os.path.join('otzaria', 'books', 'seforim.db')))

    def test_compressed_content_reads_as_text(self):
        # סכימה 6 (5.10.2026): התוכן ב-line_content, דחוס ב-zstd עם מילון. השאילתות
        # הישנות (`SELECT content FROM line`) חייבות להמשיך לקבל טקסט.
        try:
            import zstandard
        except ImportError:
            self.skipTest('zstandard אינו מותקן')
        path = os.path.join(tempfile.mkdtemp(), 'new.db')
        con = sqlite3.connect(path)
        con.executescript('''
            CREATE TABLE line (id INTEGER PRIMARY KEY, bookId INTEGER, lineIndex INTEGER,
                               heRef TEXT, tocEntryId INTEGER, charCount INTEGER DEFAULT 0);
            CREATE TABLE line_content (id INTEGER PRIMARY KEY, content TEXT NOT NULL);
            CREATE TABLE zstd_dict (id INTEGER PRIMARY KEY, dict BLOB NOT NULL);''')
        samples = [('טקסט %d גשמים' % i).encode('utf-8') for i in range(200)]
        d = zstandard.train_dictionary(4096, samples, dict_id=7)
        comp = zstandard.ZstdCompressor(dict_data=d)
        con.execute('INSERT INTO zstd_dict VALUES (7, ?)', (d.as_bytes(),))
        con.execute('INSERT INTO line (id, bookId, lineIndex) VALUES (1, 1, 0)')
        con.execute('INSERT INTO line_content VALUES (1, ?)', (comp.compress('גדול יום הגשמים'.encode('utf-8')),))
        con.execute('INSERT INTO line (id, bookId, lineIndex) VALUES (2, 1, 1)')
        con.execute('INSERT INTO line_content VALUES (2, ?)', ('טקסט פשוט',))
        con.commit()
        con.close()
        rows = library.connect(path).execute(
            'SELECT lineIndex, content FROM line WHERE bookId = 1 ORDER BY lineIndex').fetchall()
        self.assertEqual(rows, [(0, 'גדול יום הגשמים'), (1, 'טקסט פשוט')])


if __name__ == '__main__':
    unittest.main()
