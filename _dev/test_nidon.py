# -*- coding: utf-8 -*-
"""בדיקות לשורת הנידון: המיסוך לפני השליחה לניסוח, והניקוי לפני המטמון.

המילים החסומות נבנות כאן מהתעתיק (`_hebrew`) ולא נכתבות בעברית, מאותה סיבה
שבקובץ המקור.

    python -m unittest discover -s _dev -p "test_*.py"
"""

import importlib.util
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


extract = load('nidon_extract', 'nidon-extract.py')
merge = load('nidon_merge', 'nidon-merge.py')


class Mask(unittest.TestCase):
    def test_blocked_word_with_prefix_is_masked(self):
        word = 'ב' + extract._hebrew("'wns")
        self.assertEqual(extract.mask('שאני ' + word + ' רחמנא פטריה'), 'שאני […] רחמנא פטריה')

    def test_blocked_word_with_suffix_is_masked(self):
        word = 'ה' + extract._hebrew('btwl') + 'ה'
        self.assertNotIn(word, extract.mask('דין ' + word + ' בכתובה'))

    def test_every_stem_is_masked(self):
        for stem in extract.MASKED_STEMS:
            word = extract._hebrew(stem)
            self.assertEqual(extract.mask(word), '[…]', stem)

    def test_ordinary_text_is_untouched(self):
        text = 'סוכה שהיא גבוהה למעלה מעשרים אמה פסולה'
        self.assertEqual(extract.mask(text), text)

    def test_stem_inside_a_longer_word_is_left(self):
        # רק מילה שלמה (עם תחיליות וסיומות קצרות) — לא כל רצף אותיות.
        long_word = 'אבגד' + extract._hebrew('btwl') + 'יםאבג'
        self.assertEqual(extract.mask(long_word), long_word)

    def test_heading_line_is_dropped_from_opening(self):
        self.assertEqual(extract.opening(['<b>סימן א</b>', 'בדין <i>סוכה</i>'], 'סימן א'),
                         'בדין סוכה')


class Clean(unittest.TestCase):
    def test_trailing_period_and_quotes_go(self):
        self.assertEqual(merge.clean('"האם מותר לטלטל שופר ביום טוב."'),
                         'האם מותר לטלטל שופר ביום טוב')

    def test_abbreviation_keeps_its_mark(self):
        self.assertEqual(merge.clean('דעת הרמב"ם בברכת הלל'), 'דעת הרמב״ם בברכת הלל')

    def test_nikud_goes(self):
        self.assertEqual(merge.clean('טַעַם אכילת מצה'), 'טעם אכילת מצה')

    def test_empty_short_and_long_are_dropped(self):
        self.assertEqual(merge.clean(''), '')
        self.assertEqual(merge.clean('סוכה'), '')
        self.assertEqual(merge.clean(' '.join(['מילה'] * 20)), '')
        self.assertEqual(merge.clean(None), '')

    def test_merge_keeps_existing_unless_replace(self):
        cache = {'1': 'ישן בדין סוכה'}
        added, dropped = merge.merge(cache, [{'1': 'חדש בדין סוכה', '2': '', '3': 'דין ערבה בהושענא רבה'}])
        self.assertEqual((added, dropped), (1, 1))
        self.assertEqual(cache['1'], 'ישן בדין סוכה')
        merge.merge(cache, [{'1': 'חדש בדין סוכה'}], replace=True)
        self.assertEqual(cache['1'], 'חדש בדין סוכה')



