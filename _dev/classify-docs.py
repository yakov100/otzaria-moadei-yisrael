# -*- coding: utf-8 -*-
"""
מסווג את מסמכי הגמ"ח למועדים, לפי שם הקובץ.

הוא קיים כקובץ ולא כפקודה חד־פעמית משום שהסיווג ייעשה שוב בכל פעם שהגמ"ח
יתעדכן, והמפה שלמטה היא הידע שנצבר — כל שורה בה תוקנה בגלל טעות אמיתית.

שתי מלכודות עבריות שעלו כאן, ושתיהן שקטות:

1. **מילה בתוך מילה.** ‏`פורים` נמצא בתוך `הכיפורים`, ולכן כל שלושה־עשר
   קבצי יום כיפור סווגו כפורים ו-yom-kippur יצא אפס. `רות` נמצא בתוך
   `מקורות`, `טהרות` ו`זכויות שמורות`, ולכן "שבועות" תפח ל-99 קבצים.

2. **אותיות השימוש.** ‏`בפורים` ו`לפורים` הם פורים, אבל `הכיפורים` אינו.
   ההבדל הוא שהאות שלפני ההתאמה היא אות שימוש (בכלמשוה) ולא אות שורש.

`matches()` אוכף את שתיהן: התאמה תקפה רק כשלפניה תחילת מחרוזת, תו שאינו
עברי, או אות שימוש. זה מה שהופך את `הכי|פורים` לפסול ואת `ל|פורים` לתקין.
הסדר ברשימה קובע — הספציפי לפני הכללי, ויום כיפור לפני פורים.
"""

import os
import sys
import json
import collections

HEB = set('אבגדהוזחטיכלמנסעפצקרשתךםןףץ')
PREFIX = set('בכלמשוה')          # אותיות שימוש שמותר שיבואו לפני המילה

# (מילה, מועד). הסדר קובע: הראשון שמתאים מנצח.
MAP = [
    # יום כיפור לפני פורים — ראה הערה 1 למעלה.
    ('יום הכיפורים', 'yom-kippur'), ('יום כיפור', 'yom-kippur'),
    ('יוהכ', 'yom-kippur'), ('יוה"כ', 'yom-kippur'), ('יוה_כ', 'yom-kippur'),
    ('כיפור', 'yom-kippur'), ('נעילה', 'yom-kippur'), ('חמישה עינויים', 'yom-kippur'),
    ('כפרות', 'yom-kippur'), ('כל נדרי', 'yom-kippur'),

    ('עשרת ימי תשובה', 'aseret-yemei-teshuva'), ('עשי_ת', 'aseret-yemei-teshuva'),
    ('שבת שובה', 'aseret-yemei-teshuva'),

    ('תענית אסתר', 'purim'), ('מגילת אסתר', 'purim'), ('מקרא מגילה', 'purim'),
    ('משלוח מנות', 'purim'), ('מתנות לאביונים', 'purim'), ('מחצית השקל', 'purim'),
    ('משתה', 'purim'), ('פורים', 'purim'),

    ('שלושת השבועות', 'bein-hametzarim'), ('בין המצרים', 'bein-hametzarim'),
    ('תשעת הימים', 'bein-hametzarim'), ('שבוע שחל בו', 'bein-hametzarim'),
    ('תשעה באב', 'tisha-bav'), ('ט_ב', 'tisha-bav'), ('מגילת איכה', 'tisha-bav'),
    ('שבעה עשר בתמוז', 'shiva-asar-btamuz'),

    ('ספירת העומר', 'sfirat-haomer'), ('ספיה_ע', 'sfirat-haomer'),
    ('ל_ג בעומר', 'lag-baomer'),
    ('מגילת רות', 'shavuot'), ('חג השבועות', 'shavuot'), ('מתן תורה', 'shavuot'),
    ('שבועות', 'shavuot'),

    ('ראש השנה', 'rosh-hashana'), ('תקיעת שופר', 'rosh-hashana'),
    ('שופר', 'rosh-hashana'), ('מלכיות', 'rosh-hashana'), ('תשליך', 'rosh-hashana'),
    ('סליחות', 'chodesh-elul'), ('אלול', 'chodesh-elul'),

    ('ארבעת המינים', 'sukkot'), ('ד מינים', 'sukkot'), ('אושפיזין', 'sukkot'),
    ('סוכות', 'sukkot'), ('סוכה', 'sukkot'), ('לולב', 'sukkot'), ('אתרוג', 'sukkot'),
    ('סכך', 'sukkot'), ('הדסים', 'sukkot'), ('ערבות', 'sukkot'),
    ('הושענא', 'hoshana-raba'), ('הושענות', 'hoshana-raba'),
    ('שמחת תורה', 'shmini-atzeret'), ('שמיני עצרת', 'shmini-atzeret'),
    ('הקפות', 'shmini-atzeret'), ('תפילת גשם', 'shmini-atzeret'),

    ('נר חנוכה', 'chanuka'), ('סופגניות', 'chanuka'), ('חנוכה', 'chanuka'),

    ('ליל הסדר', 'pesach'), ('ארבע כוסות', 'pesach'), ('קרבן פסח', 'pesach'),
    ('בדיקת חמץ', 'pesach'), ('ביעור חמץ', 'pesach'), ('מכירת חמץ', 'pesach'),
    ('חמץ', 'pesach'), ('מצה', 'pesach'), ('הגדה', 'pesach'), ('מרור', 'pesach'),
    ('פסח', 'pesach'),

    ('עירוב תבשילין', 'chol-hamoed'), ('חול המועד', 'chol-hamoed'),
    ('חוהמ', 'chol-hamoed'), ('חוה_מ', 'chol-hamoed'),
    ('שמחת יום טוב', 'chol-hamoed'), ('יום טוב', 'chol-hamoed'),
    ('יו_ט', 'chol-hamoed'),

    ('ראש חודש', 'rosh-chodesh'), ('ט_ו בשבט', 'tu-bishvat'),
    ('תענית', 'arba-tzomot'), ('צום', 'arba-tzomot'),
]

