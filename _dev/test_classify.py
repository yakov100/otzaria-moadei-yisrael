# -*- coding: utf-8 -*-
"""בדיקות לצנרת הסיווג בסוכני משנה (_dev/classify): מיסוך, כותרות, מטמון, אימות, מיזוג.

הרצה: python -m unittest _dev/test_classify.py
"""

import importlib.util
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CLS = os.path.join(HERE, 'classify')
sys.path.insert(0, HERE)
sys.path.insert(0, CLS)
import common  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(CLS, name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


extract = load('extract')
validate = load('validate')
merge = load('merge')
stale = load('stale')
nx = common.load_dev('nidonx', 'nidon-extract.py')

KIN = {'chol-hamoed': ('sukkot', 'pesach'), 'erev-pesach': ('pesach',), 'pesach': ('erev-pesach',),
       'yom-tov': ('pesach', 'sukkot')}
TOPICS = [{'id': 'pes-a', 'name': 'א', 'moed': 'pesach', 'group': 'g'},
          {'id': 'ep-a', 'name': 'ב', 'moed': 'erev-pesach', 'group': 'g'},
          {'id': 'yt-a', 'name': 'ג', 'moed': 'yom-tov', 'group': 'g'},
          {'id': 'suk-a', 'name': 'ד', 'moed': 'sukkot', 'group': 'g'},
          {'id': 'chn-a', 'name': 'ה', 'moed': 'chanuka', 'group': 'g'}]
BY_ID = {t['id']: t for t in TOPICS}
MOADIM = {t['moed'] for t in TOPICS}
BLOCKED = nx._hebrew(nx.MASKED_STEMS[0])          # מילה חסומה, בעברית, לבדיקה בלבד


class Header(unittest.TestCase):
    def test_family_both_ways(self):
        # פסח: משפחתו (ערב פסח) ומי שפסח במשפחתו (חול המועד, יום טוב); לא חנוכה.
        ids = [t['id'] for t in common.header_topics('pesach', TOPICS, KIN)]
        self.assertEqual(ids, ['pes-a', 'ep-a', 'yt-a'])
        self.assertEqual(common.header_moadim('pesach', KIN), ['pesach', 'erev-pesach', 'chol-hamoed', 'yom-tov'])

    def test_hash_changes_only_for_the_moed_touched(self):
        h1 = common.topic_hash('pesach', TOPICS, KIN)
        h2 = common.topic_hash('chanuka', TOPICS, KIN)
        more = TOPICS + [{'id': 'chn-b', 'name': 'ו', 'moed': 'chanuka', 'group': 'g'}]
        self.assertEqual(common.topic_hash('pesach', more, KIN), h1)
        self.assertNotEqual(common.topic_hash('chanuka', more, KIN), h2)


class Items(unittest.TestCase):
    def unit(self):
        return {'toc': 7, 'title': 'ספר ' + BLOCKED, 'layer': 'shut', 'head': 'סימן ' + BLOCKED,
                'path': ['שער ' + BLOCKED], 'counts': {'pesach': 4}, 'index': 3, 'book': 1,
                'graph': [{'topic': 'pes-a'}], 'prof': [('ep-a', 0.2), ('pes-a', 0.1)]}

    def item(self, lines, nidon=None):
        return extract.item_for(self.unit(), lines, nidon, nx.mask, nx.plain, nx.opening,
                                {'yom-tov': __import__('re').compile('יום טוב')})

    def test_every_text_field_is_masked(self):
        it = self.item([(3, 'סימן ' + BLOCKED), (4, '<b>שאלה</b> על ' + BLOCKED + ' בפסח')],
                       nidon='נידון ' + BLOCKED)
        for field in ('book', 'head', 'open', 'nidon'):
            self.assertNotIn(BLOCKED, it[field], field)
            self.assertIn('[…]', it[field], field)
        self.assertNotIn(BLOCKED, it['path'][0])

    def test_heading_line_is_dropped_and_html_stripped(self):
        it = self.item([(3, 'סימן ' + BLOCKED), (4, '<b>שאלה</b> בפסח')])
        self.assertEqual(it['open'], 'שאלה בפסח')

    def test_hints_and_gate(self):
        it = self.item([(3, 'x'), (4, 'מותר ביום טוב')])
        self.assertEqual(it['hint'], {'g': ['pes-a'], 'p': ['ep-a', 'pes-a']})
        self.assertEqual(it['gate'], ['yom-tov'])
        self.assertIsNone(it['nidon'])

    def test_peak_is_the_densest_line_outside_the_opening(self):
        lines = [(3, 'x')] + [(i, 'שורה רגילה') for i in range(4, 40)] + \
                [(40, 'בפסח ובסוכות ובחנוכה ' + BLOCKED)]
        it = self.item(lines)
        self.assertTrue(it['peak'].startswith('בפסח ובסוכות'))
        self.assertNotIn(BLOCKED, it['peak'])
        # שורה צפופה שכבר בפתיחה אינה חוזרת.
        it2 = self.item([(3, 'x'), (4, 'בפסח ובסוכות ובחנוכה')])
        self.assertEqual(it2['peak'], '')


class Cache(unittest.TestCase):
    def test_skip_honours_prompt_version_and_topic_hash(self):
        cache = {'7': {'v': common.PROMPT_VERSION, 'th': 'abc'}}
        self.assertTrue(extract.is_cached(cache, 7, 'abc'))
        self.assertFalse(extract.is_cached(cache, 7, 'xyz'))
        self.assertFalse(extract.is_cached({'7': {'v': 0, 'th': 'abc'}}, 7, 'abc'))
        self.assertFalse(extract.is_cached(cache, 8, 'abc'))

    def test_batches_never_mix_moadim(self):
        moed_of = {t['id']: t['moed'] for t in TOPICS}
        units = [{'dominant': 'pesach', 'moeds': ['pesach']}, {'dominant': None, 'moeds': ['sukkot']},
                 {'dominant': None, 'moeds': [], 'graph': [{'topic': 'chn-a'}]},
                 {'dominant': None, 'moeds': []}]
        groups = extract.group_units(units, moed_of)
        self.assertEqual({m: len(v) for m, v in groups.items()}, {'pesach': 1, 'sukkot': 1, 'chanuka': 1})


class Verdicts(unittest.TestCase):
    def v(self, **kw):
        d = {'m': 'pesach', 't': 'pes-a', 's': None, 'main': 1, 'conf': 2, 'k': 'din', 'new': ''}
        d.update(kw)
        return d

    def test_valid_and_invalid(self):
        header = {t['id'] for t in common.header_topics('pesach', TOPICS, KIN)}
        ok = lambda **kw: common.verdict_ok(self.v(**kw), MOADIM, BY_ID, header)
        self.assertTrue(ok())
        self.assertTrue(ok(m='yom-tov', t='yt-a'))           # עניין של משפחה בכותרת
        self.assertTrue(ok(m='chanuka', t=None))              # מוקפץ למועד אחר
        self.assertTrue(ok(m=None, t=None, k='mention'))
        self.assertFalse(ok(t='chn-a'))                       # עניין שאינו בכותרת
        self.assertFalse(ok(t='nope'))
        self.assertFalse(ok(m='nope'))
        self.assertFalse(ok(m=None, t='pes-a'))               # עניין בלי מועד
        self.assertFalse(ok(s='pes-a'))                       # משני = ראשי
        self.assertFalse(ok(k='drash'))
        self.assertFalse(ok(conf=5))
        self.assertFalse(common.verdict_ok('x', MOADIM, BY_ID, header))

    def test_moed_alias_is_normalized(self):
        header = {t['id'] for t in common.header_topics('pesach', TOPICS, KIN)}
        v = self.v(m='chanukah', t=None)                      # כתיב שגוי חוזר של סוכנים
        self.assertTrue(common.verdict_ok(v, MOADIM, BY_ID, header))
        self.assertEqual(v['m'], 'chanuka')
        self.assertEqual(common.normalize({'m': 'tzom-gedalia'})['m'], 'arba-tzomot')
        self.assertEqual(common.normalize({'m': 'asara-btevet'})['m'], 'arba-tzomot')

    def test_check_counts(self):
        header = {'moed': 'pesach', 'kin': ['erev-pesach', 'chol-hamoed', 'yom-tov'],
                  'topics': common.header_topics('pesach', TOPICS, KIN)}
        items = [{'toc': i} for i in (1, 2, 3, 4)]
        verdicts = {'1': self.v(), '2': self.v(t=None), '3': self.v(m='chanuka', t=None, new='x'),
                    '5': self.v()}
        bad, missing, extra, stats = validate.check(header, items, verdicts, MOADIM, BY_ID)
        self.assertEqual((bad, missing, extra), ([], [4], ['5']))
        self.assertEqual(stats, {'t': 1, 'm': 2, 'null': 0, 'bounced': 1, 'new': 1})


class Merge(unittest.TestCase):
    def header(self):
        return {'moed': 'pesach', 'kin': [], 'th': 'h1',
                'topics': common.header_topics('pesach', TOPICS, KIN)}

    def test_opus_wins_and_existing_is_kept(self):
        cache = {}
        v1 = {'m': 'pesach', 't': 'pes-a', 's': None, 'main': 1, 'conf': 2, 'k': 'din', 'new': ''}
        v2 = dict(v1, t='ep-a')
        merge.merge(cache, [('pesach-000', self.header(), {'7': v1}, 'sonnet')], MOADIM, BY_ID)
        self.assertEqual(cache['7']['t'], 'pes-a')
        merge.merge(cache, [('pesach-000', self.header(), {'7': v2}, 'sonnet')], MOADIM, BY_ID)
        self.assertEqual(cache['7']['t'], 'pes-a')                      # קיים לא נדרס
        merge.merge(cache, [('pesach-000', self.header(), {'7': v2}, 'opus')], MOADIM, BY_ID)
        self.assertEqual((cache['7']['t'], cache['7']['by']), ('ep-a', 'opus'))
        merge.merge(cache, [('pesach-000', self.header(), {'7': v1}, 'sonnet')], MOADIM, BY_ID)
        self.assertEqual(cache['7']['by'], 'opus')                      # sonnet לא דורס opus
        self.assertEqual((cache['7']['th'], cache['7']['hm'], cache['7']['v']),
                         ('h1', 'pesach', common.PROMPT_VERSION))

    def test_round_two_replaces_a_bounced_verdict(self):
        cache = {}
        bounced = {'m': 'chanuka', 't': None, 's': None, 'main': 1, 'conf': 3, 'k': 'drush', 'new': ''}
        own = dict(bounced, t='chn-a')
        chn = {'moed': 'chanuka', 'kin': [], 'th': 'h2', 'topics': common.header_topics('chanuka', TOPICS, KIN)}
        merge.merge(cache, [('pesach-000', self.header(), {'7': bounced}, 'sonnet')], MOADIM, BY_ID, kin=KIN)
        self.assertTrue(common.bounced(cache['7'], KIN))
        merge.merge(cache, [('chanuka-000', chn, {'7': own}, 'sonnet')], MOADIM, BY_ID, kin=KIN)
        self.assertEqual((cache['7']['t'], cache['7']['hm']), ('chn-a', 'chanuka'))   # סבב שני גובר
        merge.merge(cache, [('pesach-000', self.header(), {'7': bounced}, 'sonnet')], MOADIM, BY_ID, kin=KIN)
        self.assertEqual(cache['7']['hm'], 'chanuka')                                # מוקפץ לא דורס

    def test_sonnet_never_replaces_opus(self):
        # 25.9.2026: סיווג מחדש ב---replace דרס 339 פסקי opus בפסקי sonnet
        cache = {}
        v1 = {'m': 'pesach', 't': 'pes-a', 's': None, 'main': 1, 'conf': 2, 'k': 'din', 'new': ''}
        merge.merge(cache, [('pesach-000', self.header(), {'7': v1}, 'opus')], MOADIM, BY_ID)
        merge.merge(cache, [('pesach-000', self.header(), {'7': dict(v1, t='ep-a')}, 'sonnet')],
                    MOADIM, BY_ID, replace=True)
        self.assertEqual((cache['7']['t'], cache['7']['by']), ('pes-a', 'opus'))
        merge.merge(cache, [('pesach-000', self.header(), {'7': dict(v1, t='ep-a')}, 'opus')],
                    MOADIM, BY_ID, replace=True)
        self.assertEqual((cache['7']['t'], cache['7']['by']), ('ep-a', 'opus'))   # opus כן דורס opus

    def test_report_verdict_is_never_overwritten(self):
        # דיווח 22.11.2026: ילקוט מעם לועז פרק ט (קרבן התמיד) אינו הגדה; סבב סיווג לא מחזיר אותו
        cache = {'7': {'m': None, 't': None, 'conf': 3, 'by': 'report', 'v': 0}}
        v1 = {'m': 'pesach', 't': 'pes-a', 's': None, 'main': 1, 'conf': 3, 'k': 'din', 'new': ''}
        for by in ('sonnet', 'opus'):
            merge.merge(cache, [('pesach-000', self.header(), {'7': v1}, by)], MOADIM, BY_ID, replace=True)
            self.assertEqual((cache['7']['m'], cache['7']['by']), (None, 'report'))

    def test_line_pin_survives_a_new_verdict(self):
        # ln נכתב ביד (דיווח 18.10.2026, פרי עץ חיים פרק ח); סיווג מחדש לא מוחק אותו
        cache = {'7': {'m': 'pesach', 't': 'pes-a', 'by': 'opus', 'v': 0, 'ln': {'pes-a': 42}}}
        v1 = {'m': 'pesach', 't': 'pes-a', 's': None, 'main': 1, 'conf': 3, 'k': 'din', 'new': ''}
        merge.merge(cache, [('pesach-000', self.header(), {'7': v1}, 'opus')], MOADIM, BY_ID)
        self.assertEqual((cache['7']['conf'], cache['7']['ln']), (3, {'pes-a': 42}))

    def test_round_two_sonnet_keeps_a_bounced_opus(self):
        cache = {}
        bounced = {'m': 'chanuka', 't': None, 's': None, 'main': 1, 'conf': 3, 'k': 'drush', 'new': ''}
        chn = {'moed': 'chanuka', 'kin': [], 'th': 'h2', 'topics': common.header_topics('chanuka', TOPICS, KIN)}
        merge.merge(cache, [('pesach-000', self.header(), {'7': bounced}, 'opus')], MOADIM, BY_ID, kin=KIN)
        merge.merge(cache, [('chanuka-000', chn, {'7': dict(bounced, t='chn-a')}, 'sonnet')],
                    MOADIM, BY_ID, kin=KIN)
        self.assertEqual((cache['7']['by'], cache['7']['hm']), ('opus', 'pesach'))

    def test_round_two_opus_resolves_a_bounced_opus(self):
        """מוקפץ של opus נפתר רק בסבב שני ב-opus (4.10.2026: 204 נשארו תקועים)."""
        cache = {}
        bounced = {'m': 'chanuka', 't': None, 's': None, 'main': 1, 'conf': 3, 'k': 'drush', 'new': ''}
        chn = {'moed': 'chanuka', 'kin': [], 'th': 'h2', 'topics': common.header_topics('chanuka', TOPICS, KIN)}
        merge.merge(cache, [('pesach-000', self.header(), {'7': bounced}, 'opus')], MOADIM, BY_ID, kin=KIN)
        merge.merge(cache, [('chanuka-000', chn, {'7': dict(bounced, t='chn-a')}, 'opus')],
                    MOADIM, BY_ID, kin=KIN)
        self.assertEqual((cache['7']['t'], cache['7']['hm']), ('chn-a', 'chanuka'))
        self.assertFalse(common.bounced(cache['7'], KIN))

    def test_invalid_is_dropped(self):
        cache = {}
        bad = {'m': 'pesach', 't': 'chn-a', 's': None, 'main': 1, 'conf': 2, 'k': 'din', 'new': ''}
        self.assertEqual(merge.merge(cache, [('pesach-000', self.header(), {'7': bad}, 'sonnet')],
                                     MOADIM, BY_ID), (0, 0, 1))
        self.assertEqual(cache, {})


class Stale(unittest.TestCase):
    """פסק שנבנה על ספירה מנופחת (המילון תוקן) מתיישן; פסק מהטקסט לא."""
    def unit(self, toc, counts, head=None):
        return {'toc': toc, 'counts': counts, 'head_counts': head or {}, 'path_counts': {}}

    def test_seen_counts_that_vanished_are_stale(self):
        cache = {'1': {'m': 'purim'}, '2': {'m': 'pesach'}, '3': {'m': 'purim'}, '4': {'m': None},
                 '5': {'m': 'purim'}}
        seen = {1: {'purim': 6}, 2: {'pesach': 3}, 3: {'purim': 4}, 4: {'purim': 9}, 5: {'purim': 2}}
        units = {1: self.unit(1, {'sukkot': 4}),                 # ראה פורים, היום אין → מיושן
                 2: self.unit(2, {'erev-pesach': 3}),            # המשפחה נספרת → תקף
                 3: self.unit(3, {'sukkot': 2}, {'purim': 1}),   # המועד בכותרת → תקף
                 4: self.unit(4, {'sukkot': 9}),                 # בלי מועד → לא נבדק
                 5: self.unit(5, {})}                            # ראה פורים, היום כלום → מיושן
        self.assertEqual(stale.stale(cache, units, KIN, seen), [1, 5])

    def test_verdict_made_without_counts_is_not_stale(self):
        cache = {'5': {'m': 'chanuka', 't': 'chn-a'}, '6': {'m': 'chanuka'}}
        seen = {5: {}, 6: {'chanuka': 3}}
        units = {5: self.unit(5, {})}                            # הגרף הביא, נפסק מהטקסט
        self.assertEqual(stale.stale(cache, units, KIN, seen), [6])  # 6 ירד מהסריקה → מיושן

    def test_scan_units_shape(self):
        scan = {'books': [{'sections': [{'id': 9, 'hits': {'purim': 2}, 'headHits': {},
                                         'pathHits': {'purim': 1}}]}]}
        self.assertEqual(stale.scan_units(scan),
                         {9: {'counts': {'purim': 2}, 'head_counts': {}, 'path_counts': {'purim': 1}}})

if __name__ == '__main__':
    unittest.main()
