/* ---------------------------------------------------------------------------
   המודל: אחסון, הגדרות, איחוד המאגר המרכזי עם התוכן האישי, וזיהוי המועד
   הנוכחי. אין כאן שום DOM — app.js הוא היחיד שמצייר.

   שלוש שכבות תוכן, ומופרדות בכוונה עד הסוף (§27 באפיון):
     central  — המאגר המצורף לתוסף. המשתמש לא משנה אותו, והוא מתעדכן רק
                יחד עם התוסף עצמו.
     personal — התוכן האישי, נשמר ב-storage של התוסף ואינו יוצא ממנו.
     online   — קישורים, מוסתרים כשאין רשת.

   מקור אחד יכול להחזיק כמה קשרים ב-`links`, ולכן שיוך לשני מועדים אינו
   שכפול של המקור אלא שורה שנייה באותה רשימה.
--------------------------------------------------------------------------- */

'use strict';

/* גרסת התוסף, כפי שהיא ב-manifest.json.
   כאן ולא בתוך מחרוזת ה-HTML של חלון "אודות", כי שם היא כבר נשארה מאחור פעם
   אחת — המניפסט עלה ל-0.2.0 והחלון המשיך לומר 0.1.0. `_e2e_test.html` מצליב
   את השתיים מול הקובץ עצמו, כך שהפעם הסטייה תיפול בבדיקה ולא אצל המשתמש. */
const PLUGIN_VERSION = '0.17.10';

const SETTINGS_SCHEMA = 1;

const SETTINGS_DEFAULTS = {
  schema: SETTINGS_SCHEMA,
  favoriteMoed: null,       // המועד המועדף — נבחר ידנית (§12)
  lastSeenRevision: null,   // גרסת המאגר שעליה כבר הוצגה הודעת עדכון (§22)
  layout: 'grid',           // 'grid' | 'list' — פריסת כל הרשימות בתוסף
  preview: true             // לחיצה על ספר מציגה אותו קודם בתצוגה מקדימה
};

/** כמה שורות התצוגה המקדימה קוראת בכל פעם (Store.readPassage). */
const PREVIEW_LINES = 30;

/* ---------------------------------------------------------------------------
   כל ה-API של אוצריא שהתוסף משתמש בו, במקום אחד.

   שאר הקוד קורא ל-Store.call('storage.get', …) ולא ל-Otzaria ישירות, כדי
   שהפריקה של המעטפה { success, data, error } תיכתב פעם אחת. אבל אינדירקציה
   כזאת מסתירה את משטח ה-API מהניתוח הסטטי של האורז ושל הלינטר — הם מחפשים
   ‎Otzaria.call('…')‎ מילולי — ולכן כל מתודה מופיעה כאן כקריאה מילולית.

   התוצאה: הכלים רואים בדיוק מה התוסף קורא לו; שם שאינו בטבלה מוחזר
   כ-null עם `lastError.code === 'unsupported'`, כמו כל כשל אחר; ומי שקורא
   את הקוד רואה את כל התלות באוצריא בעשרים שורות.
--------------------------------------------------------------------------- */
const HOST = {
  'app.getInfo':          (p) => Otzaria.call('app.getInfo', p),
  'app.getConnectivity':  (p) => Otzaria.call('app.getConnectivity', p),
  'app.openUrl':          (p) => Otzaria.call('app.openUrl', p),
  'calendar.getJewishDate': (p) => Otzaria.call('calendar.getJewishDate', p),
  'library.findBooks':    (p) => Otzaria.call('library.findBooks', p),
  'library.resolveBooks': (p) => Otzaria.call('library.resolveBooks', p),
  'library.getBookToc':   (p) => Otzaria.call('library.getBookToc', p),
  // התצוגה המקדימה: שורות לפי מספרן, והמקום של מקור שיש לו רק הפניה.
  'library.getLinkContent': (p) => Otzaria.call('library.getLinkContent', p),
  'library.resolveRef':   (p) => Otzaria.call('library.resolveRef', p),
  'reader.openBook':      (p) => Otzaria.call('reader.openBook', p),
  'reader.openBookAtRef': (p) => Otzaria.call('reader.openBookAtRef', p),
  'storage.get':          (p) => Otzaria.call('storage.get', p),
  'storage.set':          (p) => Otzaria.call('storage.set', p),
  'fs.pickUserFile':      (p) => Otzaria.call('fs.pickUserFile', p),
  'fs.resolveFileUrl':    (p) => Otzaria.call('fs.resolveFileUrl', p),
  'ui.showMessage':       (p) => Otzaria.call('ui.showMessage', p),
  'ui.showSuccess':       (p) => Otzaria.call('ui.showSuccess', p),
  'ui.showWarning':       (p) => Otzaria.call('ui.showWarning', p),
  'ui.showError':         (p) => Otzaria.call('ui.showError', p),
  'ui.showConfirm':       (p) => Otzaria.call('ui.showConfirm', p),
  // הדיווח עובר לאתר אוצריא, שמעביר אותו למפתח התוסף. אינו דורש הרשאה:
  // אוצריא מציגה דיאלוג אישור משלה לפני כל שליחה (0.9.97).
  'feedback.report':      (p) => Otzaria.call('feedback.report', p),
  'feedback.hasReporterEmail': (p) => Otzaria.call('feedback.hasReporterEmail', p)
};

/* ------------------------------------------------- השורה מול תוכן העניינים */

/** כותרת להשוואה: בלי תגיות, ניקוד ורווחים כפולים, וגרשיים אחידים. נקודה
    ונקודתיים נשמרות — "דף ו." ו"דף ו:" הם שני עמודים. */