JUNK = ['זכויות שמורות', 'זכויות יוצרים', 'readme', 'תוכן עניינים', 'מפתח ענינים']


def matches(text, kw):
    """האם `kw` מופיע ב-`text` כמילה, ולא כרצף אותיות בתוך מילה אחרת."""
    start = 0
    while True:
        i = text.find(kw, start)
        if i < 0:
            return False
        before = text[i - 1] if i > 0 else ''
        if before == '' or before not in HEB or before in PREFIX:
            return True
        start = i + 1


def classify(stem):
    for kw, moed in MAP:
        if matches(stem, kw):
            return moed, kw
    return None, None


def main(root, out_path):
    sel = collections.defaultdict(list)
    unmatched = []
    for scope in ['כללי אייר תשפו', 'שו_ע אייר תשפו']:
        base = os.path.join(root, scope)
        for dp, dn, fn in os.walk(base):
            for x in fn:
                if x.startswith('~$'):
                    continue
                if not x.lower().endswith(('.pdf', '.docx', '.doc', '.rtf')):
                    continue
                stem = os.path.splitext(x)[0]
                if any(j in stem.lower() for j in JUNK):
                    continue
                p = os.path.join(dp, x)
                try:
                    size = os.path.getsize(p)
                except OSError:
                    continue
                if size == 0:
                    continue
                moed, kw = classify(stem)
                if moed:
                    sel[moed].append({'path': p, 'bytes': size,
                                      'title': stem, 'kw': kw,
                                      'folder': os.path.relpath(dp, base)})
                else:
                    unmatched.append(stem)
    json.dump({'selected': sel, 'unmatched': unmatched},
              open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    n = sum(len(v) for v in sel.values())
    sz = sum(f['bytes'] for v in sel.values() for f in v)
    print('נבחרו %d קבצים, %.1f MB   (לא סווגו: %d)' % (n, sz / 1e6, len(unmatched)))
    return sel


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
