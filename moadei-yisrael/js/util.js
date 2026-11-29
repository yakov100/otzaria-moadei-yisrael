/* ---------------------------------------------------------------------------
   עזרים משותפים. אין כאן קריאות ל-Otzaria — רק פונקציות טהורות.
--------------------------------------------------------------------------- */

'use strict';

/**
 * הימלטות טקסט לפני שהוא נכנס ל-innerHTML.
 *
 * כל מה שלא הוקלד בקבצים האלה הוא לא אמון: שמות ספרים מהספרייה, שמות קבצים
 * שהמשתמש בחר, וכל מה שירד מהרשת בעדכון המאגר. התוסף הזה מציג את שלושתם.
 *
 * החלפה מפורשת ולא textContent→innerHTML: הסריאליזציה של הדפדפן ממלטת
 * סוגריים משולשים ואמפרסנד בלבד ומשאירה גרשיים כמו שהם. אותו טקסט נכנס כאן
 * גם לתוך תכונות — data-src, data-url, value של תיבת החיפוש — ושם גרש אחד
 * סוגר את התכונה ופותח אחרת. גרש בודד ממולט גם הוא, כדי שהפונקציה תהיה
 * נכונה בכל הקשר ולא רק בגרשיים כפולים.
 */
function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/* תגיות העיצוב ששורת ספר רשאית להביא לתצוגה המקדימה, ומה שנזרק עם תוכנו. */
const BOOK_INLINE_TAGS = new Set(['B', 'STRONG', 'I', 'EM', 'U', 'BIG', 'SMALL', 'SUP', 'SUB']);
const BOOK_HEAD_TAGS = new Set(['H1', 'H2', 'H3', 'H4', 'H5', 'H6']);
const BOOK_DROP_TAGS = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'IFRAME', 'OBJECT', 'EMBED',
  'NOSCRIPT', 'TITLE', 'TEXTAREA', 'SELECT']);
// תגיות בלוק שהטקסט שלהן נשאר, עם רווח סביבו — בלעדיו "<p>א</p><p>ב</p>" הוא "אב".
const BOOK_BLOCK_TAGS = new Set(['P', 'DIV', 'LI', 'TR', 'TD', 'TH', 'BLOCKQUOTE', 'SECTION',
  'ARTICLE', 'DT', 'DD']);

/**
 * טקסט של ספר כ-HTML שמותר להכניס ל-innerHTML.
 *
 * שורות ספר הן HTML — כותרת ב-h2, הדגשות, <br> — והן מגיעות מהספרייה, גם
 * מספרים אישיים שהמשתמש הוסיף, כלומר מכל קובץ שהוא. לכן הן אינן נכנסות כמו
 * שהן: הן מפורקות בתוך <template>, שבו שום סקריפט אינו רץ ושום תמונה אינה
 * נטענת, ונבנות מחדש — טקסט ממולט, ותגיות עיצוב מהרשימה בלי אף מאפיין.
 * כותרת הופכת לשורה מודגשת; קישור, תמונה וכל השאר — לטקסט שבתוכם בלבד.
 */
function bookHtml(raw) {
  const tpl = document.createElement('template');
  tpl.innerHTML = String(raw == null ? '' : raw);
  const walk = (node) => {
    let out = '';
    node.childNodes.forEach((n) => {
      if (n.nodeType === 3) { out += esc(n.nodeValue); return; }
      // באותיות גדולות: תגית בתוך <svg> נשארת באותיות קטנות, גם <script>.
      const tag = n.nodeType === 1 ? n.tagName.toUpperCase() : '';
      if (!tag || BOOK_DROP_TAGS.has(tag)) return;
      if (tag === 'BR') { out += '<br>'; return; }
      const inner = walk(n);
      if (BOOK_INLINE_TAGS.has(tag)) out += '<' + tag.toLowerCase() + '>' + inner + '</' + tag.toLowerCase() + '>';
      else if (BOOK_HEAD_TAGS.has(tag)) out += '<strong class="pv-head">' + inner + '</strong>';
      else if (BOOK_BLOCK_TAGS.has(tag)) out += ' ' + inner + ' ';
      else out += inner;
    });
    return out;
  };
  return walk(tpl.content);
}

