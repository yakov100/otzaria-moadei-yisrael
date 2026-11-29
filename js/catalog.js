/* ---------------------------------------------------------------------------
   המאגר המרכזי — נתונים בלבד, ללא לוגיקה.

   הקובץ הזה הוא המאגר של התוסף, וזה מה שהמשתמש רואה מיד לאחר ההתקנה וגם
   כשאין אינטרנט. הוא מתעדכן רק יחד עם התוסף, דרך חנות התוספים; `revision`
   (תאריך) עולה בכל שינוי נתונים, וזה מה שמפעיל את הודעת "המאגר עודכן"
   אחרי עדכון של התוסף (`Store.hasUnseenUpdate`).

   שלוש רשימות ותו לא:
     types   — סוגי תוכן (הציר השני של הסיווג)
     moadim  — המועדים, כל אחד עם חלונות התאריכים שלו וקבוצות התוכן שלו
     sources — המקורות, וכל מקור נושא את הקשרים שלו ב-`links`

   `links` הוא מה שמאפשר לאותו מקור להופיע בכמה מקומות בלי שיישמר פעמיים:
   כל קשר הוא { moed, group, type }, ומקור אחד יכול להחזיק כמה קשרים.

   קונבנציות שחייבות להישמר, כי הקוד מסתמך עליהן:
   - `id` של מקור הוא מזהה יציב. שינוי שלו מנתק תוכן אישי שהתייחס אליו.
   - `bookId` הוא שם הספר כפי שהוא בספריית אוצריא. אם הספר לא מותקן אצל
     המשתמש, התוסף מסמן את המקור כלא זמין ולא מסתיר אותו.
   - `author` במסמך הוא מי שמסר את השיעור. נגזר מתיקיית הגמ״ח
     ב-_dev/tag-authors.py, ומוצג ראשון בשורת המידע.
   - `ref` הוא הפניה כמו שאדם כותב אותה ("סימן תעג", "דף לד", "לג:ה").
     אוצריא פותרת אותה בעצמה; אם היא לא נמצאת, הטקסט עובר לתיבת החיפוש.
--------------------------------------------------------------------------- */

'use strict';

