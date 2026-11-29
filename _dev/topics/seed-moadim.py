# -*- coding: utf-8 -*-
"""
זורע את טיוטת עץ העניינים של המועדים ל-moadim.json.

הקובץ moadim.json הוא מקור האמת ונערך ביד; הסקריפט הזה רק מוסיף עניינים
שמזהיהם עדיין אינם בו, ולעולם אינו דורס עניין קיים. אחרי הזריעה הוא מאמת
שכל עוגן נפתר לשורות בספרייה.

    python _dev/topics/seed-moadim.py
"""

import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from topicgraph import library, ontology  # noqa: E402

PATH = os.path.join(HERE, 'moadim.json')
DB = library.DB
SA = 'שולחן ערוך, אורח חיים'


def sa(a, b=None):
    return {'book': SA, 'from': 'סימן ' + a, 'to': 'סימן ' + (b or a)}


def gm(book, a, b=None):
    return {'book': book, 'from': 'דף ' + a, 'to': 'דף ' + (b or a)}


def bk(book, a=None, b=None):
    d = {'book': book}
    if a:
        d['from'], d['to'] = a, b or a
    return d


SEED = [
    # ראש חודש
    ('rc-melacha', 'מלאכה, תענית והספד בראש חודש', 'rosh-chodesh', 'halachot', [sa('תיז', 'תיח'), sa('תכ')]),
    ('rc-seuda', 'סעודת ראש חודש', 'rosh-chodesh', 'halachot', [sa('תיט')]),
    ('rc-tefila', 'יעלה ויבוא והלל בראש חודש', 'rosh-chodesh', 'tefilot', [sa('תכא', 'תכב'), sa('תכד')]),
    ('rc-kria', 'קריאת התורה ומוסף; ראש חודש שחל בשבת', 'rosh-chodesh', 'tefilot', [sa('תכג'), sa('תכה')]),
    ('rc-levana', 'ברכת הלבנה', 'rosh-chodesh', 'inyana', [sa('תכו')]),
    ('rc-kviut', 'קביעות החודשים והמועדים', 'rosh-chodesh', 'inyana', [sa('תכז', 'תכח')]),
    # ניסן וערב פסח
    ('nis-shoalin', 'שואלין ודורשין שלושים יום; קמחא דפסחא', 'chodesh-nisan', 'hachana', [sa('תכט')]),
    ('nis-hagadol', 'שבת הגדול', 'chodesh-nisan', 'nisan', [sa('תל')]),
    ('nis-bedika-zman', 'זמן בדיקת חמץ וברכתה', 'chodesh-nisan', 'bedika', [sa('תלא', 'תלב')]),
    ('nis-bedika-makom', 'המקומות שצריכים בדיקה', 'chodesh-nisan', 'bedika', [sa('תלג')]),
    ('nis-bitul', 'ביטול חמץ, ומה עושים אחר הבדיקה', 'chodesh-nisan', 'bedika', [sa('תלד', 'תלה')]),
    ('nis-mefaresh', 'המפרש בים, המשכיר בית, עכבר וספקות בבדיקה', 'chodesh-nisan', 'bedika', [sa('תלו', 'תלט')]),
    ('nis-nochri', 'חמץ של נכרי, פיקדון ומשכון', 'chodesh-nisan', 'mechira', [sa('תמ', 'תמא')]),
    ('nis-taarovet', 'תערובת חמץ', 'chodesh-nisan', 'hachana', [sa('תמב'), sa('תמז')]),
    ('nis-biur', 'ביעור חמץ: זמנו ואופן הביעור', 'chodesh-nisan', 'bedika', [sa('תמג'), sa('תמה', 'תמו')]),
    ('nis-mechira', 'מכירת חמץ; חמץ שעבר עליו הפסח', 'chodesh-nisan', 'mechira', [sa('תמח', 'תנ')]),
    ('nis-hagala', 'הגעלת כלים והכשרתם', 'chodesh-nisan', 'hachana', [sa('תנא', 'תנב')]),
    ('ep-shabbat', 'ערב פסח שחל בשבת', 'erev-pesach', 'halachot', [sa('תמד')]),
    ('ep-melacha', 'מלאכה בערב פסח', 'erev-pesach', 'halachot', [sa('תסח')]),
    ('ep-bechorot', 'תענית בכורות', 'erev-pesach', 'bechorot', [sa('תע')]),
    ('ep-achila', 'אכילת מצה וסעודה בערב פסח', 'erev-pesach', 'hachanot', [sa('תסט'), sa('תעא')]),
    # פסח
    ('pes-chitim', 'חיטים למצה, שמירה וקטניות', 'pesach', 'matza', [sa('תנג'), sa('תסז')]),
    ('pes-matza-kshera', 'במה יוצאים ידי מצה', 'pesach', 'matza', [sa('תנד')]),
    ('pes-lisha', 'לישת המצה ואפייתה; מים שלנו', 'pesach', 'matza', [sa('תנה', 'תסא')]),
    ('pes-mei-perot', 'מי פירות, חליטה ושאר חשש חימוץ', 'pesach', 'matza', [sa('תסב', 'תסו')]),
    ('pes-hesiba', 'הסיבה', 'pesach', 'leil-haseder', [sa('תעב')]),
    ('pes-kosot', 'ארבע כוסות', 'pesach', 'kosot', [sa('תעד'), sa('תעט', 'תפא'), sa('תפג')]),
    ('pes-seder', 'סדר הקערה, כרפס ומגיד', 'pesach', 'leil-haseder', [sa('תעג')]),
    ('pes-hagada', 'סיפור יציאת מצרים וההגדה', 'pesach', 'hagada', [gm('פסחים', 'קטו:', 'קיח.')]),
    ('pes-matza-maror', 'מוציא מצה, מרור וכורך; שיעור כזית', 'pesach', 'matza', [sa('תעה'), sa('תפה', 'תפו')]),
    ('pes-afikoman', 'צלי בליל פסח ואפיקומן', 'pesach', 'leil-haseder', [sa('תעו', 'תעח')]),
    ('pes-ein-lo', 'מי שאין לו מצה שמורה או יין', 'pesach', 'leil-haseder', [sa('תפב'), sa('תפד')]),
    ('pes-tefila', 'תפילות הפסח והלל', 'pesach', 'chol', [sa('תפז', 'תפח'), sa('תצ', 'תצא')]),
    ('sp-shira', 'שביעי של פסח וקריעת ים סוף', 'shviei-pesach', 'kriyat', [gm('סוטה', 'לו:', 'לז.')]),
    ('ps-din', 'פסח שני', 'pesach-sheni', 'halachot', [gm('פסחים', 'צב:', 'צו:')]),
    # ספירה ושבועות
    ('sf-mitzva', 'ספירת העומר: המצווה, הברכה והזמן', 'sfirat-haomer', 'halachot', [sa('תפט')]),
    ('sf-avelut', 'מנהגי אבלות בימי הספירה; ל"ג בעומר', 'sfirat-haomer', 'aveilut', [sa('תצג')]),
    ('sh-seder', 'סדר חג השבועות ומנהגיו', 'shavuot', 'halachot', [sa('תצד')]),
    ('sh-matan-tora', 'מתן תורה', 'shavuot', 'matan-tora', [gm('שבת', 'פו:', 'פט:')]),
    # חול המועד ויום טוב
    ('chm-issur', 'איסור מלאכה בחול המועד וגדרו', 'chol-hamoed', 'melacha', [sa('תקל'), sa('תקלג')]),
    ('chm-giluach', 'גילוח, ציפורניים וכיבוס במועד', 'chol-hamoed', 'melacha', [sa('תקלא', 'תקלב'), sa('תקלד')]),
    ('chm-davar-haaved', 'דבר האבד וסחורה במועד', 'chol-hamoed', 'melacha', [sa('תקלז', 'תקלט')]),
    ('chm-binyan', 'בנייה, תיקון כלים ומלאכת אומן', 'chol-hamoed', 'melacha', [sa('תקמ', 'תקמא')]),
    ('chm-poel', 'שכר פעולה, מלאכה על ידי נכרי וצורכי רבים', 'chol-hamoed', 'melacha', [sa('תקמב', 'תקמד')]),
    ('chm-ktiva', 'כתיבה במועד', 'chol-hamoed', 'melacha', [sa('תקמה')]),
    ('chm-nisuin', 'אירוסין ונישואין במועד', 'chol-hamoed', 'simcha', [sa('תקמו')]),
    ('chm-avelut', 'הספד ואבלות במועד', 'chol-hamoed', 'simcha', [sa('תקמז', 'תקמח')]),
    ('chm-simcha', 'שמחת יום טוב', 'chol-hamoed', 'simcha', [sa('תקכט')]),
    ('chm-eruv', 'עירוב תבשילין', 'chol-hamoed', 'melacha', [sa('תקכז')]),
    # צומות, בין המצרים, תשעה באב
    ('tz-chiyuv', 'חיוב ארבעת הצומות ודיניהם', 'arba-tzomot', 'halachot', [sa('תקמט', 'תקנ')]),
    ('tz-tefila', 'תפילת תענית ציבור: עננו וקריאת התורה', 'arba-tzomot', 'halachot', [sa('תקסו')]),
    ('tz-inyan', 'הצומות לעתיד לבוא: "יהיו לששון ולשמחה"', 'arba-tzomot', 'inyana', [gm('ראש השנה', 'יח.', 'יח:')]),
    ('bm-av', 'משנכנס אב; תשעת הימים ושבוע שחל בו', 'bein-hametzarim', 'tisha-hayamim', [sa('תקנא')]),
    ('bm-zecher', 'זכר לחורבן; הרואה ערי יהודה בחורבנן', 'bein-hametzarim', 'inyana', [sa('תקס', 'תקסא')]),
    ('tb-erev', 'ערב תשעה באב וסעודה מפסקת', 'tisha-bav', 'erev', [sa('תקנב', 'תקנג')]),
    ('tb-inuyim', 'העינויים ולימוד תורה בתשעה באב', 'tisha-bav', 'halachot', [sa('תקנד')]),
    ('tb-tefilin', 'תפילין, ציצית וישיבה על הקרקע', 'tisha-bav', 'halachot', [sa('תקנה')]),
    ('tb-motzash', 'תשעה באב שחל במוצאי שבת; עשירי באב', 'tisha-bav', 'halachot', [sa('תקנו'), sa('תקנח')]),
    ('tb-tefila', 'נחם, קינות ואיכה', 'tisha-bav', 'kinot', [sa('תקנז'), sa('תקנט')]),
    ('tb-churban', 'אגדות החורבן', 'tisha-bav', 'churban', [gm('גיטין', 'נה:', 'נח.')]),
    ('tuav-inyan', 'חמישה עשר באב', 'tu-bav', 'inyana', [gm('תענית', 'ל:', 'לא.')]),
    # אלול, ראש השנה, עשרת ימי תשובה
    ('el-slichot', 'סליחות וימי התחנונים; ערב ראש השנה', 'chodesh-elul', 'slichot', [sa('תקפא')]),
    ('rh-din', 'יום הדין: שלושה ספרים נפתחים', 'rosh-hashana', 'din', [gm('ראש השנה', 'טז.', 'יח.')]),
    ('rh-tefila', 'תפילות ראש השנה והמלך הקדוש', 'rosh-hashana', 'tefilot', [sa('תקפב'), sa('תקפד')]),
    ('rh-simanim', 'סימנים בליל ראש השנה; תענית ושינה', 'rosh-hashana', 'seudot', [sa('תקפג'), sa('תקצז')]),
    ('rh-shofar-bracha', 'ברכת השופר והתוקע', 'rosh-hashana', 'shofar', [sa('תקפה')]),
    ('rh-shofar-kasher', 'השופר הכשר ופסוליו', 'rosh-hashana', 'shofar', [sa('תקפו')]),
    ('rh-shofar-shmia', 'שמיעת קול שופר: התוקע לבור, הכוונה והזמן', 'rosh-hashana', 'shofar', [sa('תקפז', 'תקפח')]),
    ('rh-shofar-chayav', 'החייבים בתקיעת שופר', 'rosh-hashana', 'shofar', [sa('תקפט')]),
    ('rh-tekiot', 'סדר התקיעות ושיעורן', 'rosh-hashana', 'shofar', [sa('תקצ'), sa('תקצו')]),
    ('rh-musaf', 'מלכיות, זכרונות ושופרות; תקיעות על סדר הברכות', 'rosh-hashana', 'tefilot', [sa('תקצא', 'תקצה')]),
    ('rh-sheni', 'יום שני של ראש השנה', 'rosh-hashana', 'tefilot', [sa('תקצח', 'תרא')]),
    ('ayt-seder', 'סדר עשרת ימי תשובה', 'aseret-yemei-teshuva', 'halachot', [sa('תרב', 'תרג')]),
    ('ayt-teshuva', 'התשובה ודרכיה', 'aseret-yemei-teshuva', 'teshuva', [bk('משנה תורה, הלכות תשובה', 'פרק א', 'פרק ד')]),
    # יום כיפור
    ('yk-erev-achila', 'אכילה בערב יום כיפור וכפרות', 'yom-kippur', 'erev', [sa('תרד', 'תרה')]),
    ('yk-piyus', 'פיוס חברו, טבילה, וידוי ומלקות', 'yom-kippur', 'erev', [sa('תרו', 'תרז')]),
    ('yk-mafseket', 'סעודה מפסקת, תוספת יום כיפור והדלקת נרות', 'yom-kippur', 'erev', [sa('תרח', 'תרי')]),
    ('yk-achila', 'איסור אכילה ושתייה ושיעורו', 'yom-kippur', 'halachot', [sa('תריא', 'תריב')]),
    ('yk-rechitza', 'רחיצה, סיכה, נעילת הסנדל ותשמיש', 'yom-kippur', 'halachot', [sa('תריג', 'תרטו')]),
    ('yk-ktanim', 'קטנים, עוברה, מניקה וחולה', 'yom-kippur', 'halachot', [sa('תרטז', 'תריח')]),
    ('yk-tefilot', 'סדר התפילות: כל נדרי, שחרית, מוסף ומנחה', 'yom-kippur', 'tefilot', [sa('תריט', 'תרכב')]),
    ('yk-avoda', 'סדר עבודת כהן גדול', 'yom-kippur', 'avoda', [bk('משנה תורה, הלכות עבודת יום הכפורים')]),
    ('yk-neila', 'נעילה ומוצאי יום כיפור', 'yom-kippur', 'neila', [sa('תרכג', 'תרכד')]),
    ('yk-kapara', 'כפרת יום הכיפורים וחילוקי כפרה', 'yom-kippur', 'teshuva', [gm('יומא', 'פה:', 'פז:')]),
    # חנוכה
    ('ch-yamim', 'ימי חנוכה: הספד, תענית, מלאכה וסעודות', 'chanuka', 'minhagim', [sa('תרע')]),
    ('ch-nes', 'נס חנוכה: "מאי חנוכה"', 'chanuka', 'inyana', [gm('שבת', 'כא:')]),
    ('ch-seder', 'מספר הנרות, מהדרין ומקום ההנחה', 'chanuka', 'nerot', [sa('תרעא')]),
    ('ch-zman', 'זמן ההדלקה', 'chanuka', 'zmanim', [sa('תרעב')]),
    ('ch-shmanim', 'שמנים ופתילות; כבתה אין זקוק לה; איסור שימוש לאורה', 'chanuka', 'nerot', [sa('תרעג')]),
    ('ch-miner', 'מדליקין מנר לנר', 'chanuka', 'nerot', [sa('תרעד')]),
    ('ch-hadlaka', 'הדלקה עושה מצווה; מי מדליק', 'chanuka', 'nerot', [sa('תרעה')]),
    ('ch-brachot', 'ברכות ההדלקה', 'chanuka', 'nerot', [sa('תרעו')]),
    ('ch-achsenai', 'אכסנאי', 'chanuka', 'zmanim', [sa('תרעז')]),
    ('ch-shabbat', 'נר חנוכה ונר שבת; ערב שבת ומוצאי שבת', 'chanuka', 'zmanim', [sa('תרעח', 'תרפא')]),
    ('ch-hallel', 'על הניסים, הלל וקריאת התורה', 'chanuka', 'hallel', [sa('תרפב', 'תרפד')]),
    # אדר ושבט
    ('ap-seder', 'סדר ארבע פרשיות', 'arba-parshiyot', 'halachot', [sa('תרפה')]),
    ('te-din', 'תענית אסתר', 'taanit-esther', 'halachot', [sa('תרפו')]),
    ('pu-chiyuv', 'חיוב קריאת המגילה וזמנה', 'purim', 'megila', [sa('תרפז')]),
    ('pu-mukafin', 'כרכים המוקפים חומה; פורים משולש', 'purim', 'megila', [sa('תרפח')]),
    ('pu-chayavim', 'החייבים במגילה: נשים וקטנים', 'purim', 'megila', [sa('תרפט')]),
    ('pu-kria', 'דיני הקריאה: למפרע, בעל פה, בכל לשון', 'purim', 'megila', [sa('תרצ')]),
    ('pu-ktiva', 'כתיבת המגילה', 'purim', 'megila', [sa('תרצא')]),
    ('pu-brachot', 'ברכות המגילה ותפילות היום', 'purim', 'megila', [sa('תרצב', 'תרצג')]),
    ('pu-matanot', 'מתנות לאביונים', 'purim', 'mitzvot', [sa('תרצד')]),
    ('pu-seuda', 'סעודת פורים ומשלוח מנות', 'purim', 'seuda', [sa('תרצה')]),
    ('pu-yom', 'הספד, תענית ומלאכה בפורים; אדר ראשון', 'purim', 'minhagim', [sa('תרצו', 'תרצז')]),
    ('pu-agada', 'דרשות המגילה', 'purim', 'megilat', [gm('מגילה', 'י:', 'יז.')]),
    ('tubi-ilanot', 'ראש השנה לאילנות', 'tu-bishvat', 'inyana', [gm('ראש השנה', 'יד.', 'טו:')]),
    # קבוצות שהיו ריקות (2026-09-22). עוגן משותף לכמה מועדים (הצומות) תקין:
    # שער המועד מפריד ביניהם לפי האזכור. לא לעגן בדף גמרא שעניין קיים כבר
    # מגיע אליו דרך גשר: עוגן ישיר (1.0) גונב ממנו את השורות ב-assign()
    # (כך נפסלו סוגיית נר חנוכה, מגילה ב ו-כט, מנחות סה ושבת פו).
    ('rh-slichot', 'סליחות וההכנה לראש השנה', 'rosh-hashana', 'elul-hachana', [sa('תקפא')]),
    ('st-inyana', 'חמשה דברים שאירעו בשבעה עשר בתמוז', 'shiva-asar-btamuz', 'inyana', [gm('תענית', 'כו.', 'כח:')]),
    ('chm-tefilin', 'תפילין בחול המועד', 'chol-hamoed', 'tefilot', [sa('לא')]),
    ('sa-geshem', 'משיב הרוח ותפילת גשם', 'shmini-atzeret', 'geshem', [sa('קיד')]),
    ('tubi-brachot', 'ברכות הפירות וקדימה בברכות', 'tu-bishvat', 'brachot', [sa('רב', 'רו'), sa('ריא')]),
    # סימן קלא כולו הוא נפילת אפים; ט"ו בשבט רק בסעיף ו.
    ('tubi-minhag', 'תחנון ומנהגי היום', 'tu-bishvat', 'minhagim', [dict(sa('קלא'), seif='ו', nidon='ימים שאין נופלים בהם על פניהם, ובהם חמשה עשר בשבט')]),
    ('pe-hachana', 'שואלין ודורשין שלושים יום', 'pesach', 'hachana', [gm('פסחים', 'ו.', 'ו:')]),
    ('pe-shviei', 'קריעת ים סוף ושירת הים', 'pesach', 'shviei', [gm('סוטה', 'ל:', 'לא.')]),
    ('ps-inyana', 'הטמאים ששאלו למה נגרע', 'pesach-sheni', 'inyana', [gm('סוכה', 'כה.', 'כה:')]),
    ('lb-rashbi', 'רבי שמעון בר יוחאי', 'lag-baomer', 'rashbi', [gm('שבת', 'לג:', 'לד.')]),
    ('sh-rut', 'מגילת רות', 'shavuot', 'megilat', [bk('רות')]),
    ('el-teshuva', 'עבודת התשובה בחודש אלול', 'chodesh-elul', 'teshuva', [bk('משנה תורה, הלכות תשובה', 'פרק ז'), bk('פרקי דרבי אליעזר', 'פרק מו'),
                                                                                 bk('בני יששכר', 'אלול')]),
]


def main():
    data = json.load(io.open(PATH, encoding='utf-8'))
    have = {t['id'] for t in data['topics']}
    added = 0
    for tid, name, moed, group, anchors in SEED:
        if tid not in have:
            data['topics'].append({'id': tid, 'name': name, 'moed': moed,
                                   'group': group, 'anchors': anchors})
            added += 1
    json.dump(data, io.open(PATH, 'w', encoding='utf-8', newline='\n'),
              ensure_ascii=False, indent=1)
    print('נוספו %d עניינים; סה"כ %d' % (added, len(data['topics'])))

    con = library.connect(DB)
    bad = 0
    for t in data['topics']:
        try:
            n = len(ontology.anchor_lines(con, t))
        except ontology.AnchorError as e:
            print('  ✗ %s: %s' % (t['id'], e))
            bad += 1
            continue
        if n == 0 or n > 400:
            print('  ? %s: %d שורות עוגן' % (t['id'], n))
    print('עוגנים שלא נפתרו: %d' % bad)


if __name__ == '__main__':
    main()
