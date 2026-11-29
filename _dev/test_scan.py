# -*- coding: utf-8 -*-
"""בדיקות רגרסיה למילון המועדים ולבחירת הסעיפים בסריקת הספרייה.

הרצה: python -m unittest _dev/test_scan.py
"""

import importlib.util
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moed_terms as mt  # noqa: E402

_spec = importlib.util.spec_from_file_location('emit', os.path.join(HERE, 'emit-library-js.py'))
emit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(emit)


class Terms(unittest.TestCase):
    def moadim(self, text):
        return mt.find_moadim(text)

    def test_prefix_letters(self):
        self.assertEqual(self.moadim('ולפסח שמח'), ['pesach'])
        self.assertEqual(self.moadim('בחנוכה'), ['chanuka'])
        self.assertEqual(self.moadim('וכשפסח'), ['pesach'])

    def test_whole_word_only(self):
        self.assertEqual(self.moadim('מסכת פסחים'), [])
        self.assertEqual(self.moadim('אלולי'), [])

    def test_oaths_are_not_shavuot(self):
        self.assertEqual(self.moadim('ונשבע שבועות הרבה'), [])
        self.assertEqual(self.moadim('הלכות שבועות'), [])
        self.assertEqual(self.moadim('בחג השבועות'), ['shavuot'])

    def test_chanukat_habayit(self):
        self.assertEqual(self.moadim('חנוכת הבית'), [])
        self.assertEqual(self.moadim('חנוכת המזבח'), [])

    def test_longest_term_wins(self):
        self.assertEqual(self.moadim('ראש השנה לאילנות'), ['tu-bishvat'])
        self.assertEqual(self.moadim('פסח שני'), ['pesach-sheni'])
        self.assertEqual(self.moadim('שביעי של פסח'), ['shviei-pesach'])

    def test_normalization(self):
        self.assertEqual(self.moadim('פֶּסַח שֵׁנִי'), ['pesach-sheni'])
        self.assertEqual(self.moadim('ט״ו בשבט'), ['tu-bishvat'])
        self.assertEqual(self.moadim('ט&quot;ו בשבט'), ['tu-bishvat'])
        self.assertEqual(self.moadim('<b>הלכות</b> פסח'), ['pesach'])
        self.assertEqual(self.moadim('ד׳ מינים'), ['sukkot'])

    def test_sheelat_geshamim(self):
        """שאלת גשמים והזכרתם נספרות למועד של ז' בחשוון; "טל ומטר" לבדו — לא."""
        self.assertEqual(self.moadim('ומתחילין לשאול מטר'), ['sheelat-geshamim'])
        self.assertEqual(self.moadim('ותן טל ומטר לברכה'), ['sheelat-geshamim'])
        self.assertEqual(self.moadim("בז' במרחשון"), ['sheelat-geshamim'])
        self.assertEqual(self.moadim('ונתן טל ומטר'), [])
        self.assertEqual(self.moadim('גשמים מרובים'), [])
        self.assertEqual(mt.group_for('sheelat-geshamim', 'ספק אם הזכיר',
                                      ['inyana', 'zman', 'taut', 'hazkara']), 'taut')

    def test_counts(self):
        self.assertEqual(mt.count_moadim('פסח ופסח וחנוכה'), {'pesach': 2, 'chanuka': 1})

    def test_group_falls_back_to_known(self):
        self.assertEqual(mt.group_for('pesach', 'הלכות מצה', ['hachana', 'matza']), 'matza')
        self.assertEqual(mt.group_for('tu-bav', 'משהו', ['inyana']), 'inyana')
    def test_four_parshiyot_alone_may_be_tefillin(self):
        self.assertEqual(self.moadim('ארבע פרשיות שבתפילין'), [])
        self.assertEqual(self.moadim('בשבת זכור ובפרשת פרה'), ['arba-parshiyot', 'arba-parshiyot'])

    def test_half_shekel_is_the_torah_tax_not_purim(self):
        self.assertEqual(self.moadim('פרשת כי תשא מחצית השקל'), [])
        self.assertEqual(self.moadim('נותנים זכר למחצית השקל'), ['purim'])

    def test_bare_kippurim_is_not_purim(self):
        # "ערב הכפורים" בלי "יום": הסרת התחילית כ' עשתה ממנו "פורים" (4,088 פעמים).
        self.assertEqual(self.moadim('בערב הכפורים'), ['yom-kippur'])
        self.assertEqual(self.moadim('מוצאי כפורים וכיפורים'), ['yom-kippur', 'yom-kippur'])
        self.assertEqual(self.moadim('לכפורים'), ['yom-kippur'])
        self.assertEqual(self.moadim('יום הכפורים'), ['yom-kippur'])
        self.assertEqual(self.moadim('בפורים'), ['purim'])


def section(sid, parent, chars, hits, head='', headHits=None, line=0):
    return {'id': sid, 'parent': parent, 'level': 0 if parent is None else 1,
            'line': line, 'head': head, 'unique': True, 'chars': chars,
            'hits': hits, 'headHits': headHits or {}}


