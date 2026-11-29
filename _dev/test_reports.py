# -*- coding: utf-8 -*-
"""דיווחי משתמשים על מקורות בקטלוג: מה שתוקן לא חוזר בסבב סריקה הבא.

כל דיווח שתוקן נרשם כאן כבדיקה על הקטלוג הבנוי (moadei-yisrael/js/catalog-topics.js):
מקור שאינו בעניין — אסור שיופיע תחתיו; מקור נכון שנפתח במקום הלא נכון — חייב
להיפתח בשורה שתוקנה.
"""

import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG = os.path.join(ROOT, 'moadei-yisrael', 'js', 'catalog-topics.js')

# (עניין, ספר, מיקום) — מקורות שדווחו כלא עוסקים בעניין.
NOT_IN_TOPIC = [
    # 5.10.2026, 0.15.5: תענית יחיד אינה "גדולת יום הגשמים" (תוקן ב-0.15.7, עוגן לפי שורות דף).
    ('sg-gdula', 'טור', 'סימן תקעא'),
    # 6.10.2026, 0.15.6: הגהה שכולה הפניה לסנהדרין מב. (נפסלה באימות, 0.16.0).
    ('rc-levana', 'הגהות הגרי״ב על מסכת סופרים', 'הלכה א'),
    # 18.10.2026, 0.16.2: דרוש על שמיני עצרת (למה אין לעצרת של חג ריחוק חמישים יום)
    # שהגרף קשר ל"זמן שאלת טל ומטר"; הספר לא נסרק, ולכן לא סווג. פסק: שמיני עצרת.
    ('sg-zman', 'דרשות תלמיד הראש', 'דרש ליום שמיני עצרת'),
    # 15.11.2026, 0.17.3 (תוקן ב-0.17.8): תפארת שלמה, חנוכה (שורה 1323) — "מאי חנוכה",
    # קושיית הב"י על שמונה ימים והנס בפך שבחותמו של כהן גדול: דיון בנס עצמו, לא דרוש
    # כללי על היום. פסק אימות (by: report) מעביר אותו ל"נס חנוכה: מאי חנוכה".
    ('chanuka-mahut', 'תפארת שלמה', 'חנוכה'),
    # 22.11.2026, 0.17.6 (נבדק ב-0.17.9): שו"ת הרשב"א ד:רו — מאימתי מברכין ברכת אירוסין,
    # קודם הקידושין או אחריהם; אין בו חנוכה. היה תחת "ברכות ההדלקה" ב-0.17.7 ונשר
    # בסבב 0.17.8 (הגרף כבר לא מביא אותו); הבדיקה שומרת שלא יחזור.
    ('ch-brachot', 'שו"ת הרשב"א חלק ד', 'תשובה רו'),
]
# (עניין, ספר, מיקום, שורה) — מקור נכון שנפתח בראש סעיף ארוך במקום בשורה שעוסקת בעניין.
OPENS_AT = [
    # 6.10.2026, 0.15.6: סמ"ג עשה כז פותח בברכת המזון; ברכת הלבנה בסופו (0.16.1).
    ('rc-levana', 'ספר מצוות גדול', 'מצות עשה כז', 1512),
    # 18.10.2026, 0.16.2: ספר קושיות (ספר שלם בלי סעיפים) נפתח בדף השער, בקושיה על
    # סוכה; הקושיה על זמן שאלת טל ומטר בשורה 99 (יחידה ענקית שומרת את שורתה).
    ('sg-zman', 'ספר קושיות', 'ספר קושיות', 99),
    # 18.10.2026, 0.16.2 (0.16.5): פרי עץ חיים פרק ח (שער שמיני עצרת) תחת "משיב הרוח ותפילת
    # גשם" נפתח בהקפות עם נידון על הקפות; טעם "משיב הרוח" בשמיני עצרת בשורות 4229–4231.
    # הפסק נועץ את העניין לשורה 4229 (ln); תחת "סדר היום" נשאר בראש הפרק, בהקפות.
    ('sa-geshem', 'פרי עץ חיים', 'פרק ח', 4229),
    ('sa-seder', 'פרי עץ חיים', 'פרק ח', 4227),
    # 22.11.2026, 0.17.7 (0.17.9): מאורי אש, ויגש - אור חדש, תחת "שמנים ופתילות" נפתח
    # בדין "נכסי לבני" (ב"ב קמג:) עם נידון עליו; הלכות חנוכה (שמן שריפה, שבת כג:)
    # מתחילות בשורה 212. הפסק נועץ את העניין לשורה 212 (ln) עם נידון משלה.
    ('ch-shmanim', 'מאורי אש', 'על פרשת ויגש - אור חדש', 212),
]