/**
 * תאריך לועזי מקומי כ-YYYY-MM-DD.
 *
 * לא toISOString().slice(0,10) — הוא מחזיר UTC, ובישראל מ-2:00 בלילה זה כבר
 * המחרת. toISOString נשאר נכון לחותמות זמן (מתי נוספה שורה, מתי היה עדכון).
 */
function localDateStr(d) {
  d = d || new Date();
  return d.getFullYear() + '-' +
    String(d.getMonth() + 1).padStart(2, '0') + '-' +
    String(d.getDate()).padStart(2, '0');
}

/* ------------------------------------------------------- מספרים עבריים */

const GEMATRIA_UNITS = ['', 'א', 'ב', 'ג', 'ד', 'ה', 'ו', 'ז', 'ח', 'ט'];
const GEMATRIA_TENS  = ['', 'י', 'כ', 'ל', 'מ', 'נ', 'ס', 'ע', 'פ', 'צ'];

/**
 * מספר יום בחודש כאות עברית. ט״ו וט״ז נכתבים כך ולא יה/יו, וזו כל הסיבה
 * שהפונקציה קיימת במקום חיבור פשוט של אותיות.
 */
function hebrewDay(n) {
  if (n < 1 || n > 30) return String(n);
  if (n === 15) return 'ט״ו';
  if (n === 16) return 'ט״ז';
  if (n === 30) return 'ל׳';
  const tens = Math.floor(n / 10);
  const units = n % 10;
  const letters = GEMATRIA_TENS[tens] + GEMATRIA_UNITS[units];
  return letters.length > 1
    ? letters.slice(0, -1) + '״' + letters.slice(-1)
    : letters + '׳';
}

/**
 * שמות החודש שאוצריא עשויה להחזיר, מנורמלים לצורה שהמאגר משתמש בה.
 * חשוון/מרחשוון וסיון/סיוון נכתבים בשתי הצורות, ואדר בשנה מעוברת מגיע
 * כאדר א׳/אדר ב׳ — שלושת המקרים האלה שוברים השוואת מחרוזות תמימה.
 */
