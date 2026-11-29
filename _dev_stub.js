/* ---------------------------------------------------------------------------
   מדמה את window.Otzaria בדפדפן, לצורך תצוגה מקדימה בלבד.
   מוחרג מהארכיון ב-.otzignore ואינו מגיע להתקנה של משתמש.

   התשובות כאן הן בצורה שהתיעוד מבטיח, כולל המעטפה { success, data } — מה
   שנבדק כאן הוא שהתוסף מצייר, מנווט וכותב, ולא שאוצריא עונה נכון.
--------------------------------------------------------------------------- */

'use strict';

(function () {
  const listeners = {};

  /* ---------------------------------------------------------------------
     פרמטרים מה-URL. התצוגה המקדימה אינה זקוקה להם, אבל עמודי הבדיקה כן:
     חבילה שרצה תמיד בט״ז בניסן בודקת מסלול אחד מתוך שנה שלמה, וזיהוי המועד
     הוא בדיוק המקום שבו יום אחד קובע מה מוצג. לכן התאריך, מצב הקישוריות
     והאחסון ניתנים להזזה מבחוץ:

       ?hmonth=תשרי&hday=10   — התאריך העברי שהמארח ידווח עליו
       ?holidays=יום כיפור    — השמות שאוצריא מחזירה ב-holidays (מופרדים בפסיק).
                                תאריך בלי holidays = אין חגים, ולא ברירת המחדל
       ?offline=1             — אין רשת: המקוון נעלם
       ?persist=1             — האחסון נשמר ב-localStorage ושורד רענון של הדף

     בלי persist האחסון הוא בזיכרון בלבד, כמו שהיה: רענון מנקה הכול, וזו
     ברירת המחדל הנכונה לתצוגה מקדימה שאיש אינו רוצה שתצבור מצב.
  --------------------------------------------------------------------- */
  const Q = new URLSearchParams(location.search);
  const PERSIST = Q.get('persist') === '1';
  const OFFLINE = Q.get('offline') === '1';

  // ספרים שנחשבים "מותקנים". השמות הם כפי שהם בספריית אוצריא עצמה —
  // "שולחן ערוך, אורח חיים" עם פסיק, והרמב"ם מפוצל לפי קבוצות הלכות — כדי
  // שהתצוגה המקדימה תיכשל בדיוק במקומות שבהם האפליקציה נכשלת. "ספר התודעה"
  // חסר בכוונה, וכך אפשר לראות את שני המצבים במסך אחד.
  const INSTALLED = [
    'שולחן ערוך, אורח חיים', 'משנה ברורה',
    'משנה תורה, הלכות שופר וסוכה ולולב', 'משנה תורה, הלכות תשובה',
    'פסחים', 'סוכה', 'ראש השנה', 'יומא', 'מגילה', 'תענית', 'שבת',
    'אסתר', 'רות', 'איכה', 'קהלת', 'שפת אמת'
  ];
  // אורכו של כל ספר מותקן, לתצוגה המקדימה (library.getLinkContent). השורה
  // הגבוהה ביותר במאגר בספרים האלה היא כ-5,550.
  const STUB_LINES = 8000;

  /* האחסון של המארח. persist מגבה אותו ב-localStorage תחת קידומת משלו, כדי
     שעמוד בדיקה יוכל לרענן את התוסף ולבדוק מה שרד — וכדי ששתי חבילות שרצות
     זו לצד זו לא ידרכו זו על נתוני זו דרך אותם מפתחות. */
  const PREFIX = 'otzstub:';
  const mem = {};
  const store = {
    has(k) {
      return PERSIST ? localStorage.getItem(PREFIX + k) !== null
                     : Object.prototype.hasOwnProperty.call(mem, k);
    },
    get(k) {
      if (!PERSIST) return mem[k];
      const raw = localStorage.getItem(PREFIX + k);
      return raw === null ? null : JSON.parse(raw);
    },
    set(k, v) {
      if (PERSIST) localStorage.setItem(PREFIX + k, JSON.stringify(v));
      else mem[k] = v;
    },
    clear() {
      if (!PERSIST) { Object.keys(mem).forEach((k) => delete mem[k]); return; }
      Object.keys(localStorage)
        .filter((k) => k.indexOf(PREFIX) === 0)
        .forEach((k) => localStorage.removeItem(k));
    }
  };

  /* התאריך העברי שהמארח מדווח עליו. ברירת המחדל היא ט״ז בניסן — יום שיש בו
     מועד, כדי שהתצוגה המקדימה תראה את הבאנר ולא מסך בלי מועד נוכחי. */
  const jewish = {
    year: 5787, month: 1, day: 16, monthName: 'ניסן',
    isLeapYear: false, isShabbat: false,
    holidays: [{ text: 'פסח', kind: 'yomTov' }]
  };
  if (Q.get('hmonth')) jewish.monthName = Q.get('hmonth');
  if (Q.get('hday')) jewish.day = Number(Q.get('hday'));
  /* "פסח" שייך לט״ז בניסן ולא לכל תאריך שיבקשו. מי שמזיז את התאריך בלי לומר
     אילו חגים חלים בו מקבל רשימה ריקה — אוצריא לא תדווח על פסח בי׳ בתשרי.
     כל עוד שמות החגים רק סידרו את מה שחלונות התאריכים כבר מצאו, השארית הזאת
     נבלעה בשקט; מאז ששם זהה לשם מועד מוסיף אותו גם מחוץ לחלון (צום שנדחה),
     היא הציגה פסח ביום כיפור. */
  if ((Q.get('hmonth') || Q.get('hday')) && Q.get('holidays') === null) {
    jewish.holidays = [];
  }
  if (Q.get('holidays') !== null) {
    jewish.holidays = (Q.get('holidays') || '').split(',')
      .map((t) => t.trim()).filter(Boolean)
      .map((t) => ({ text: t, kind: 'yomTov' }));
  }

  /* תשובה קבועה ל-ui.showConfirm, ורישום של מה שנשאל. null = כמו דפדפן. */
  let confirmAnswer = null;
  const asked = [];

  /* הדיווחים שנשלחו ב-feedback.report, ומה שאוצריא "עונה". אוצריא מציגה
     דיאלוג אישור משלה; כאן הוא מדומה בתשובה קבועה ('sent' כברירת מחדל). */
  const reports = [];
  let reportAnswer = 'sent';
  let hasEmail = false;

  const HANDLERS = {
    'app.getInfo': () => ({ version: '0.9.97', platform: 'windows' }),
    'app.getConnectivity': () => ({
      isOfflineMode: OFFLINE, hasNetwork: !OFFLINE, isOnline: !OFFLINE
    }),
    'app.openUrl': (p) => { console.log('[stub] openUrl', p.url); return true; },

    'calendar.getJewishDate': () => JSON.parse(JSON.stringify(jewish)),

    'library.findBooks': (p) => {
      const q = String(p.query || '');
      return INSTALLED.filter((b) => b.indexOf(q) !== -1 || q.indexOf(b) !== -1)
        .map((b) => ({ bookId: b, title: b, topics: [] }));
    },

    // כמו אצל אוצריא: זהות שאינה קיימת מוחזרת null, וכך גם זהות עמומה. שמות
    // ה-AMBIGUOUS כאן מדמים מסכת שקיימת גם בספרייה וגם כסריקה אישית — המצב
    // שמכריח את התוסף לאמת שם שלא נפתר בחיפוש כותרות לפני שהוא מכריז "חסר".
    'library.resolveBooks': (p) => {
      const AMBIGUOUS = ['ראש השנה', 'פסחים', 'סוכה', 'שבת', 'תענית'];
      return (p.items || []).map((it) => {
        const name = String(it.bookId || '');
        if (AMBIGUOUS.indexOf(name) !== -1) return null;
        if (INSTALLED.indexOf(name) === -1) return null;
        return { id: 1, type: 'text', source: 'library', bookId: name, title: name };
      });
    },

    /* התצוגה המקדימה. כל ספר מותקן הוא STUB_LINES שורות: כל חמישים שורה
       כותרת של סימן, ושאר השורות אומרות את שם הספר ומספר השורה — כך שבדיקה
       רואה בדיוק מאיזו שורה עד איזו הקטע נקרא. כשל נראה כמו אצל אוצריא:
       תוכן שמתחיל ב"שגיאה" ולא שגיאה של הגשר. */
    'library.getLinkContent': (p) => ({
      items: (p.links || []).map((l) => {
        const name = String(l.targetTitle || '');
        if (INSTALLED.indexOf(name) === -1) return { content: 'שגיאה: הספר לא נמצא במסד הנתונים' };
        const from = l.targetLine;
        const to = Math.min(typeof l.targetLineEnd === 'number' ? l.targetLineEnd : from, STUB_LINES - 1);
        if (from >= STUB_LINES) return { content: 'שגיאה: אינדקס מחוץ לטווח' };
        const lines = [];
        for (let i = from; i <= to; i++) {
          lines.push(i % 50 === 0 ? '<h2>סימן ' + (i / 50 + 1) + '</h2>' : name + ' · שורה ' + i);
        }
        return { content: lines.join('<br>') };
      })
    }),
    'library.getBookToc': (p) => {
      if (INSTALLED.indexOf(String(p.bookId || '')) === -1) return [];
      const toc = [];
      for (let i = 0; i < STUB_LINES; i += 50) toc.push({ text: 'סימן ' + (i / 50 + 1), index: i, level: 1 });
      return toc;
    },
    // הפניה חופשית אינה נפתרת כאן; התוסף נופל לתוכן העניינים.
    'library.resolveRef': () => [],

    'reader.openBook': (p) => { console.log('[stub] openBook', p); return true; },
    'reader.openBookAtRef': (p) => { console.log('[stub] openBookAtRef', p); return true; },

    'storage.get': (p) => (store.has(p.key) ? store.get(p.key) : null),
    'storage.set': (p) => { store.set(p.key, p.value); return true; },

    'fs.pickUserFile': () => ({
      cancelled: false, token: 'tok-1', url: 'about:blank',
      name: 'שיעור לדוגמה.pdf', size: 1024, access: 'read'
    }),
    'fs.resolveFileUrl': () => ({ token: 'tok-1', url: 'about:blank', name: 'שיעור לדוגמה.pdf' }),

    'ui.showMessage': (p) => { console.log('[stub] message:', p.message); return true; },
    'ui.showSuccess': (p) => { console.log('[stub] success:', p.message); return true; },
    'ui.showWarning': (p) => { console.warn('[stub] warning:', p.message); return true; },
    'ui.showError':   (p) => { console.error('[stub] error:', p.message); return true; },
    // headless Edge מבטל כל דיאלוג מיד, ולכן window.confirm שם הוא תמיד "לא"
    // ומחיקה אינה נבדקת לעולם. answerConfirm קובע תשובה מראש; בלעדיה
    // ההתנהגות היא של דפדפן רגיל, שזה מה שהתצוגה המקדימה צריכה.
    'feedback.report': (p) => {
      reports.push(JSON.parse(JSON.stringify(p)));
      console.log('[stub] report', p);
      return reportAnswer;
    },
    'feedback.hasReporterEmail': () => hasEmail,

    'ui.showConfirm': (p) => {
      asked.push(String(p.message || ''));
      return confirmAnswer === null ? window.confirm(p.message) : confirmAnswer;
    }
  };

  window.Otzaria = {
    call(method, payload) {
      if (!HANDLERS[method]) {
        console.warn('[stub] אין מטפל ל-' + method);
        return Promise.resolve({
          success: false,
          error: { code: 'unsupported', message: 'stub', category: 'unsupported' }
        });
      }
      return Promise.resolve({ success: true, data: HANDLERS[method](payload || {}) });
    },

    on(event, cb) {
      (listeners[event] = listeners[event] || []).push(cb);
    },

    emit(event, payload) {
      (listeners[event] || []).forEach((cb) => cb(payload));
    }
  };

  /* ידית לעמודי הבדיקה: ניקוי האחסון, ותשובה קבועה לשאלות אישור.
     אינה בשימוש בתצוגה המקדימה עצמה. */
  window.__stub = {
    /** מה שנשאל ב-ui.showConfirm, לפי הסדר. */
    asked: asked,
    answerConfirm(v) { confirmAnswer = v; },
    /** מה שנשלח ב-feedback.report, לפי הסדר. */
    reports: reports,
    answerReport(v) { reportAnswer = v; },
    setReporterEmail(v) { hasEmail = !!v; },
    clear() { store.clear(); }
  };

  window.addEventListener('load', () => {
    window.Otzaria.emit('plugin.boot', {
      app: { version: '0.9.97', platform: 'windows' },
      theme: null,
      connectivity: { isOfflineMode: OFFLINE, hasNetwork: !OFFLINE, isOnline: !OFFLINE }
    });
  });
}());