function tocKey(s) {
  return String(s == null ? '' : s)
    .replace(/<[^>]*>/g, ' ')
    .replace(/[\u0591-\u05C7]/g, '')
    .replace(/״/g, '"').replace(/׳/g, "'")
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * השורה שבה לפתוח מקור שנושא גם שורה (`index`) וגם שם סעיף (`ref`).
 *
 * השורה נקבעה מול מאגר הספרייה בזמן בניית הקטלוג. עדכון ספרייה של אוצריא
 * מייבא ספרים מחדש, והשורות זזות: ב-11.10.2026 זזו 260 ספרים, וכ-7% מהמקורות
 * נפתחו בסימן אחר מזה שכתוב עליהם. לכן: אם השורה עדיין בתוך הסעיף ששמו `ref`
 * (או בתוך צאצא שלו) — נפתחים בה; אם לא — בסעיף בשם הזה שהכי קרוב אליה
 * (כותרות חוזרות בספר, "פרק א" בכל חלק); ואם אין בספר סעיף כזה — בשורה.
 *
 * `toc` — `library.getBookToc`: מערך שטוח `{text, index, level}` בסדר המסמך.
 */
function placeInToc(toc, index, ref) {
  const want = tocKey(ref);
  if (!want || !Array.isArray(toc)) return index;
  const valid = toc.filter((e) => e && typeof e.index === 'number');
  const hits = valid.filter((e) => tocKey(e.text) === want);
  if (!hits.length) return index;
  // שרשרת הכותרות שהשורה בתוכן: האחרונה בכל רמה שמתחילה לפניה.
  const chain = [];
  valid.forEach((e) => {
    if (e.index > index) return;
    while (chain.length && chain[chain.length - 1].level >= e.level) chain.pop();
    chain.push(e);
  });
  if (chain.some((e) => tocKey(e.text) === want)) return index;
  let best = hits[0];
  hits.forEach((e) => {
    if (Math.abs(e.index - index) < Math.abs(best.index - index)) best = e;
  });
  return best.index;
}

/**
 * הפניה כרצף אסימונים, כמו `normalizeForFindRefMatch` של אוצריא: בלי ניקוד
 * וגרשיים (" ' ׳ ״ בלבד — כל סימן אחר מפריד), פיסוק הוא רווח; "ב." ו"ב:"
 * בסוף מילה הם "ב א" ו"ב ב" (רצף של עד שלוש אותיות, שלפניו אין גרש — "פ"א."
 * הוא קיצור); ע"א/ע"ב הם א/ב; "דף" ו"עמוד" נשמטים. כך "דף סד:" ו"ס"ד ע"ב"
 * הם אותו רצף, ו"א:א" (פרק ופסוק) נשאר "א א". ההבדל היחיד: תגיות HTML
 * נמחקות כאן, כי כותרות `getBookToc` עשויות לשאת אותן.
 */
function refTokens(s) {
  return String(s == null ? '' : s)
    .replace(/<[^>]*>/g, ' ')
    .replace(/[\u05BE\u05C0|]/g, ' ')
    .replace(/[\u0591-\u05C7]/g, '')
    .replace(/(^|[^\u05D0-\u05EA"'\u05F3\u05F4])([\u05D0-\u05EA]{1,3})([.:])(?=\s|$)/g,
      (m, pre, letters, mark) => pre + letters + (mark === '.' ? ' \u05D0' : ' \u05D1'))
    .replace(/["'\u05F3\u05F4]/g, '')
    .toLowerCase()
    .replace(/[^0-9a-z\u0590-\u05FF]+/g, ' ')
    .trim()
    .split(' ')
    .map((t) => (t === '\u05E2\u05D0' ? '\u05D0' : t === '\u05E2\u05D1' ? '\u05D1' : t))
    .filter((t) => t && t !== '\u05D3\u05E3' && t !== '\u05E2\u05DE\u05D5\u05D3');
}

/**
 * כותרת בתוכן העניינים שמתאימה להפניה, כמו `tocTextMatchesRef` שהקורא של
 * אוצריא נופל אליו ב-`reader.openBookAtRef`: הכותרת מכילה את ההפניה כמו
 * שהיא, או את אסימוניה בסדרם — הסדר מבדיל בין "ב ע"א" ל"דף א:".
 */
function tocMatchesRef(text, ref) {
  if (!ref) return false;
  if (String(text == null ? '' : text).indexOf(ref) !== -1) return true;
  const want = refTokens(ref);
  if (!want.length) return false;
  const have = refTokens(text);
  let i = 0;
  return want.every((t) => {
    while (i < have.length && have[i] !== t) i++;
    if (i === have.length) return false;
    i++;
    return true;
  });
}

/**
 * השורה האחרונה של הסעיף ש-`from` בו, לתצוגה המקדימה: לפני הכותרת הבאה
 * שאינה צאצא של הכותרת הפנימית ביותר שלפני `from` (או שבה). השורה הראשונה
 * של "סימן קיד" היא הכותרת שלו, וכותרת המשנה "א" שאחריה היא עוד בתוכו —
 * עצירה בכותרת הבאה מכל רמה הייתה מציגה את שם הסימן בלבד.
 *
 * Infinity — והתקרה של הקורא היא שקובעת — כשאין תוכן עניינים, וגם כשהשורה
 * לפני הכותרת הראשונה: תחילת ספר שתוכן העניינים שלו מתחיל בשורה 1 הייתה
 * נעצרת אחרי שורת השם.
 */
function sectionEnd(toc, from) {
  if (!Array.isArray(toc)) return Infinity;
  const valid = toc.filter((e) => e && typeof e.index === 'number');
  let level = null;
  valid.forEach((e) => { if (e.index <= from) level = e.level || 0; });
  if (level === null) return Infinity;
  const stop = valid.filter((e) => e.index > from && (e.level || 0) <= level)[0];
  return stop ? stop.index - 1 : Infinity;
}

const Store = {
  settings: Object.assign({}, SETTINGS_DEFAULTS),
  central: null,      // המאגר המצורף (window.CENTRAL_CATALOG), נטען ב-load
  personal: [],       // תוכן אישי (§16)
  suggestions: [],    // הצעות למאגר שממתינות לשליחה (§18)
  online: false,
  bookAvailability: {},   // bookId -> true/false, נבנה בהדרגה
  jewishDate: null,

  /* -------------------------------------------------------- קריאות ל-Host */

  /**
   * פורק את המעטפה של HOST. הרבה מהכשלים כאן הם "ההרשאה לא ניתנה" או "הספר
   * לא נמצא" ולא "התוסף שבור", ולכן ברירת המחדל היא null בשקט — והקורא הוא
   * שמחליט אם להציג הודעה. מי שחייב להבחין בין "אין נתונים" לבין כשל קורא
   * את `lastError` מיד אחרי הקריאה: null בהצלחה, אובייקט שגיאה בכשל.
   */
  async call(method, payload) {
    this.lastError = null;
    if (!window.Otzaria || !HOST[method]) {
      this.lastError = { code: 'unsupported', message: method };
      return null;
    }
    let res;
    try {
      res = await HOST[method](payload || {});
    } catch (e) {
      this.lastError = { code: 'exception', message: String(e && e.message ? e.message : e) };
      return null;
    }
    if (!res || !res.success) {
      this.lastError = (res && res.error) ? res.error : { code: 'unknown' };
      return null;
    }
    return res.data;
  },

  /** השגיאה של הקריאה האחרונה ל-call, או null אם הצליחה. */
  lastError: null,

  /* ---------------------------------------------------------------- טעינה */

  /**
   * קורא מפתח מהאחסון, ומבחין בין "אין מפתח" — null, וזה המצב הרגיל בהתקנה
   * טרייה — לבין קריאה שנכשלה. כשל נרשם ב-`loadFailed`, וכל עוד הוא דולק
   * השמירה מסרבת לכתוב: אחרת התוסף היה עולה עם ברירות המחדל, והשמירה
   * הראשונה — כוכב, פריסה, תוכן אישי — הייתה דורסת את מה שהמשתמש כבר שמר.
   */
  async readKey(key) {
    const data = await this.call('storage.get', { key: key });
    if (data === null && this.lastError) this.loadFailed = true;
    return data;
  },

  loadFailed: false,
  warnedLoadFailed: false,

  async load() {
    this.loadFailed = false;
    const stored = await this.readKey('settings');
    this.settings = mergeDefaults(SETTINGS_DEFAULTS, stored);

    // גרסה עתידית של התוסף כתבה כאן — אל תחתום עליה את המספר שלנו.
    // המשתמש חזר אחורה, והשדות שהגרסה ההיא הוסיפה חייבים לשרוד את הסבב.
    if (stored && stored.schema > SETTINGS_SCHEMA) {
      this.settings.schema = stored.schema;
    } else {
      this.settings.schema = SETTINGS_SCHEMA;
    }

    // שורה־שורה ולא רק "האם זה מערך": שורה אחת שבה `links` אינו מערך הפילה
    // כל ציור מהעלייה ואילך, ולא הייתה דרך למחוק אותה מהממשק.
    this.personal = this.sanitizeRows(await this.readKey('personal'));
    this.suggestions = this.sanitizeRows(await this.readKey('suggestions'));

    /* המאגר הוא תמיד המצורף. גרסאות עד 0.12 ידעו להחליף אותו במאגר שהורד
       מהרשת ונשמר תחת המפתח `catalog`; התכונה הוסרה, ומפתח כזה — אם נשאר
       מאותם ימים — פשוט אינו נקרא. */
    this.central = window.CENTRAL_CATALOG;
  },

  /* ---------------------------------------------------------------- שמירה */

  /**
   * כותב לאחסון — אלא אם הטעינה נכשלה (ראה readKey). אז הערך נשאר בזיכרון
   * לריצה הזאת בלבד, והמשתמש מקבל הסבר פעם אחת. מחזיר האם נכתב.
   */
  async persist(key, value) {
    if (this.loadFailed) {
      if (!this.warnedLoadFailed) {
        this.warnedLoadFailed = true;
        await this.call('ui.showWarning', {
          message: 'האחסון של התוסף לא נקרא בעלייה, ולכן שינויים אינם נשמרים ' +
            'כדי לא לדרוס את מה שכבר שמור. סגרו את אוצריא ופתחו מחדש.'
        });
      }
      return false;
    }
    await this.call('storage.set', { key: key, value: value });
    return true;
  },

  async saveSettings(patch) {
    Object.assign(this.settings, patch || {});
    return this.persist('settings', this.settings);
  },

  async savePersonal()    { return this.persist('personal', this.personal); },
  async saveSuggestions() { return this.persist('suggestions', this.suggestions); },

  /* ------------------------------------------------------- שאילתות במאגר */

  types()  { return this.central.types; },
  months() { return this.central.months; },
  moadim() { return this.central.moadim; },

  moedById(id)  { return this.central.moadim.find((m) => m.id === id) || null; },
  typeById(id)  { return this.central.types.find((t) => t.id === id) || null; },

  groupById(moedId, groupId) {
    const m = this.moedById(moedId);
    if (!m) return null;
    return (m.groups || []).find((g) => g.id === groupId) || null;
  },

  /** מועדים מקובצים לפי חודש, בסדר השנה — זו רשימת הניווט הראשית (§13). */
  moadimByMonth() {
    return this.months()
      .map((month) => ({
        month,
        moadim: this.moadim().filter((m) => m.month === month.id)
      }))
      .filter((row) => row.moadim.length > 0);
  },

  /** כל המקורות: המרכזיים והאישיים יחד, כשכל אחד יודע מאיפה הוא. */
  allSources() {
    /* המאגר המרכזי מחזיק אלפי מקורות מאז סריקת הספרייה, והפונקציה נקראת
       פעם לכל קבוצה בכל ציור. ההעתק שלו נשמר עד שהמאגר עצמו מתחלף (טעינה
       מחדש) — השוואה לפי זהות המערך ואורכו. התוכן האישי קטן ומשתנה
       במקום, ולכן הוא מועתק בכל קריאה. */
    const src = this.central.sources;
    const c = this._centralCopy;
    if (!c || c.src !== src || c.n !== src.length) {
      this._centralCopy = {
        src: src, n: src.length,
        list: src.map((s) => Object.assign({}, s, { personal: false }))
      };
    }
    const central = this._centralCopy.list;
    const personal = this.personal.map((s) => Object.assign({}, s, { personal: true }));
    return central.concat(personal);
  },

  /**
   * המקורות שקשורים למועד, ואם נמסרו group/type — רק אלה שיש להם קשר
   * שמתאים לשניהם יחד. הסינון הוא על הקשר ולא על המקור, כי מקור אחד יכול
   * להיות "הלכה" במועד אחד ו"מנהגים" באחר.
   */
  sourcesFor(moedId, groupId, typeId, topicId) {
    return this.shown(this.allSources().filter((s) =>
      (s.links || []).some((l) =>
        l.moed === moedId &&
        (!groupId || l.group === groupId) &&
        (!typeId || l.type === typeId) &&
        (!topicId || l.topic === topicId))
    ));
  },

  /**
   * מה שהמשתמש רואה עכשיו מתוך רשימה: בלי מקורות מקוונים כשאין רשת (§8). כל מונה וכל מסך עוברים
   * כאן, ולכן המספר על השבב בלוח השנה והרשימה שנפתחת ממנו הם אותה רשימה.
   */
  shown(list) {
    return this.online ? list : list.filter((s) => !this.isOnlineOnly(s));
  },

  /** מספר המקורות המוצגים לכל מועד, במעבר אחד — לשבבי לוח השנה. */
  countsByMoed() {
    const counts = {};
    this.shown(this.allSources()).forEach((s) => {
      const seen = {};
      (s.links || []).forEach((l) => {
        if (seen[l.moed]) return;
        seen[l.moed] = true;
        counts[l.moed] = (counts[l.moed] || 0) + 1;
      });
    });
    return counts;
  },

  /** מספר המקורות המוצגים שיש להם קשר מהסוג הזה — למסך "לפי סוג". */
  countForType(typeId) {
    return this.shown(this.allSources()).filter((s) =>
      (s.links || []).some((l) => l.type === typeId)).length;
  },

  /** מקור לפי מזהה, דרך מפה שנבנית פעם אחת עם ההעתק המרכזי. */
  sourceById(id) {
    const p = this.personal.find((s) => s.id === id);
    if (p) return Object.assign({}, p, { personal: true });
    this.allSources();                     // מרענן את ההעתק המרכזי אם המאגר התחלף
    const c = this._centralCopy;
    if (!c.byId) c.byId = new Map(c.list.map((s) => [s.id, s]));
    return c.byId.get(id) || null;
  },

  /**
   * העניינים של קבוצה, בסדר שבו הוגדרו, עם מספר המקורות של כל אחד. עם
   * `typeId` נספרים רק קשרים מהסוג הזה — כך שבסינון לפי סוג במסך הקבוצה
   * גם התגיות מצייתות לסינון, ולא רק המקורות שמתחתן.
   */
  topicsIn(moedId, groupId, typeId) {
    /* אינדקס אחד לכל המאגר, במעבר יחיד, במקום סריקה של כל 6,000 המקורות בכל
       ציור של קבוצה: מועד|קבוצה → עניין → מונה כולל ומונה לכל סוג. הוא נשמר
       על ההעתק המרכזי ומתבטל איתו כשהמאגר מתחלף. */
    this.allSources();
    const c = this._centralCopy;
    if (!c.topicIndex) {
      const index = {};
      this.central.sources.forEach((s) => (s.links || []).forEach((l) => {
        if (!l.topic) return;
        const key = l.moed + '|' + l.group;
        const bucket = index[key] || (index[key] = {});
        const t = bucket[l.topic] || (bucket[l.topic] = { all: 0, byType: {} });
        t.all++;
        t.byType[l.type] = (t.byType[l.type] || 0) + 1;
      }));
      c.topicIndex = index;
    }
    const counts = c.topicIndex[moedId + '|' + groupId] || {};
    return (this.central.topics || [])
      .filter((t) => t.moed === moedId && t.group === groupId)
      .map((t) => {
        const n = counts[t.id];
        const count = !n ? 0 : (typeId ? (n.byType[typeId] || 0) : n.all);
        return count ? Object.assign({ count: count }, t) : null;
      })
      .filter(Boolean);
  },

  topicById(id) {
    return (this.central.topics || []).filter((t) => t.id === id)[0] || null;
  },

  /** סוגי התוכן שיש בהם משהו בקבוצה הזאת, בסדר שבו הוגדרו סוגי התוכן. */
  typesIn(moedId, groupId) {
    const present = new Set();
    this.allSources().forEach((s) => {
      (s.links || []).forEach((l) => {
        if (l.moed === moedId && (!groupId || l.group === groupId)) present.add(l.type);
      });
    });
    return this.types().filter((t) => present.has(t.id));
  },

  /** מספר המקורות בקבוצה — כדי שהכרטיס יראה שיש בו משהו לפני שנפתח. */
  countIn(moedId, groupId, typeId) {
    return this.sourcesFor(moedId, groupId, typeId).length;
  },

  /**
   * הציר השני (§5ב): מועד → קבוצות, אבל מתוך סוג תוכן שנבחר.
   * אותם קשרים בדיוק, נקראים מהכיוון ההפוך.
   */
  moadimForType(typeId) {
    const byMoed = new Map();
    this.allSources().forEach((s) => {
      (s.links || []).forEach((l) => {
        if (l.type !== typeId) return;
        if (!byMoed.has(l.moed)) byMoed.set(l.moed, new Set());
        byMoed.get(l.moed).add(l.group);
      });
    });
    return this.moadim()
      .filter((m) => byMoed.has(m.id))
      .map((m) => ({
        moed: m,
        groups: (m.groups || []).filter((g) => byMoed.get(m.id).has(g.id))
      }));
  },

  /* --------------------------------------------------------- המועד הנוכחי */

  /**
   * המועדים שחלים בתאריך העברי הנתון, מהספציפי לרחב.
   *
   * שני מסלולים בכוונה: קודם השמות ש-Otzaria עצמה מחזירה ב-`holidays`, כי
   * הם מחושבים בלוח האמיתי (כולל דחיות צום ושנה מעוברת); ואחר כך חלונות
   * התאריכים של המאגר, שמכסים תקופות שאינן "חג" — עשרת ימי תשובה, בין
   * המצרים, ספירת העומר, חודש אלול.
   *
   * המיון לפי רוחב החלון הוא מה שגורם לכך שביום כיפור יוצג יום כיפור, ולא
   * עשרת ימי תשובה שגם הוא נכון באותו יום.
   */
  currentMoadim(jd) {
    if (!jd) return [];
    const rawMonth = String(jd.monthName || '').trim().replace(/[׳'"״]/g, '');
    const month = normalizeMonthName(jd.monthName);
    const day = Number(jd.day);
    const hostNames = (jd.holidays || []).map((h) => normalizeSearch(h.text));

    /* שנה מעוברת: חלונות "אדר" חלים על אדר ב׳ בלבד. פורים, תענית אסתר וארבע
       הפרשיות נוהגים באדר השני, ובלי ההבחנה הזאת י״ד באדר א׳ היה מוצג
       כפורים — פורים קטן אינו פורים. normalizeMonthName מוחקת את ההבחנה
       בכוונה (הכותרת והחיפוש רוצים "אדר" אחד), ולכן היא נקראת כאן מהשם
       הגולמי. */
    const adarI = /^אדר\s*(א|1|I)$/.test(rawMonth);

    const spanOf = (m) => Array.isArray(m.when)
      ? m.when.reduce((n, w) => n + (w.to - w.from + 1), 0)
      : 2;

    const matches = [];
    this.moadim().forEach((m) => {
      if (m.when === 'roshChodesh') {
        if (day === 1 || day === 30) matches.push({ moed: m, span: 2 });
        return;
      }
      if (!Array.isArray(m.when)) return;
      const hit = m.when.some((w) => {
        const wm = normalizeMonthName(w.month);
        if (adarI && wm === 'אדר') return false;
        return wm === month && day >= w.from && day <= w.to;
      });
      if (hit) matches.push({ moed: m, span: spanOf(m) });
    });

    // שם שאוצריא נקבה בו מקבל עדיפות מוחלטת על רוחב החלון.
    matches.forEach((x) => {
      const name = normalizeSearch(x.moed.name);
      x.exact = hostNames.some((h) => h === name || h.indexOf(name) !== -1 || name.indexOf(h) !== -1);
    });

    /* מועד שאוצריא קראה בשמו והחלון שלו לא פגע: צום שנדחה. צום גדליה שחל
       בשבת נצום ביום ראשון, ד׳ בתשרי, וחלון התאריכים אומר ג׳; כך גם תענית
       אסתר שנדחית לחמישי וי״ז בתמוז שנדחה לי״ח. אוצריא מחשבת את הדחייה בלוח
       האמיתי, ולכן שם זהה לשם המועד מוסיף אותו גם מחוץ לחלון. כאן ההשוואה
       היא זהות ולא הכלה: "ערב יום כיפור" מכיל "יום כיפור" ואינו יום כיפור. */
    this.moadim().forEach((m) => {
      if (matches.some((x) => x.moed === m)) return;
      const name = normalizeSearch(m.name);
      if (name && hostNames.indexOf(name) !== -1) {
        matches.push({ moed: m, span: spanOf(m), exact: true });
      }
    });

    matches.sort((a, b) => {
      if (a.exact !== b.exact) return a.exact ? -1 : 1;
      return a.span - b.span;
    });
    return matches.map((x) => x.moed);
  },

  async refreshJewishDate() {
    const jd = await this.call('calendar.getJewishDate', {});
    // כשל חולף אינו "אין תאריך": הערך הקודם נשאר, וכרטיס "עכשיו" אינו נעלם
    // בחזרה מהקפאה רק כי קריאה אחת לא נענתה.
    if (jd) this.jewishDate = jd;
    return this.jewishDate;
  },

  /* -------------------------------------------------------------- קישוריות */

  /**
   * מצב הקישוריות. ב-boot הוא עשוי להגיע `null` ("טרם הוכרע") בתוסף הראשון
   * שנפתח, ולכן היכולות המקוונות מתחילות מוסתרות ונחשפות רק על תשובה חיובית
   * — ולא מופיעות ונעלמות למי שאין לו רשת.
   */
  async refreshConnectivity(bootPayload) {
    let online = bootPayload && bootPayload.connectivity
      ? bootPayload.connectivity.isOnline
      : null;
    if (online === null || online === undefined) {
      const data = await this.call('app.getConnectivity', {});
      online = data ? !!data.isOnline : false;
    }
    this.online = !!online;
    return this.online;
  },

  /* ------------------------------------------------- זמינות ספרים בספרייה */

  /**
   * האם הספרים קיימים בספרייה של המשתמש. מקור שספרו חסר אינו מוסתר אלא מסומן,
   * כי המאגר משותף לכולם והספרייה אינה — והסתרה הייתה נראית כמו מאגר חסר.
   *
   * שתי הבחנות שהגרסה הקודמת החמיצה, ושתיהן הפכו ספר קיים ל"אינו מותקן":
   *
   * האחת, אצווה במקום קריאה לספר: `resolveBooks` פותר עד 100 זהויות בקריאה
   * אחת, ולכן מסך שלם נבדק בלי להתקרב לדלי 50 האסימונים של מגביל הקצב.
   *
   * והשנייה, כשל בקריאה אינו תשובה. ‏`call` מחזיר null על דחיית הרשאה,
   * timeout ושגיאה פנימית, וקודם נרשם מזה `false` — כלומר תקלה חולפת אחת
   * סימנה ספר כחסר עד סוף הריצה. עכשיו ערך נכנס למפה רק כשהספרייה ענתה,
   * ומה שלא נבדק נשאר "לא ידוע" ואינו מסומן.
   *
   * מחזיר true אם משהו חדש נלמד — הקורא מצייר מחדש רק אז.
   */
  async checkBooks(bookIds) {
    const todo = (bookIds || []).filter((id) => id &&
      !Object.prototype.hasOwnProperty.call(this.bookAvailability, id));
    if (!todo.length) return false;

    const batch = todo.slice(0, 100);
    const data = await this.call('library.resolveBooks', {
      items: batch.map((id) => ({ bookId: id }))
    });

    // סדר התשובות מובטח זהה לסדר הקלט, ולכן ההצמדה היא לפי אינדקס.
    if (Array.isArray(data) && data.length === batch.length) {
      let learned = false;
      const unresolved = [];
      for (let i = 0; i < batch.length; i++) {
        if (data[i]) {
          this.bookAvailability[batch[i]] = true;
          this.resolvedBookId[batch[i]] = data[i].bookId || batch[i];
          learned = true;
        } else {
          unresolved.push(batch[i]);
        }
      }
      return (await this.resolveByTitle(unresolved)) || learned;
    }

    // אין resolveBooks (או שלא קיבל שם ספר בלבד) — נפילה למסלול הכותרות.
    return this.resolveByTitle(batch);
  },

  /**
   * מסלול הכותרות לשמות שלא נפתרו, עם תקרה.
   *
   * זה המסלול הרגיל ולא החריג: `resolveBooks` מחזיר null גם לשם עמום, ובמאגר
   * הזה 11 מתוך 32 שמות הספרים עמומים — מסכת שקיימת גם בספרייה המובנית וגם
   * כסריקה בספרים האישיים. כל שם כזה עולה קריאה סדרתית משלו.
   *
   * מגביל הקצב הוא דלי של 50 אסימונים שמתמלא אסימון כל 10ms, ולכן אצווה של
   * מאה שמות שכולם עמומים הייתה שולחת מאה קריאות ונחסמת באמצע — ומה שנחסם
   * נרשם כ"לא ידוע", כלומר המסך פשוט מפסיק לסמן ספרים חסרים בלי שדבר יעיד
   * על כך. התקרה כאן היא מתחת לדלי בכוונה, ומה שנשאר מעליה ייבדק במסך הבא
   * שיציג אותו.
   */
  async resolveByTitle(bookIds) {
    let learned = false;
    const cap = Math.min(bookIds.length, 25);
    for (let i = 0; i < cap; i++) {
      if (await this.checkByTitle(bookIds[i])) learned = true;
    }
    return learned;
  },

  /**
   * מסלול שני לשם שלא נפתר, והוא חובה ולא נדיב: `resolveBooks` מחזיר null גם
   * על זהות עמומה — שם שנושאים אותו כמה ספרים — ומסכת נמצאת בדרך כלל גם
   * בספרייה המובנית וגם כסריקה בספרים האישיים. שם עמום אינו "אין בספרייה",
   * וחיפוש הכותרות הוא שמכריע.
   *
   * `limit` הוא ברירת המחדל של ה-API ולא 5, כי שם של ספר יסוד נבלע בקלות
   * בפירושים שנקראים על שמו ("טורי זהב על שולחן ערוך אורח חיים").
   *
   * מחזיר true אם נרשמה תשובה במפה — בין חיובית ובין שלילית.
   */
  async checkByTitle(bookId) {
    const data = await this.call('library.findBooks', { query: bookId, limit: 20 });
    if (!Array.isArray(data)) return false;
    const want = normalizeSearch(bookId);
    /* ההתאמה מקלה — היא מתעלמת מגרשיים ומניקוד — אבל `reader.openBook`
       דורש את השם **המדויק** כפי שהספרייה מכירה אותו, ומחזיר false על כל
       הבדל. לכן נשמר כאן השם שהספרייה החזירה ולא זה שחיפשנו בו: מסמך
       שנסרק מהדיסק עשוי להירשם בשם שונה במעט מהשם שבמאגר, וההפרש הזה הוא
       ההבדל בין ספר שנפתח לספר שלחיצה עליו אינה עושה דבר. */
    const hit = data.filter((b) =>
      normalizeSearch(b.bookId) === want || normalizeSearch(b.title) === want)[0];
    this.bookAvailability[bookId] = !!hit;
    if (hit) this.resolvedBookId[bookId] = hit.bookId || hit.title || bookId;
    return true;
  },

  /** תוכן העניינים של ספר (לפי השם שהספרייה מכירה), פעם אחת לכל ספר.
      false — אין (ההרשאה לא אושרה, ספר אישי, שגיאה): נפתחים בשורה כמו קודם. */
  async tocOf(name) {
    if (!(name in this.tocCache)) {
      const data = await this.call('library.getBookToc', { bookId: name });
      this.tocCache[name] = Array.isArray(data) && data.length ? data : false;
    }
    return this.tocCache[name];
  },
  tocCache: {},

  /** שם הספר כפי שהספרייה מכירה אותו, למי שהתאמנו אליו בקירוב. */
  resolvedBookId: {},

  /** השם שיש לפתוח בו: מה שהספרייה החזירה, ואם אין — מה שבמאגר. */
  libraryNameFor(bookId) {
    return this.resolvedBookId[bookId] || bookId;
  },

  /* ------------------------------------------------------ פתיחת מקורות */

  /**
   * היכן ספר נפתח: `{ name, index }`, `{ name, ref }` או `{ name }` (תחילת
   * הספר). הקורא והתצוגה המקדימה שואלים את אותה שאלה, ולכן התשובה כאן אחת —
   * תצוגה שמראה סעיף אחר מזה שהלחיצה על "פתיחה בספר" פותחת אינה תצוגה.
   */
  async locate(source) {
    /* בשם שהספרייה החזירה ולא בשם שבמאגר — אותו כלל כמו במסמך למטה.
       `reader.openBook` דורש את השם המדויק ומחזיר false על כל הבדל, גם
       גרש עברי מול גרש ASCII; `checkBooks` כבר עשה את ההתאמה המקלה ושמר
       את התשובה, וכאן רק משתמשים בה. */
    const name = this.libraryNameFor(source.bookId);
    /* מקור מסריקת הספרייה נושא את השורה שבה הסעיף מתחיל. היא קודמת ל-ref,
       כי כותרות חוזרות בספר ("פרק א" בכל חלק) ו-ref עמום נפתח במקום הראשון;
       שם ה-ref הוא תצוגה בלבד. */
    if (typeof source.index === 'number' && source.index > 0) {
      const toc = source.ref ? await this.tocOf(name) : null;
      return { name: name, index: toc ? placeInToc(toc, source.index, source.ref) : source.index };
    }
    if (source.ref) return { name: name, ref: source.ref };
    return { name: name };
  },

  /** פותח מקור במקום הרלוונטי בו (§6). ref ריק = פתיחת הספר בתחילתו. */
  async openSource(source) {
    if (source.kind === 'book') {
      const at = await this.locate(source);
      if (typeof at.index === 'number') {
        return this.call('reader.openBook', { bookId: at.name, index: at.index });
      }
      if (at.ref) {
        return this.call('reader.openBookAtRef', {
          bookId: at.name,
          ref: at.ref,
          highlight: true
        });
      }
      return this.call('reader.openBook', { bookId: at.name });
    }
    if (source.kind === 'file' && source.token) {
      const data = await this.call('fs.resolveFileUrl', { token: source.token });
      if (!data || !data.url) return null;
      return this.call('app.openUrl', { url: data.url });
    }

    // מסמך או קישור אישי נפתח בכתובת שלו.
    if (source.url) {
      return this.call('app.openUrl', { url: source.url });
    }
    return null;
  },

  /* --------------------------------------------------- תצוגה מקדימה */

  /**
   * השורה שבה התצוגה המקדימה של ספר מתחילה: `{ name, index, exact }`, כש-
   * `exact` אומר אם זו באמת השורה שהקורא נפתח בה.
   *
   * מקור עם שורה — אותה שורה בדיוק (`locate`). מקור שיש לו רק הפניה נפתח
   * ב-`reader.openBookAtRef`, וכאן חוזרים על השלבים שלו שיש להם API: מנוע
   * find_ref (`library.resolveRef`, הפגיעה הראשונה באותו ספר שאינה PDF),
   * ואחריו כותרת בתוכן העניינים (`tocMatchesRef`). השלב הראשון שלו — פתירה
   * לפי heRef לרמת שורה — אינו חשוף לתוספים, ולכן מקור כזה עלול להיפתח בשורה
   * אחרת מזו שבתצוגה. הפניה שלא נמצאה — תחילת הספר,
   * כמו בקורא, ו-`exact: false` כדי שהחלונית תאמר זאת.
   */
  async previewStart(source) {
    const at = await this.locate(source);
    if (typeof at.index === 'number') return { name: at.name, index: at.index, exact: true };
    if (at.ref) {
      // בלי limit: ברירת המחדל של ה-API, כמו הקורא. שם של ספר יסוד נבלע בקלות
      // בפירושים שנקראים על שמו (ראה checkByTitle).
      const hits = await this.call('library.resolveRef', { ref: at.name + ' ' + at.ref });
      const want = normalizeSearch(at.name);
      const hit = (Array.isArray(hits) ? hits : []).filter((h) =>
        h && !h.isPdf && typeof h.index === 'number' &&
        normalizeSearch(h.title || h.bookId) === want)[0];
      if (hit) return { name: at.name, index: hit.index, exact: true };
      const head = (await this.tocOf(at.name) || []).filter((e) =>
        e && typeof e.index === 'number' && tocMatchesRef(e.text, at.ref))[0];
      if (head) return { name: at.name, index: head.index, exact: true };
      return { name: at.name, index: 0, exact: false };
    }
    return { name: at.name, index: 0, exact: true };
  },

  /**
   * קטע לתצוגה המקדימה מהשורה `from`: `{ html, next }`, או `{ fail }` כשאין:
   * 'end' — השורה אחרי סוף הספר; 'missing' — הספר אינו בספרייה; 'error' — כל
   * השאר (PDF, הרשאה שלא ניתנה, ספר מוגבל, מסד שעוד לא נטען). רק 'end' הוא
   * סוף; השאר עשוי לעבור בניסיון הבא.
   *
   * עם `section` הקטע נעצר בסוף הסעיף שהשורה בו (`sectionEnd`), ובכל מקרה לא
   * יותר מ-PREVIEW_LINES שורות — סעיף של מאות שורות אינו תצוגה מקדימה.
   * "המשך" קורא הלאה בלי `section`, כלומר בלי לעצור בכותרות.
   *
   * `library.getLinkContent` הוא ה-API היחיד שקורא שורות לפי מספרן (0-based,
   * הטווח כולל, השורות מחוברות ב-<br>); `getBookContent` סופר תווים מתחילת
   * הספר. ספר חסר ושורה מחוץ לטווח מגיעים בכל הגרסאות כתוכן שמתחיל ב"שגיאה";
   * חריגה בצד אוצריא — כ-`error` של הפריט (`not_found`, ומ-0.9.98.2 גם
   * `forbidden` לספר שהמו"ל הגביל).
   */
  async readPassage(name, from, section) {
    let end = from + PREVIEW_LINES - 1;
    if (section) end = Math.min(end, sectionEnd(await this.tocOf(name), from));
    const data = await this.call('library.getLinkContent', {
      links: [{ targetTitle: name, targetLine: from, targetLineEnd: end }]
    });
    const item = data && Array.isArray(data.items) ? data.items[0] : null;
    const content = item && typeof item.content === 'string' ? item.content : '';
    if (/^שגיאה: אינדקס מחוץ לטווח/.test(content)) return { fail: 'end' };
    if (/^שגיאה: (הספר|הקובץ) לא נמצא/.test(content)) return { fail: 'missing' };
    if (!item || item.error || !content.trim() || /^שגיאה(:| בטעינת)/.test(content)) {
      return { fail: 'error' };
    }
    return { html: content, next: end + 1 };
  },

  /* ------------------------------------------------------- תוכן אישי (§16) */

  async addPersonal(item) {
    const row = Object.assign({
      id: 'p-' + Date.now().toString(36) + '-' + Math.floor(Math.random() * 1000),
      createdAt: new Date().toISOString(),
      kind: 'book',
      title: '',
      bookId: '',
      ref: '',
      url: '',
      token: '',
      note: '',
      links: []
    }, item);
    this.personal.push(row);
    await this.savePersonal();
    return row;
  },

  async updatePersonal(id, patch) {
    const row = this.personal.find((p) => p.id === id);
    if (!row) return null;
    Object.assign(row, patch);
    await this.savePersonal();
    return row;
  },

  async removePersonal(id) {
    this.personal = this.personal.filter((p) => p.id !== id);
    await this.savePersonal();
  },

  /* ----------------------------------------------- ניקוי שורות מהאחסון */

  KINDS: ['book', 'doc', 'file', 'link'],

  /**
   * שורת תוכן אישי או הצעה כפי שהקוד מצפה לה, או null אם אין מה להציל.
   *
   * הטופס בתוסף מייצר שורות תקינות; מה שלא — הוא גיבוי שנערך ביד ויובא, או
   * אחסון שנפגם. הקוד מניח בכל מסך ש-`links` הוא מערך של אובייקטים, ושורה
   * אחת שמפרה את זה זורקת בכל ציור מהעלייה ואילך — בלי דרך למחוק אותה, כי
   * גם מסך "התוכן שלי" נופל. לכן הבדיקה כאן, פעם אחת, בכניסה.
   *
   * שדות שאינם מוכרים נשמרים כמו שהם (גרסה עתידית עשויה להשתמש בהם); שדות
   * מוכרים מקבלים את הסוג הנכון או ריק. כתובת שאינה http/https נמחקת — היא
   * נשלחת ל-app.openUrl, וזו לא דרך להריץ סכימות אחרות.
   */
  sanitizeRow(row) {
    if (!row || typeof row !== 'object' || Array.isArray(row)) return null;
    if (typeof row.id !== 'string' || !row.id) return null;
    const str = (v) => (typeof v === 'string' ? v : '');
    const out = Object.assign({}, row, {
      title: str(row.title),
      bookId: str(row.bookId),
      ref: str(row.ref),
      url: /^https?:\/\//i.test(str(row.url)) ? row.url : '',
      token: str(row.token),
      fileName: str(row.fileName),
      note: str(row.note),
      author: str(row.author),
      links: (Array.isArray(row.links) ? row.links : [])
        .filter((l) => l && typeof l === 'object' &&
          typeof l.moed === 'string' && typeof l.group === 'string' &&
          typeof l.type === 'string')
        // חנוכה/sugyot בוטלה ב-0.17.6: שורה אישית שנשמרה תחתיה עוברת ל"הדלקת הנרות".
        .map((l) => ({ moed: l.moed, type: l.type,
          group: (l.moed === 'chanuka' && l.group === 'sugyot') ? 'nerot' : l.group }))
    });
    // הצעה למאגר אין לה kind; שורה אישית עם kind לא מוכר נפתחת כקישור.
    if ('kind' in row && this.KINDS.indexOf(row.kind) === -1) out.kind = 'link';
    return out;
  },

  sanitizeRows(rows) {
    if (!Array.isArray(rows)) return [];
    return rows.map((r) => this.sanitizeRow(r)).filter(Boolean);
  },

  /* --------------------------------------------------- הצעה למאגר (§18) */

  async addSuggestion(item) {
    const row = Object.assign({
      id: 's-' + Date.now().toString(36) + '-' + Math.floor(Math.random() * 1000),
      createdAt: new Date().toISOString()
    }, item);
    this.suggestions.push(row);
    await this.saveSuggestions();
    return row;
  },

  async removeSuggestion(id) {
    this.suggestions = this.suggestions.filter((s) => s.id !== id);
    await this.saveSuggestions();
  },

  /* ------------------------------------------------- הודעת עדכון (§22) */

  /** האם המאגר המצורף חדש ממה שהמשתמש כבר ראה — כלומר התוסף עצמו עודכן. */
  hasUnseenUpdate() {
    const rev = this.central && this.central.revision;
    return !!rev && rev !== this.settings.lastSeenRevision;
  },

  /* --------------------------------------------------------- חיפוש (§14) */

  /**
   * חיפוש על כל המאגר, ולא בתוך המועד הפתוח. כל מקור מוחזר עם הקשרים
   * שהתאימו, כדי שהתוצאה תוכל להראות "פסח → ליל הסדר → הלכה" ולא רק כותרת.
   */
  search(queryText, filters) {
    const q = normalizeSearch(queryText);
    const terms = q ? searchTerms(q) : [];
    const f = filters || {};
    // כל מסנן לבדו הוא שאלה לגיטימית, גם "השכבה" — "רק התוכן שלי" בלי מילה.
    if (!q && !f.moed && !f.group && !f.topic && !f.type && !f.kind && !f.origin) {
      return [];
    }

    /* חיפוש רך (§14): כל מילה מותאמת לפי גזע — "לקבור" מוצא "קבורת",
       "סוכה" מוצאת "סוכות" — מילות שאלה אינן נספרות, ומספיק שרוב המשקל
       נמצא. "האם מותר לקבור ביו״ט" מוצא "קבורת מת ביו״ט ראשון ושני".

       המקורות המרכזיים נמדדים דרך אינדקס הפוך שנבנה פעם אחת: צורה → מי
       מכיל אותה, בנפרד לטקסט של המקור (נידון, כותרת, סימן, הערה) ולשמות
       ההקשר (עניין, מועד, קבוצה). מקור אישי — מעטים ומשתנים — נמדד ישירות. */
    const all = this.allSources();
    const n = this._centralCopy ? this._centralCopy.list.length : 0;
    let ownW = null, ctxW = null, total = 0;
    if (terms.length) {
      const idx = this.searchIndex();
      ownW = new Float64Array(n);
      ctxW = new Float64Array(n);
      terms.forEach((t) => {
        total += t.weight;
        const own = this.searchHits(idx.own, t);
        const ctx = this.searchHits(idx.ctx, t);
        if (!own.size && !ctx.size) {
          /* מילה שאף צורה שלה אינה במאגר — חלק ממילה, או שגיאת הקלדה
             שחלקה נכון: "סוכ" — נבדקת כתת-מחרוזת, כמו פעם. */
          for (let i = 0; i < n; i++) {
            if (this.searchText(all[i]).indexOf(t.word) !== -1) own.add(i);
            else if (this.searchContext(all[i]).indexOf(t.word) !== -1) ctx.add(i);
          }
        }
        own.forEach((i) => { ownW[i] += t.weight; });
        ctx.forEach((i) => { if (!own.has(i)) ctxW[i] += t.weight; });
      });
    }
    const need = total * 0.75;

    const out = [];
    all.forEach((s, i) => {
      const links = (s.links || []).filter((l) =>
        (!f.moed  || l.moed  === f.moed) &&
        (!f.group || l.group === f.group) &&
        (!f.topic || l.topic === f.topic) &&
        (!f.type  || l.type  === f.type));
      if (links.length === 0) return;
      if (f.kind && this.kindGroup(s) !== f.kind) return;
      if (f.origin === 'personal' && !s.personal) return;
      if (f.origin === 'central' && s.personal) return;

      let rank = 0, own = 0;
      if (terms.length) {
        let ctx = 0;
        if (i < n && !s.personal) {
          own = ownW[i];
          ctx = ctxW[i];
        } else {
          const ov = searchVariantsOf(this.searchText(s));
          const cv = searchVariantsOf(this.searchContext(s));
          terms.forEach((t) => {
            if (this.searchTermIn(ov, this.searchText(s), t)) own += t.weight;
            else if (this.searchTermIn(cv, this.searchContext(s), t)) ctx += t.weight;
          });
        }
        if (own + ctx < need) return;
        /* הדירוג: מילה בטקסט המקור שווה כפליים ממילה בשם המועד או הקבוצה,
           והשאילתה כולה כרצף בטקסט המקור מוסיפה עוד. כך "קבורת מת" מעלה
           קודם את הסעיפים שדנים בזה, ורק אחריהם את כל מה שמשויך לקבוצה
           בשם דומה. */
        rank = own * 2 + ctx + (own >= total && this.searchText(s).indexOf(q) !== -1 ? 1 : 0);
      }
      out.push({ source: s, links: links, rank: rank, own: own > 0 });
    });
    /* מיון יציב: בתוך אותו דירוג נשמר סדר המאגר — שהוא סדר הציון בתוך
       כל עניין — ולכן אותו חיפוש מחזיר תמיד אותו סדר. */
    if (terms.length) {
      out.forEach((r, i) => { r.i = i; });
      out.sort((a, b) => (b.rank - a.rank) || (a.i - b.i));
      out.forEach((r) => { delete r.i; });
    }
    return out;
  },

  /** המקורות המרכזיים (לפי מקומם ברשימה) שאחת מצורות המילה נמצאת בהם. */
  searchHits(map, term) {
    const hits = new Set();
    term.variants.forEach((v) => {
      const list = map.get(v);
      if (list) list.forEach((i) => hits.add(i));
    });
    return hits;
  },

  /** האם מילה אחת נמצאת בקבוצת הצורות של טקסט — או, כנסיגה, כתת-מחרוזת בו. */
  searchTermIn(variants, text, term) {
    let found = false;
    term.variants.forEach((v) => { if (variants.has(v)) found = true; });
    return found || text.indexOf(term.word) !== -1;
  },

  /**
   * האינדקס ההפוך של המקורות המרכזיים: צורה → רשימת מקומות ברשימה. נבנה
   * בחיפוש הראשון ונשמר על ההעתק המרכזי, כך שהוא מתחלף יחד איתו.
   */
  searchIndex() {
    const c = this._centralCopy;
    if (!c) return { own: new Map(), ctx: new Map() };
    if (c.index) return c.index;
    const own = new Map(), ctx = new Map();
    const add = (map, variants, i) => {
      variants.forEach((v) => {
        const list = map.get(v);
        if (list) list.push(i); else map.set(v, [i]);
      });
    };
    /* שמות ההקשר חוזרים על עצמם — כאלפיים צירופים שונים לשנים-עשר אלף
       מקורות — ולכן הצורות שלהם מחושבות פעם אחת לכל צירוף. */
    const ctxVariants = new Map();
    c.list.forEach((s, i) => {
      add(own, searchVariantsOf(this.searchText(s)), i);
      const ct = this.searchContext(s);
      let cv = ctxVariants.get(ct);
      if (!cv) { cv = searchVariantsOf(ct); ctxVariants.set(ct, cv); }
      add(ctx, cv, i);
    });
    c.index = { own: own, ctx: ctx };
    return c.index;
  },

  /** הטקסט הקבוע של המקור, מנורמל לחיפוש — מהמטמון למקור מרכזי, ישירות למקור אישי. */
  searchText(s) {
    const text = () =>
      normalizeSearch([s.nidon, s.title, s.author, s.bookId, s.ref, s.note].join(' '));
    const c = this._centralCopy;
    if (s.personal || !c) return text();
    if (!c.hay) c.hay = new Map();
    let h = c.hay.get(s);
    if (h === undefined) {
      h = text();
      c.hay.set(s, h);
    }
    return h;
  },

  /**
   * שמות ההקשר של המקור — העניין, המועד והקבוצה של כל קשר — מנורמלים
   * לחיפוש. למקור מרכזי מהמטמון; למקור אישי, שהקשריו משתנים במקום, ישירות.
   */
  searchContext(s) {
    const names = () => {
      const seen = {};
      const parts = [];
      (s.links || []).forEach((l) => {
        const m = this.moedById(l.moed);
        const g = this.groupById(l.moed, l.group);
        const t = l.topic ? this.topicById(l.topic) : null;
        [m && m.name, g && g.name, t && t.name].forEach((nm) => {
          if (nm && !seen[nm]) { seen[nm] = true; parts.push(nm); }
        });
      });
      return normalizeSearch(parts.join(' '));
    };
    const c = this._centralCopy;
    if (s.personal || !c) return names();
    if (!c.ctx) c.ctx = new Map();
    let h = c.ctx.get(s);
    if (h === undefined) {
      h = names();
      c.ctx.set(s, h);
    }
    return h;
  },

  /** קיבוץ סוגי המקור לשלוש הקבוצות שהמשתמש חושב עליהן: ספרים, מסמכים, מקוון. */
  kindGroup(s) {
    if (s.kind === 'book') return 'books';
    if (s.kind === 'doc' || s.kind === 'file') return 'docs';
    return 'online';
  },

  /** האם המקור דורש אינטרנט — ולכן מוסתר במצב לא מקוון (§8, §23). */
  isOnlineOnly(s) {
    return s.kind === 'link' || s.kind === 'doc';
  }
};