def book(sections, hits=None, chars=10 ** 6, titleHits=None):
    return {'title': 'ספר', 'category': ['הלכה'], 'chars': chars,
            'hits': hits or {}, 'titleHits': titleHits or {}, 'sections': sections}


class Selection(unittest.TestCase):
    def test_passing_mention_is_not_a_source(self):
        b = book([section(1, None, 5000, {'pesach': 1})], {'pesach': 1})
        self.assertEqual(emit.pick_for_book(b, ['pesach']), [])

    def test_dense_section_is_a_source(self):
        b = book([section(1, None, 4000, {'pesach': 12}, line=40)], {'pesach': 12})
        picks = emit.pick_for_book(b, ['pesach'])
        self.assertEqual([(p[0], p[1], p[2]['id']) for p in picks], [('pesach', 'text', 1)])

    def test_topmost_qualifying_section(self):
        b = book([section(1, None, 8000, {'pesach': 30}),
                  section(2, 1, 4000, {'pesach': 20})], {'pesach': 30})
        picks = emit.pick_for_book(b, ['pesach'])
        self.assertEqual([p[2]['id'] for p in picks], [1])

    def test_heading_beats_text_and_covers_children(self):
        b = book([section(1, None, 50000, {'chanuka': 10}, 'הלכות חנוכה', {'chanuka': 1}),
                  section(2, 1, 3000, {'chanuka': 9})], {'chanuka': 10})
        picks = emit.pick_for_book(b, ['chanuka'])
        self.assertEqual([(p[1], p[2]['id']) for p in picks], [('toc', 1)])

    def test_title_means_whole_book(self):
        b = book([section(1, None, 3000, {'purim': 9})], {'purim': 9}, titleHits={'purim': 1})
        picks = emit.pick_for_book(b, ['purim'])
        self.assertEqual([(p[1], p[2]) for p in picks], [('book', None)])

    def test_type_by_category(self):
        self.assertEqual(emit.type_for(['תנ״ך', 'דרשות ודרושים']), 'drashot')
        self.assertEqual(emit.type_for(['תלמוד בבלי', 'סדר מועד']), 'sugyot')
        self.assertEqual(emit.type_for(['שו״ת', 'אחרונים']), 'halacha')
        self.assertEqual(emit.type_for(['משהו אחר']), 'likutim')


class Units(unittest.TestCase):
    """הסריקה סופרת לפי יחידת סעיף: פסקה קטנה מצטרפת לסעיף שמעליה, הספירות אינן
    מתגלגלות לשורש, וכותרות האבות נספרות ב-pathHits."""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location('scan', os.path.join(HERE, 'scan-library.py'))
        cls.scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.scan)
        import test_sections
        cls.con = test_sections.book([
            (1, None, 0, 'ספר', [50]),
            (2, 1, 1, 'הלכות חנוכה', [100]),
            (3, 2, 2, 'פסקה א', [400, 300]),
            (4, 2, 2, 'פסקה ב', [500]),
            (5, 2, 2, 'פסקה ג', [200]),
            (6, 1, 1, 'דרוש לפורים', [900, 800]),
        ])
        # תוכן: השורה השנייה של פסקה א מזכירה חנוכה פעמיים; הדרוש מזכיר פורים פעם אחת.
        cls.con.execute("UPDATE line SET content = 'נר חנוכה ונרות חנוכה' WHERE lineIndex = 3")
        cls.con.execute("UPDATE line SET content = 'שמחת פורים' WHERE lineIndex = 7")

    def test_counts_are_per_unit_not_rolled_up(self):
        chars, hits, secs, ntoc = self.scan.scan_book(self.con, 1)
        by_id = {s['id']: s for s in secs}
        self.assertEqual(hits, {'chanuka': 2, 'purim': 1})
        self.assertEqual(ntoc, 6)
        # הפסקאות טיפסו לשער (2): הספירות שלו כוללות אותן, והשורש (1) אינו נשמר.
        self.assertEqual(by_id[2]['hits'], {'chanuka': 2})
        self.assertEqual(by_id[2]['members'], 4)
        self.assertEqual(by_id[2]['headHits'], {'chanuka': 1})
        self.assertEqual(by_id[2]['line'], 1)
        self.assertNotIn(1, by_id)
        self.assertNotIn(3, by_id)
        # הדרוש הוא יחידה לעצמו; אזכור אחד אינו מספיק, אבל הכותרת מצילה אותו.
        self.assertEqual((by_id[6]['hits'], by_id[6]['headHits']), ({'purim': 1}, {'purim': 1}))
        self.assertEqual(by_id[6]['pathHits'], {})

    def test_legacy_rolls_up_to_parents(self):
        _, _, secs, _ = self.scan.scan_book_legacy(self.con, 1)
        by_id = {s['id']: s for s in secs}
        self.assertEqual(by_id[1]['hits'], {'chanuka': 2, 'purim': 1})
        self.assertEqual(by_id[3]['hits'], {'chanuka': 2})


if __name__ == '__main__':
    unittest.main()