class MidSectionKey(unittest.TestCase):
    """מקור שנכנס בשורה באמצע סעיף ארוך מקבל נידון משלו (שיעור הסוכה ← הלכה ח
    ברמב"ם פרק ו; הנידון של פתיחת הפרק היה "קטנים פטורים מן הסוכה")."""

    LINES = [(79, 'פרק ו')] + [(80 + k, 'א' * 400) for k in range(10)]

    def test_line_near_the_opening_keeps_section_key(self):
        self.assertEqual(extract.nidon_key(29249, 80, self.LINES), '29249')
        self.assertEqual(extract.nidon_key(29249, 81, self.LINES), '29249')

    def test_line_far_into_section_gets_its_own_key(self):
        self.assertEqual(extract.nidon_key(29249, 87, self.LINES), '29249@87')

    def test_source_key_cuts_text_at_the_line(self):
        memo = {29249: self.LINES}
        p = {'toc': 29249, 'index': 87, 'origin': 'graph'}
        key, lines = extract.source_key(None, p, memo)
        self.assertEqual(key, '29249@87')
        self.assertEqual(lines[0][0], 87)

    def test_classifier_units_keep_section_key(self):
        memo = {29249: self.LINES}
        p = {'toc': 29249, 'index': 87, 'origin': 'llm'}
        self.assertEqual(extract.source_key(None, p, memo)[0], '29249')

    def test_pinned_classifier_unit_gets_line_key(self):
        # פסק עם ln (overlay): פרי עץ חיים פרק ח תחת "משיב הרוח" — הנידון מהשורה, גם קרוב לפתיחה
        memo = {29249: self.LINES}
        p = {'toc': 29249, 'index': 81, 'origin': 'llm', 'pin': 1}
        key, lines = extract.source_key(None, p, memo)
        self.assertEqual((key, lines[0][0]), ('29249@81', 81))

    def test_manual_line_key_wins_near_the_opening(self):
        # דיווח 26.11.2026 (יומא ע., ר"ח טבת): נידון ידני "toc@שורה" גובר על נידון הסעיף
        memo = {29249: self.LINES}
        p = {'toc': 29249, 'index': 81, 'origin': 'graph'}
        self.assertEqual(extract.source_key(None, p, memo)[0], '29249')
        key, lines = extract.source_key(None, p, memo, {'29249@81': 'x'})
        self.assertEqual((key, lines[0][0]), ('29249@81', 81))
        p_llm = dict(p, origin='llm')   # יחידת מסווג בלי pin: נשארת בסעיף
        self.assertEqual(extract.source_key(None, p_llm, memo, {'29249@81': 'x'})[0], '29249')

    def test_merge_accepts_line_keys(self):
        cache = {}
        merge.merge(cache, [{'29249@87': 'ראשו ורובו בסוכה ושולחנו בתוך הבית'}])
        self.assertIn('29249@87', cache)

    def test_cache_order_puts_line_keys_after_their_section(self):
        keys = ['29249@87', '300', '29249', '29249@9']
        self.assertEqual(sorted(keys, key=merge.order), ['300', '29249', '29249@9', '29249@87'])


class CalendarSense(unittest.TestCase):
    """נידון שאומר שראש חודש חל במועד שאינו יכול לחול בו (סוכות, פסח, שבועות,
    פורים, יום הכיפורים) — ניסוח המודל חיבר שני עניינים מהסעיף לצירוף שאינו קיים."""

    IMPOSSIBLE = re.compile(
        r'(ראש חודש|ר"ח)\s*(ש?חל|ב|של)\s*\S*\s*(סוכות|פסח|שבועות|פורים|יום הכיפורים|יום כיפור)'
        r'|(סוכות|פסח|שבועות|פורים|יום הכיפורים)\s*ש?חל\S*\s*ב?(ראש חודש|ר"ח)'
        r'|חנוכה\s*ב(יום כיפור|יום הכיפורים|יוה[״"]כ)')

    def test_pattern_catches_the_known_case(self):
        self.assertTrue(self.IMPOSSIBLE.search('חזרת ברכת המזון בראש חודש שחל בסוכות'))
        self.assertTrue(self.IMPOSSIBLE.search('הזכרת חנוכה ביום כיפור שחל בשבת'))
        self.assertFalse(self.IMPOSSIBLE.search('ראש חודש שחל בשבת'))

    def test_no_title_puts_rosh_chodesh_inside_a_festival(self):
        cache = json.load(open(os.path.join(HERE, 'nidon.json'), encoding='utf-8'))
        bad = {k: v for k, v in cache.items() if self.IMPOSSIBLE.search(v)}
        self.assertEqual(bad, {})


if __name__ == '__main__':
    unittest.main()