function normalizeMonthName(name) {
  if (!name) return '';
  let m = String(name).trim().replace(/[׳'"״]/g, '');
  if (m === 'מרחשוון' || m === 'מרחשון' || m === 'חשון') return 'חשוון';
  if (m === 'סיון') return 'סיוון';
  if (m === 'אדר א' || m === 'אדר ב' || m === 'אדר1' || m === 'אדר2') return 'אדר';
  if (m === 'אדר I' || m === 'אדר II') return 'אדר';
  return m;
}

/**
 * ראשי תיבות של המועדים שנכתבים בספרים בקיצור ונחפשים במילים מלאות, או
 * להפך. ההרחבה נעשית לפני הסרת הגרשיים, כי הגרשיים הם מה שמבדיל "יו״ט"
 * מרצף אותיות מקרי. הקיצור חייב לעמוד כמילה — לכל היותר שתי אותיות שימוש
 * לפניו ("ביו״ט", "וביו״ט", "לר״ח") — אחרת "מהר״ח" היה נפרש לראש חודש.
 */
const SEARCH_ABBREVIATIONS = [
  ['עיו["\']ט', 'ערב יום טוב'],
  ['יו["\']ט', 'יום טוב'],
  ['יוה["\']כ|יו["\']כ|יוהכ["\']פ', 'יום הכפורים'],
  ['ר["\']ה', 'ראש השנה'],
  ['חוה["\']מ|חה["\']מ', 'חול המועד'],
  ['ר["\']ח', 'ראש חודש'],
  ['ת["\']ב', 'תשעה באב'],
  ['בי?המ["\']ק', 'בית המקדש'],
  ['ביהכנ["\']ס|בהכנ["\']ס|ביהכ["\']נ', 'בית הכנסת']
].map((a) => [new RegExp('(^|[^א-ת])(ו?[בלמשהכ]|ו)?(?:' + a[0] + ')(?![א-ת])', 'g'),
  (m, b, pre) => b + (pre || '') + a[1]]);

/**
 * נרמול טקסט לחיפוש: בלי ניקוד, בלי גרשיים, בלי פיסוק ובלי רווחים כפולים.
 * גרשיים כפולים ('' ו-״) מתאחדים ל-" לפני הכול, כי כך מקלידים "יו''ט"
 * במקלדת רגילה. ראשי תיבות נפרשים למילים, ו"כיפור" ו"כפור" מתאחדים לכתיב
 * אחד — שני הצדדים של ההשוואה עוברים את אותו נרמול, ולכן כל צורה מוצאת
 * כל צורה.
 */
function normalizeSearch(s) {
  let t = String(s == null ? '' : s)
    .replace(/[\u0591-\u05C7]/g, '')
    .replace(/''|״|“|”/g, '"')
    .replace(/[׳‘’`]/g, "'");
  SEARCH_ABBREVIATIONS.forEach((a) => { t = t.replace(a[0], a[1]); });
  return t
    .replace(/['"]/g, '')
    .replace(/[,.;:!?()[\]{}<>\/\\|־–—\-]+/g, ' ')
    .replace(/כיפור/g, 'כפור')
    .replace(/\s+/g, ' ')
    .trim();
}

/* ------------------------------------------------- חיפוש רך: מילים וגזעים */

/**
 * מילים שאינן אומרות דבר על הנושא: מילות שאלה, מילות יחס וכינויים. "האם
 * מותר לקבור ביו״ט" צריך למצוא את "קבורת מת ביו״ט", ו"האם" לא נמצא בשום
 * נידון. מילה כזאת נשקלת אפס — אלא אם כל השאילתה עשויה ממילים כאלה.
 */
const SEARCH_STOP = new Set(('האם מה מי איך כיצד מדוע למה מתי איפה היכן אם של את על אל עם ' +
  'כל גם רק או אבל לא אין יש זה זו זאת הוא היא הם הן אני אנחנו אתה אתם כן כמו לפי ' +
  'בין אחר אחרי לפני תחת אצל כדי בלי ללא עד מן כש מפני משום בגלל אז שם פה כאן ' +
  'איזה איזו אילו ועוד וכו ככה כך לכן ולכן אף אפילו שוב עוד יותר פחות מאוד הרבה ' +
  'מעט דבר דברים ענין עניין בענין בעניין').split(' '));

/**
 * מילים שכיחות בכל שאלה הלכתית ולכן מבדילות מעט: "מותר", "דין", "טעם".
 * הן נשקלות חצי — נספרות כשהן נמצאות, אבל אינן מפילות תוצאה כשאינן.
 */
const SEARCH_WEAK = new Set(('מותר אסור צריך חייב פטור אפשר רשאי ראוי נכון מצוה מצווה ' +
  'דין דיני הדין בדין הלכה הלכות טעם טעמי ביאור גדר גדרי שיטת שיטה דעת מחלוקת ' +
  'חיוב איסור היתר פטור חובת ביום בליל ליל יום ימי זמן סדר מנהג מנהגי ברכת ברכה').split(' '));

/** אותיות השימוש שמשתמש ומחבר מצרפים למילה, ואחת או שתיים מהן נקלפות. */
const SEARCH_PREFIXES = ['ו', 'ב', 'ל', 'ה', 'ש', 'כ', 'מ',
  'וב', 'ול', 'וה', 'וש', 'וכ', 'ומ', 'שב', 'של', 'שה', 'כש', 'מה', 'לכ', 'שכ', 'בה', 'לה'];

/** סיומות נטייה שנקלפות כדי להגיע לגזע: "קבורת" → "קבור", "סוכות" → "סוכ". */
const SEARCH_SUFFIXES = ['ותיהם', 'ותיו', 'ותיה', 'יהם', 'יהן', 'ות', 'ים', 'ין', 'יה', 'יו',
  'תו', 'תה', 'נו', 'כם', 'הם', 'הן', 'יות', 'ה', 'ת', 'י', 'ו', 'ם', 'ן'];

const SEARCH_FINALS = { 'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ' };

/**
 * כל הצורות שמילה אחת יכולה להיות שווה להן: המילה עצמה, בלי אותיות שימוש,
 * בלי סיומת נטייה, ושלד בלי אימות הקריאה שבאמצע. שני הצדדים — השאילתה
 * והטקסט — עוברים את אותה פריסה, והתאמה היא חיתוך לא ריק: "לקבור" נותן
 * {לקבור, קבור, קבר, לקבר} ו"קבורת" נותן {קבורת, קבור, קבר}. גזע קצר משלוש
 * אותיות אינו נוצר, כדי ש"מצות" לא תהיה "מצ" ותמצא הכול.
 *
 * `loose` הוא צד הטקסט: שם מותר גם גזע של שתי אותיות, כדי ש"שמת" ו"מתים"
 * ייתנו "מת" והשאילתה "מת" תמצא אותם. בשאילתה עצמה לא — "שבת" לא תהפוך
 * ל"בת" ותמצא כל בת.
 */
const SEARCH_VARIANT_CACHE = new Map();

function searchVariants(word, loose) {
  /* 213 אלף מילים במאגר, אבל רק כ-15 אלף שונות: המטמון הופך את בניית
     האינדקס מכמה שניות לכמה מאות אלפיות. המערך המוחזר משותף — לא לשנות. */
  const key = (loose ? '~' : '=') + word;
  const hit = SEARCH_VARIANT_CACHE.get(key);
  if (hit) return hit;
  const min = loose ? 2 : 3;
  const w = word.replace(/[ךםןףץ]/g, (ch) => SEARCH_FINALS[ch]);
  const out = new Set([w]);
  const bases = [w];
  SEARCH_PREFIXES.forEach((p) => {
    const need = p.length === 1 ? min : 3;
    if (w.length - p.length >= need && w.indexOf(p) === 0) bases.push(w.slice(p.length));
  });
  const skeleton = (x) => {
    if (x.length < 4) return '';
    const mid = x.slice(1, -1).replace(/[וי]/g, '');
    return mid.length + 2 >= 3 && mid.length + 2 < x.length ? x[0] + mid + x[x.length - 1] : '';
  };
  bases.forEach((b) => {
    out.add(b);
    const sk = skeleton(b);
    if (sk) out.add(sk);
    SEARCH_SUFFIXES.forEach((sfx) => {
      const n = b.length - sfx.length;
      if (n >= min && b.lastIndexOf(sfx) === n) {
        const stem = b.slice(0, n);
        out.add(stem);
        const sk2 = skeleton(stem);
        if (sk2) out.add(sk2);
      }
    });
  });
  const arr = Array.from(out);
  SEARCH_VARIANT_CACHE.set(key, arr);
  return arr;
}

/** המילים של טקסט מנורמל. */
function searchWords(text) {
  return text ? text.split(' ').filter(Boolean) : [];
}

/** כל הצורות של כל המילים בטקסט מנורמל, בקבוצה אחת — זה מה שנשמר לכל מקור. */
function searchVariantsOf(text) {
  const out = new Set();
  searchWords(text).forEach((w) => { searchVariants(w, true).forEach((v) => out.add(v)); });
  return out;
}

/**
 * מילות השאילתה עם משקלן: מילת שאלה אפס, מילה שכיחה חצי, מילה רגילה אחד.
 * מילות האפס נשמטות — אלא אם לא נשאר כלום, ואז כולן נחשבות רגילות.
 */
function searchTerms(q) {
  const words = searchWords(q);
  const terms = words
    .filter((w) => !SEARCH_STOP.has(w))
    .map((w) => ({ word: w, weight: SEARCH_WEAK.has(w) ? 0.5 : 1, variants: searchVariants(w) }));
  if (terms.length) return terms;
  return words.map((w) => ({ word: w, weight: 1, variants: searchVariants(w) }));
}

/**
 * כמה מהמשקל הכולל צריך להימצא כדי שמקור ייחשב תוצאה. שלושה רבעים: במילה
 * או שתיים — הכול; בארבע מילים — שלוש. "האם מותר לקבור ביו״ט" הוא
 * {מותר ½, לקבור 1, יום 1, טוב 1} = 3½, ונדרש 2⅝ — "קבורת מת ביו״ט" נותן 3.
 */
function searchNeeded(terms) {
  const total = terms.reduce((n, t) => n + t.weight, 0);
  return total * 0.75;
}

/** מיזוג רדוד של ברירות מחדל עם מה שנשמר, כשהשמור מנצח. */
function mergeDefaults(defaults, stored) {
  const out = Object.assign({}, defaults);
  if (stored && typeof stored === 'object') {
    Object.keys(stored).forEach((k) => {
      if (stored[k] !== undefined) out[k] = stored[k];
    });
  }
  return out;
}