window.CENTRAL_CATALOG = {
  schema: 1,
  revision: '2026-10-05',

  /* ------------------------------------------------------------ סוגי תוכן */
  types: [
    { id: 'halacha',   name: 'הלכה' },
    { id: 'sugyot',    name: 'סוגיות' },
    { id: 'minhagim',  name: 'מנהגים' },
    { id: 'machshava', name: 'מחשבה' },
    { id: 'chasidut',  name: 'חסידות' },
    { id: 'parshanut', name: 'פרשנות' },
    { id: 'drashot',   name: 'דרשות' },
    { id: 'tefila',    name: 'תפילה ופיוט' },
    { id: 'likutim',   name: 'ליקוטים' },
    { id: 'shiurim',   name: 'שיעורים' }
  ],

  /* --------------------------------------------------------------- חודשים */
  /* הסדר הוא סדר השנה מתשרי, כי זו הצורה שבה משתמש מחפש מועד ברשימה. */
  months: [
    { id: 'tishrei',  name: 'תשרי' },
    { id: 'cheshvan', name: 'חשוון' },
    { id: 'kislev',   name: 'כסלו' },
    { id: 'tevet',    name: 'טבת' },
    { id: 'shvat',    name: 'שבט' },
    { id: 'adar',     name: 'אדר' },
    { id: 'nisan',    name: 'ניסן' },
    { id: 'iyar',     name: 'אייר' },
    { id: 'sivan',    name: 'סיוון' },
    { id: 'tamuz',    name: 'תמוז' },
    { id: 'av',       name: 'אב' },
    { id: 'elul',     name: 'אלול' },
    { id: 'kol-hashana', name: 'כל השנה' }
  ],

  /* ---------------------------------------------------------------- מועדים
     `when` הוא רשימת חלונות תאריך עבריים, ולא חלון אחד, כדי שחנוכה תוכל
     לחצות מכסלו לטבת בלי מקרה מיוחד בקוד. `month` הוא שם החודש העברי כפי
     שאוצריא מחזירה אותו ב-calendar.getJewishDate.

     ככל שהחלון צר יותר כך המועד "ספציפי" יותר, וזיהוי המועד הנוכחי מעדיף
     את הצר — כדי שביום כיפור יוצג יום כיפור ולא עשרת ימי תשובה.
     `when: null` = מועד שאינו נקבע לפי תאריך (למשל "כל השנה").         */
  moadim: [
    /* ---------------------------------------------------------- תשרי */
    {
      id: 'rosh-hashana', name: 'ראש השנה', month: 'tishrei',
      when: [{ month: 'תשרי', from: 1, to: 2 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'elul-hachana', name: 'הכנה וסליחות' },
        { id: 'din',          name: 'יום הדין' },
        { id: 'shofar',       name: 'שופר' },
        { id: 'tefilot',      name: 'תפילות' },
        { id: 'seudot',       name: 'סעודות וסימנים' }
      ]
    },
    {
      id: 'aseret-yemei-teshuva', name: 'עשרת ימי תשובה', month: 'tishrei',
      when: [{ month: 'תשרי', from: 1, to: 10 }],
      groups: [
        { id: 'inyana',   name: 'עניין הימים' },
        { id: 'teshuva',  name: 'תשובה' },
        { id: 'halachot', name: 'הלכות עשרת ימי תשובה' },
        { id: 'tefilot',  name: 'שינויי התפילה' }
      ]
    },
    {
      id: 'tzom-gedalia', name: 'צום גדליה', month: 'tishrei',
      when: [{ month: 'תשרי', from: 3, to: 3 }],
      groups: [
        { id: 'halachot', name: 'הלכות הצום' },
        { id: 'inyana',   name: 'עניינו של היום' }
      ]
    },
    {
      id: 'yom-kippur', name: 'יום כיפור', month: 'tishrei',
      when: [{ month: 'תשרי', from: 10, to: 10 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של היום' },
        { id: 'erev',     name: 'ערב יום כיפור' },
        { id: 'teshuva',  name: 'תשובה וכפרה' },
        { id: 'halachot', name: 'חמישה עינויים' },
        { id: 'tefilot',  name: 'תפילות היום' },
        { id: 'avoda',    name: 'סדר העבודה' },
        { id: 'neila',    name: 'נעילה' }
      ]
    },
    {
      id: 'sukkot', name: 'סוכות', month: 'tishrei',
      when: [{ month: 'תשרי', from: 15, to: 21 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'hachana',  name: 'הכנה ובניית הסוכה' },
        { id: 'sukka',    name: 'הלכות סוכה' },
        { id: 'arbaat',   name: 'ארבעת המינים' },
        { id: 'simcha',   name: 'שמחת החג' },
        { id: 'ushpizin', name: 'אושפיזין' },
        { id: 'chol',     name: 'חול המועד' }
      ]
    },
    {
      id: 'hoshana-raba', name: 'הושענא רבה', month: 'tishrei',
      when: [{ month: 'תשרי', from: 21, to: 21 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של היום' },
        { id: 'minhagim', name: 'מנהגי היום' },
        { id: 'hoshanot', name: 'הושענות וערבה' }
      ]
    },
    {
      id: 'shmini-atzeret', name: 'שמיני עצרת ושמחת תורה', month: 'tishrei',
      when: [{ month: 'תשרי', from: 22, to: 23 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'halachot',  name: 'הלכות היום' },
        { id: 'geshem',    name: 'תפילת גשם' },
        { id: 'hakafot',   name: 'הקפות ושמחת תורה' }
      ]
    },

    /* -------------------------------------------------------- חשוון */
    /* לא היום עצמו אלא חיוב האמירה: "ותן טל ומטר" ו"משיב הרוח ומוריד הגשם" —
       זמנם, מקומם, הטועה והמסופק. ז' בחשוון הוא רק העוגן בלוח; בחוץ לארץ
       שואלים מיום השישים לתקופה (4 או 5 בדצמבר), תאריך לועזי שאין לו חלון
       עברי קבוע, והוא נדון בעניין "זמן השאלה". הזכרת גבורות גשמים (שו"ע קיד)
       מוצגת כאן וגם בשמיני עצרת, שבו מתחילים להזכיר. */
    {
      id: 'sheelat-geshamim', name: 'שאלת גשמים והזכרתם', month: 'cheshvan',
      when: [{ month: 'חשוון', from: 7, to: 7 }],
      groups: [
        { id: 'inyana',   name: 'עניין הגשמים והשאלה' },
        { id: 'zman',     name: 'זמן השאלה ומקומה' },
        { id: 'taut',     name: 'טעה, שכח או נסתפק' },
        { id: 'hazkara',  name: 'הזכרת גבורות גשמים' }
      ]
    },

    /* --------------------------------------------------------- כסלו */
    {
      id: 'chanuka', name: 'חנוכה', month: 'kislev',
      when: [
        { month: 'כסלו', from: 25, to: 30 },
        { month: 'טבת',  from: 1,  to: 3 }
      ],
      groups: [
        { id: 'nerot',    name: 'הדלקת הנרות' },
        { id: 'zmanim',   name: 'זמן ההדלקה ומקומה' },
        { id: 'hallel',   name: 'הלל והודאה' },
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'minhagim', name: 'מנהגי החג' }
      ]
    },

    /* ---------------------------------------------------------- טבת */
    {
      id: 'asara-btevet', name: 'עשרה בטבת', month: 'tevet',
      when: [{ month: 'טבת', from: 10, to: 10 }],
      groups: [
        { id: 'halachot', name: 'הלכות הצום' },
        { id: 'inyana',   name: 'עניינו של היום' }
      ]
    },

    /* ---------------------------------------------------------- שבט */
    {
      id: 'tu-bishvat', name: 'ט״ו בשבט', month: 'shvat',
      when: [{ month: 'שבט', from: 15, to: 15 }],
      groups: [
        { id: 'inyana',   name: 'ראש השנה לאילנות' },
        { id: 'minhagim', name: 'מנהגי היום ופירות' },
        { id: 'brachot',  name: 'ברכות הפירות' }
      ]
    },

    /* ---------------------------------------------------------- אדר */
    {
      id: 'arba-parshiyot', name: 'ארבע פרשיות', month: 'adar',
      when: [{ month: 'אדר', from: 1, to: 13 }],
      groups: [
        { id: 'halachot', name: 'הלכות הקריאה' },
        { id: 'inyana',   name: 'עניין הפרשיות' }
      ]
    },
    {
      id: 'taanit-esther', name: 'תענית אסתר', month: 'adar',
      when: [{ month: 'אדר', from: 13, to: 13 }],
      groups: [
        { id: 'halachot', name: 'הלכות התענית' },
        { id: 'inyana',   name: 'עניינו של היום' }
      ]
    },
    {
      id: 'purim', name: 'פורים', month: 'adar',
      when: [{ month: 'אדר', from: 14, to: 15 }],
      groups: [
        { id: 'megila',   name: 'מקרא מגילה' },
        { id: 'mitzvot',  name: 'מתנות לאביונים ומשלוח מנות' },
        { id: 'seuda',    name: 'סעודת פורים' },
        { id: 'megilat',  name: 'מגילת אסתר ופרשנותה' },
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'minhagim', name: 'מנהגי פורים' }
      ]
    },

    /* ---------------------------------------------------------- ניסן */
    {
      id: 'chodesh-nisan', name: 'חודש ניסן', month: 'nisan',
      when: [{ month: 'ניסן', from: 1, to: 13 }],
      groups: [
        { id: 'inyana',   name: 'עניין החודש' },
        { id: 'hachana',  name: 'הכנה לפסח' },
        { id: 'bedika',   name: 'בדיקת חמץ וביעורו' },
        { id: 'mechira',  name: 'מכירת חמץ' },
        { id: 'nisan',    name: 'מנהגי החודש' }
      ]
    },
    {
      id: 'erev-pesach', name: 'ערב פסח', month: 'nisan',
      when: [{ month: 'ניסן', from: 14, to: 14 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של היום' },
        { id: 'halachot',  name: 'הלכות ערב פסח' },
        { id: 'bechorot',  name: 'תענית בכורות' },
        { id: 'hachanot',  name: 'הכנות לליל הסדר' }
      ]
    },
    {
      id: 'pesach', name: 'פסח', month: 'nisan',
      when: [{ month: 'ניסן', from: 15, to: 22 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'hachana',      name: 'הכנה לפסח' },
        { id: 'leil-haseder', name: 'ליל הסדר' },
        { id: 'matza',        name: 'מצה ומרור' },
        { id: 'kosot',        name: 'ארבע כוסות' },
        { id: 'hagada',       name: 'הגדה של פסח' },
        { id: 'chol',         name: 'חול המועד' },
        { id: 'shviei',       name: 'שביעי של פסח' }
      ]
    },
    {
      id: 'shviei-pesach', name: 'שביעי של פסח', month: 'nisan',
      when: [{ month: 'ניסן', from: 21, to: 21 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'halachot', name: 'הלכות היום' },
        { id: 'kriyat',   name: 'קריעת ים סוף' }
      ]
    },

    /* ---------------------------------------------------------- אייר */
    {
      id: 'sfirat-haomer', name: 'ספירת העומר', month: 'iyar',
      when: [
        { month: 'ניסן', from: 16, to: 30 },
        { month: 'אייר', from: 1,  to: 29 },
        { month: 'סיוון', from: 1, to: 5 }
      ],
      groups: [
        { id: 'halachot', name: 'הלכות הספירה' },
        { id: 'aveilut',  name: 'מנהגי אבלות' },
        { id: 'inyana',   name: 'עניין הספירה' }
      ]
    },
    {
      id: 'pesach-sheni', name: 'פסח שני', month: 'iyar',
      when: [{ month: 'אייר', from: 14, to: 14 }],
      groups: [
        { id: 'halachot', name: 'הלכות היום' },
        { id: 'inyana',   name: 'עניינו של היום' }
      ]
    },
    {
      id: 'lag-baomer', name: 'ל״ג בעומר', month: 'iyar',
      when: [{ month: 'אייר', from: 18, to: 18 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של היום' },
        { id: 'minhagim', name: 'מנהגי היום' },
        { id: 'rashbi',   name: 'רבי שמעון בר יוחאי' }
      ]
    },

    /* ---------------------------------------------------------- סיוון */
    {
      id: 'shavuot', name: 'שבועות', month: 'sivan',
      when: [{ month: 'סיוון', from: 6, to: 7 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של החג' },
        { id: 'hachana',    name: 'שלושת ימי הגבלה' },
        { id: 'halachot',   name: 'הלכות החג' },
        { id: 'matan-tora', name: 'מתן תורה' },
        { id: 'tikun',      name: 'תיקון ליל שבועות' },
        { id: 'megilat',    name: 'מגילת רות' },
        { id: 'minhagim',   name: 'מנהגי החג' }
      ]
    },

    /* ---------------------------------------------------------- תמוז */
    {
      id: 'shiva-asar-btamuz', name: 'שבעה עשר בתמוז', month: 'tamuz',
      when: [{ month: 'תמוז', from: 17, to: 17 }],
      groups: [
        { id: 'halachot', name: 'הלכות הצום' },
        { id: 'inyana',   name: 'עניינו של היום' }
      ]
    },
    {
      id: 'bein-hametzarim', name: 'בין המצרים', month: 'tamuz',
      when: [
        { month: 'תמוז', from: 17, to: 29 },
        { month: 'אב',   from: 1,  to: 9 }
      ],
      groups: [
        { id: 'halachot',    name: 'הלכות שלושת השבועות' },
        { id: 'tisha-hayamim', name: 'תשעת הימים' },
        { id: 'shavua',      name: 'שבוע שחל בו' },
        { id: 'inyana',      name: 'אבלות החורבן' }
      ]
    },

    /* ------------------------------------------------------------ אב */
    {
      id: 'tisha-bav', name: 'תשעה באב', month: 'av',
      when: [{ month: 'אב', from: 9, to: 10 }],
      groups: [
        { id: 'inyana',   name: 'עניינו של היום' },
        { id: 'erev',      name: 'ערב תשעה באב וסעודה מפסקת' },
        { id: 'halachot',  name: 'הלכות התענית' },
        { id: 'kinot',     name: 'קינות ואיכה' },
        { id: 'churban',   name: 'החורבן והגאולה' }
      ]
    },
    {
      id: 'tu-bav', name: 'ט״ו באב', month: 'av',
      when: [{ month: 'אב', from: 15, to: 15 }],
      groups: [
        { id: 'inyana', name: 'עניינו של היום' }
      ]
    },

    /* ---------------------------------------------------------- אלול */
    {
      id: 'chodesh-elul', name: 'חודש אלול', month: 'elul',
      when: [{ month: 'אלול', from: 1, to: 29 }],
      groups: [
        { id: 'inyana',   name: 'עניין החודש' },
        { id: 'teshuva',  name: 'עבודת התשובה' },
        { id: 'slichot',  name: 'סליחות' },
        { id: 'minhagim', name: 'מנהגי החודש' }
      ]
    },

    /* ------------------------------------------------------ כל השנה */
    {
      id: 'rosh-chodesh', name: 'ראש חודש', month: 'kol-hashana',
      when: 'roshChodesh',
      groups: [
        { id: 'halachot', name: 'הלכות ראש חודש' },
        { id: 'tefilot',  name: 'תפילות ומוסף' },
        { id: 'inyana',   name: 'עניינו של היום' }
      ]
    },
    {
      // הלכות יום טוב (שו"ע תצה–תקכט). בלי `when`: הימים עצמם הם של החגים,
      // ומועד שני לאותו יום היה מתחרה בהם על "המועד הנוכחי".
      id: 'yom-tov', name: 'יום טוב', month: 'kol-hashana',
      when: null,
      groups: [
        { id: 'ochel-nefesh', name: 'מלאכת אוכל נפש ומכשיריו' },
        { id: 'muktze',       name: 'מוקצה, נולד והכנה' },
        { id: 'melachot',     name: 'שאר מלאכות ושבותים' },
        { id: 'hotzaa',       name: 'הוצאה, תחומין ומקח וממכר' },
        { id: 'yt-sheni',     name: 'יום טוב שני של גלויות' },
        { id: 'met',          name: 'מת ביום טוב' }
      ]
    },
    {
      id: 'chol-hamoed', name: 'חול המועד', month: 'kol-hashana',
      when: [
        { month: 'תשרי', from: 17, to: 20 },
        { month: 'ניסן', from: 17, to: 20 }
      ],
      groups: [
        { id: 'inyana',   name: 'עניין הימים' },
        { id: 'melacha',  name: 'מלאכה בחול המועד' },
        { id: 'simcha',   name: 'שמחת המועד' },
        { id: 'tefilot',  name: 'תפילות המועד' }
      ]
    },
    {
      id: 'arba-tzomot', name: 'ארבע צומות', month: 'kol-hashana',
      when: null,
      groups: [
        { id: 'halachot', name: 'הלכות התעניות' },
        { id: 'inyana',   name: 'עניין הצומות' }
      ]
    }
  ],

  /* --------------------------------------------------------------- מקורות */
  sources: []
};
