# -*- coding: utf-8 -*-
"""בדיקות לביקורת העניינים (audit-topics.py): זיהוי עוגן רחוק.

הרצה: python -m unittest _dev/test_audit.py
"""

import importlib.util
import json
import os
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('audit', os.path.join(HERE, 'audit-topics.py'))
audit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(audit)


class FarAnchor(unittest.TestCase):
    def test_elul_teshuva_on_bechira_chapters(self):
        # המקרה שהוליד את הבדיקה: "עבודת התשובה בחודש אלול" עוגן ברמב"ם תשובה
        # ה–י. העוגן לא הזכיר אלול או ראש השנה, ו-24 מתוך 40 מקורות לא הזכירו.
        self.assertTrue(audit.far_anchor(0, 40, 24))

    def test_note_approves(self):
        self.assertFalse(audit.far_anchor(0, 18, 18, 'אגדת רשב"י; הקשר בתוכן'))

    def test_anchor_that_names_the_moed(self):
        self.assertFalse(audit.far_anchor(3, 40, 24))

    def test_most_sources_name_the_moed(self):
        self.assertFalse(audit.far_anchor(0, 38, 9))

    def test_too_few_sources_to_judge(self):
        self.assertFalse(audit.far_anchor(0, audit.FAR_MIN - 1, audit.FAR_MIN - 1))

    def test_anchorless_topic_is_not_far(self):
        # עניין תוכן בלבד ("שונות"): אין עוגן, ולכן אין עוגן רחוק.
        self.assertFalse(audit.far_anchor(0, 40, 24, anchors=[]))
        self.assertTrue(audit.far_anchor(0, 40, 24, anchors=[{'book': 'x'}]))


class TermHits(unittest.TestCase):
    def test_gate_moadim_are_counted_from_the_gate(self):
        h = audit.term_hits('הלכות יום טוב: ביו"ט מותר, ובחול המועד אסור; וכן בפסח.')
        self.assertEqual((h.get('yom-tov'), h.get('chol-hamoed'), h.get('pesach')), (2, 1, 1))

    def test_dictionary_moadim_are_not_overridden(self):
        self.assertNotIn('yom-tov', audit.term_hits('בפורים קוראים את המגילה'))


class Ontology(unittest.TestCase):
    def test_anchor_notes_carry_a_reason(self):
        topics = json.load(open(os.path.join(HERE, 'topics', 'moadim.json'),
                                encoding='utf-8'))['topics']
        for t in topics:
            if 'anchor_note' in t:
                self.assertGreater(len(t['anchor_note'].split()), 3, t['id'])

    def test_elul_teshuva_not_on_bechira_chapters(self):
        topics = json.load(open(os.path.join(HERE, 'topics', 'moadim.json'),
                                encoding='utf-8'))['topics']
        t = next(t for t in topics if t['id'] == 'el-teshuva')
        self.assertNotIn('anchor_note', t)
        for a in t['anchors']:
            if a['book'] == 'משנה תורה, הלכות תשובה':
                self.assertNotIn(a['from'], ('פרק ה', 'פרק ו', 'פרק ח', 'פרק ט', 'פרק י'))


if __name__ == '__main__':
    unittest.main()


_spec = importlib.util.spec_from_file_location('emit', os.path.join(HERE, 'emit-topics-js.py'))
emit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(emit)


class AnchorNidon(unittest.TestCase):
    # ט"ו בשבט מעוגן בסעיף ו של סימן קלא; הנידון שבמטמון הוא של הסימן כולו
    # ("דיני נפילת אפים ועל איזה צד מטים") ולא אמר למה המקור שם.
    ANCHORS = [{'book': 'שולחן ערוך, אורח חיים', 'from': 'סימן קלא',
                          'seif': 'ו', 'nidon': 'ימים שאין נופלים בהם על פניהם'}]

    def src(self, **kw):
        return dict({'book': 'שולחן ערוך, אורח חיים', 'head': 'סימן קלא', 'via': 'anchor'}, **kw)

    def test_anchor_source_gets_anchor_nidon(self):
        self.assertEqual(emit.anchor_nidon(self.ANCHORS, self.src()), 'ימים שאין נופלים בהם על פניהם')

    def test_other_sources_keep_cache(self):
        self.assertIsNone(emit.anchor_nidon(self.ANCHORS, self.src(via='bridge')))
        self.assertIsNone(emit.anchor_nidon(self.ANCHORS, self.src(head='סימן קלב')))


class Pick(unittest.TestCase):
    def test_same_place_is_picked_once(self):
        a = {'bookId': 1, 'index': 5, 'score': 0.9, 'layer': 'makor', 'kind': 'makor'}
        b = dict(a, score=0.8)
        c = dict(a, index=9, score=0.7)
        self.assertEqual([p['index'] for p in emit.pick([a, b, c])], [5, 9])

    def test_free_layers_are_not_capped(self):
        # 25.9.2026: מכסה על דרוש/שו"ת הסתירה מקורות נכונים; מקור ומפרשים נשארים מוגבלים
        drush = [{'bookId': 1, 'index': i, 'score': 0.9, 'layer': 'drush', 'kind': 'free'}
                 for i in range(60)]
        self.assertEqual(len(emit.pick(drush)), 60)
        mef = [dict(p, layer='mefarshim', bookId=i) for i, p in enumerate(drush)]
        self.assertEqual(len(emit.pick(mef)), emit.CAP['mefarshim'])
        one_book = [dict(p, layer='makor') for p in drush]
        self.assertEqual(len(emit.pick(one_book)), emit.MAX_PER_BOOK)

    def test_misc_topic_needs_a_few_sources(self):
        misc = {'id': 'x-misc', 'content_only': True}
        self.assertFalse(emit.keep_topic(misc, [1, 2]))
        self.assertTrue(emit.keep_topic(misc, [1, 2, 3]))
        self.assertTrue(emit.keep_topic({'id': 'x'}, [1]))
        self.assertFalse(emit.keep_topic({'id': 'x'}, []))

    def test_llm_source_survives_weak_mention(self):
        # פסק של המסווג גובר על ספירת האזכורים: המועד שלו נזכר פעם אחת, אחר — שש.
        p = {'kind': 'free', 'refs': 1, 'marks': {'chanuka': 1, 'pesach': 6}, 'head': ''}
        self.assertTrue(emit.weak_mention(p, ('chanuka',)))
        self.assertFalse(emit.weak_mention(dict(p, origin='llm'), ('chanuka',)))