# (מזהה, מועד, קבוצה, סוג) — מקור ידני (catalog-sources.js) שדווח כלא שייך לסוג התוכן.
NOT_IN_TYPE = [
    # 22.11.2026, 0.17.6 (0.17.9): שו"ע או"ח תרעו (סדר הברכה וההדלקה) הוא הלכה בלבד;
    # "הנרות הללו" נזכר בו כדין, לא כנוסח תפילה. הוסר מ"תפילה ופיוט", נשאר ב"הלכה".
    ('chan-sa-676', 'chanuka', 'nerot', 'tefila'),
]
SOURCES = os.path.join(ROOT, 'moadei-yisrael', 'js', 'catalog-sources.js')

# (עניין, ספר, מיקום, שורה, מילה שבנידון, מילה שאסור שתהיה בו) — מקור נכון שהנידון שלו
# תיאר שורה אחרת בסעיף.
NIDON = [
    # 26.11.2026, 0.17.3 (0.17.10): יומא ע. תחת "על הניסים, הלל וקריאת התורה" נפתח בשורה
    # 1865 (ר"ח טבת בשבת: שלושה ספרי תורה, אחד לחנוכה) — נכון; אבל הנידון של הדף
    # ("גלילת ספר תורה בציבור ביום הכיפורים") תיאר את שורה 1863. נידון ידני 2582@1865.
    ('ch-hallel', 'יומא', 'דף ע.', 1865, 'טבת', 'הכיפורים'),
]


def load():
    s = open(CATALOG, encoding='utf-8').read()
    books = json.loads(re.search(r'var B = (\[.*?\]);', s).group(1))
    rows = {}
    for topic, v in re.findall(r'"([\w-]+)": (\[\[.*?\]\]),?\n', s):
        rows[topic] = [(books[r[0]].strip(), r[2], r[1], r[7] if len(r) > 7 else '')
                       for r in json.loads(v)]
    return rows


class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = load()

    def test_reported_sources_stay_out(self):
        for topic, book, ref in NOT_IN_TOPIC:
            got = [r for r in self.rows.get(topic, []) if r[0] == book and r[1] == ref]
            self.assertEqual(got, [], '%s · %s חזר אל %s' % (book, ref, topic))

    def test_reported_sources_open_at_their_line(self):
        for topic, book, ref, line in OPENS_AT:
            got = [r[2] for r in self.rows.get(topic, []) if r[0] == book and r[1] == ref]
            self.assertEqual(got, [line], '%s · %s תחת %s' % (book, ref, topic))

    def test_reported_nidon_describes_the_line(self):
        for topic, book, ref, line, has, hasnt in NIDON:
            got = [r[3] for r in self.rows.get(topic, [])
                   if r[0] == book and r[1] == ref and r[2] == line]
            self.assertEqual(len(got), 1, '%s · %s תחת %s' % (book, ref, topic))
            self.assertIn(has, got[0])
            self.assertNotIn(hasnt, got[0])


    def test_reported_manual_sources_stay_out_of_type(self):
        src = open(SOURCES, encoding='utf-8').read()
        for sid, moed, group, typ in NOT_IN_TYPE:
            m = re.search(r"\{ id: '%s',.*?\] \}" % re.escape(sid), src, re.S)
            self.assertIsNotNone(m, sid)
            link = "{ moed: '%s', group: '%s', type: '%s' }" % (moed, group, typ)
            self.assertNotIn(link, m.group(0), '%s חזר אל %s' % (sid, typ))


if __name__ == '__main__':
    unittest.main()
