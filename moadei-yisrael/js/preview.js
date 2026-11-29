/* ---------------------------------------------------------------------------
   התצוגה המקדימה של ספר.

   כמו בספרייה ובתוצאות החיפוש של אוצריא: לחיצה על ספר מציגה קודם את הקטע
   שלו בחלונית, ומשם "פתיחה בספר" פותחת לשונית קריאה באותו מקום. לחיצה חוזרת
   על אותו מקור סוגרת. לחיצה כפולה פותחת בספר מיד — על המשבצת (app.js), וגם
   בכל מקום בחלונית חוץ מהכפתורים ומפס הגלילה (כאן). המתג בשורת הכותרת מכבה את כל זה,
   והלחיצה חוזרת לפתוח ישר.

   אוצריא אינה חושפת לתוספים את חלונית התצוגה המקדימה שלה, ולכן החלונית
   הזאת של התוסף: הטקסט נקרא ב-Store.readPassage ועובר דרך bookHtml.
--------------------------------------------------------------------------- */

'use strict';

const Preview = {
  el: null,
  source: null,     // המקור שבחלונית, או null כשהיא סגורה
  at: null,         // { name, index } — השורה שהקטע מתחיל בה
  next: null,       // השורה שממנה "המשך" קורא, או null כשאין המשך
  seq: 0,           // מזהה בקשה: תשובה שהגיעה אחרי שהמקור הוחלף נזרקת
  onOpen: null,     // פתיחה בספר — אותה פעולה כמו לחיצה בלי תצוגה (app.js)
  firstOnButton: false,  // הלחיצה הראשונה של הלחיצה הכפולה האחרונה הייתה על כפתור
  downInside: false,     // לחיצת העכבר האחרונה התחילה בתוך החלונית

  init(onOpen) {
    if (this.el) return;   // מחווט פעם אחת, כמו Forms
    this.onOpen = onOpen;
    this.el = document.getElementById('preview');
    this.titleEl = document.getElementById('preview-title');
    this.metaEl = document.getElementById('preview-meta');
    this.bodyEl = document.getElementById('preview-body');
    this.openBtn = document.getElementById('preview-open');
    this.moreBtn = document.getElementById('preview-more');
    document.getElementById('preview-close').addEventListener('click', () => this.close());
    /* הלחיצה השנייה של לחיצה כפולה (detail 2) על הכפתור הייתה פותחת לשונית
       שנייה. רק כשגם הראשונה הייתה על כפתור: בחלון צר החלונית נפתחת מעל
       המשבצת, והלחיצה השנייה של כפולה על המשבצת עשויה לנחות כאן — אז היא
       הלחיצה הראשונה על הכפתור, והיא פותחת. */
    this.openBtn.addEventListener('click', (e) => {
      if (!this.source || (e.detail > 1 && this.firstOnButton)) return;
      this.onOpen(this.source);
    });
    this.moreBtn.addEventListener('click', () => this.more());
    this.bodyEl.addEventListener('click', (e) => {
      if (e.target.closest('#preview-retry') && this.source) this.show(this.source);
    });
    /* לחיצה כפולה בחלונית — על הטקסט, הכותרת או הודעה — פותחת את הספר, כמו
       "פתיחה בספר". לא על הכפתורים: שתי לחיצות מהירות על "המשך" הן שתי
       בקשות להמשך ולא בקשה לפתוח.

       הכפתור נבדק לפי הלחיצה הראשונה של הזוג ולא לפי יעד ה-dblclick: "ניסיון
       נוסף" מצייר את גוף החלונית מחדש כבר בלחיצה הראשונה, והשנייה נוחתת על
       הטקסט החדש. הלחיצה הראשונה נרשמת בכל הדף ולא רק בחלונית: בחלון צר
       החלונית נפתחת מעל המשבצת, ולחיצה כפולה על המשבצת מסתיימת בחלונית —
       ערך שנשאר מלחיצה ישנה על כפתור היה מכריע אותה. ולא על פס הגלילה:
       לחיצות מהירות על החץ שלו אינן בקשה לפתוח. את המילה שהדפדפן מסמן
       בלחיצה כפולה מבטלים — לא אותה ביקשו. */
    document.addEventListener('mousedown', (e) => {
      this.downInside = this.el.contains(e.target);
      if (e.detail === 1) this.firstOnButton = this.downInside && !!e.target.closest('button');
    }, true);
    this.el.addEventListener('dblclick', (e) => {
      if (!this.source || this.firstOnButton || e.target.closest('button') ||
          this.onBodyScrollbar(e)) return;
      const sel = window.getSelection ? window.getSelection() : null;
      if (sel) sel.removeAllRanges();
      this.onOpen(this.source);
    });
    /* בשלב הלכידה, כדי לרוץ לפני המאזין של החלון הקופץ: כשהוא פתוח, Esc
       סוגר אותו (forms.js) ולא את החלונית שמאחוריו. */
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && this.source && document.getElementById('modal').hidden) this.close();
    }, true);
    /* לחיצה בכל מקום מחוץ לחלונית סוגרת אותה. שני דברים אינם "בחוץ": שורת
       מקור — היא מחליפה את המקור או סוגרת בעצמה (app.js) — וחלון קופץ, שסגירתו
       אינה סגירה של החלונית. לפי composedPath ולא closest: "ניסיון נוסף"
       מצייר את גוף החלונית מחדש, וכשהלחיצה מגיעה לכאן הכפתור כבר אינו בדף.
       גם לחיצת עכבר שהתחילה בחלונית אינה "בחוץ": סימון טקסט בגרירה שמשתחררת
       מחוצה לה מגיע כ-click על האב המשותף, והיה סוגר אותה ומאבד את הסימון.
       רק עכבר (detail > 0): ל-Enter על כפתור אין mousedown, והערך שנשאר
       מהלחיצה הקודמת אינו שלו. */
    const modal = document.getElementById('modal');
    document.addEventListener('click', (e) => {
      const fromInside = e.detail > 0 && this.downInside;
      this.downInside = false;
      if (!this.source || fromInside) return;
      const inside = e.composedPath().some((n) => n === this.el || n === modal ||
        (n.getAttribute && n.getAttribute('data-act') === 'open'));
      if (!inside) this.close();
    });
  },

  /** האם לחיצה נחתה על פס הגלילה של גוף החלונית — מימין לשמאל הוא בצד שמאל. */
  onBodyScrollbar(e) {
    if (e.target !== this.bodyEl) return false;
    const bar = this.bodyEl.offsetWidth - this.bodyEl.clientWidth;
    if (bar <= 0) return false;
    const r = this.bodyEl.getBoundingClientRect();
    return getComputedStyle(this.bodyEl).direction === 'rtl'
      ? e.clientX < r.left + bar
      : e.clientX > r.right - bar;
  },

  /** לחיצה על מקור: מציגה אותו, ולחיצה חוזרת על אותו מקור סוגרת. */
  toggle(source, fromKeyboard) {
    if (this.source && this.source.id === source.id) return this.close();
    return this.show(source, fromKeyboard);
  },

  /**
   * `fromKeyboard` — הפעלה ב-Enter או ברווח: המיקוד עובר ל"פתיחה בספר", כי
   * החלונית יושבת אחרי כל שורות המסך בסדר המעבר, ו-Enter שני פותח. בעכבר
   * המיקוד נשאר בשורה, כדי שאפשר יהיה להמשיך לעבור בין מקורות.
   */
  async show(source, fromKeyboard) {
    const seq = ++this.seq;
    this.source = source;
    this.at = null;
    this.next = null;
    // הנידון הוא השורה הראשית כשיש כזה, כמו בשורת המקור (Render.source).
    this.titleEl.textContent = source.nidon || source.title || source.bookId || '';
    this.metaEl.textContent = [
      source.nidon ? source.title : '',
      source.bookId && source.bookId !== source.title ? source.bookId : '',
      source.ref
    ].filter(Boolean).join(' · ');
    this.moreBtn.hidden = true;
    // "המשך" של המקור הקודם שעוד ממתין לתשובה אינו נועל את הכפתור של זה.
    this.moreBtn.disabled = false;
    this.el.hidden = false;
    this.mark();
    if (fromKeyboard) this.openBtn.focus();
    /* פתיחת החלונית מצרה את המשבצות, ובמסך מועד גם מקפלת את העץ, והמשבצת
       שנלחצה זזה. אחרי הפריסה החדשה היא נגללת חזרה לעין, אם יצאה ממנה. */
    const row = document.querySelector('#content .source[data-act="open"][data-src="' +
      CSS.escape(source.id) + '"]');
    if (row) requestAnimationFrame(() => row.scrollIntoView({ block: 'nearest' }));

    if (Store.bookAvailability[source.bookId] === false) {
      return this.note('הספר אינו מותקן בספרייה.');
    }
    this.note('טוען…');
    let part;
    try {
      const at = await Store.previewStart(source);
      if (seq !== this.seq) return;
      this.at = at;
      part = await Store.readPassage(at.name, at.index, true);
    } catch (e) {
      part = { fail: 'error' };
    }
    if (seq !== this.seq) return;
    if (part.fail === 'missing') return this.note('הספר אינו מותקן בספרייה.');
    if (part.fail === 'end') {
      // שורה ראשונה שאינה בספר: PDF, או ספר שאין לו שורות טקסט.
      return this.note('אין תצוגה מקדימה לספר הזה, אבל אפשר לפתוח אותו בספר.');
    }
    if (part.fail) {
      /* תקלה חולפת (מסד בסנכרון) אינה "אין תצוגה": לחיצה חוזרת על השורה
         הייתה סוגרת את החלונית, ולכן הניסיון הנוסף הוא כפתור כאן. */
      this.note('לא הצלחתי לקרוא את הקטע. אפשר לפתוח אותו בספר, או לנסות שוב.');
      this.bodyEl.insertAdjacentHTML('beforeend',
        '<button class="btn is-quiet mt-2" id="preview-retry" type="button">ניסיון נוסף</button>');
      return;
    }
    this.next = part.next;
    this.bodyEl.innerHTML =
      (this.at.exact ? '' : '<p class="preview-note">המקום "' + esc(source.ref) +
        '" לא נמצא בתוכן העניינים, ולכן מוצגת תחילת הספר.</p>') +
      '<div class="preview-text">' + bookHtml(part.html) + '</div>';
    this.bodyEl.scrollTop = 0;
    this.moreBtn.hidden = false;
  },

  /** "המשך": עוד PREVIEW_LINES שורות. רק סוף הספר מסתיר את הכפתור. */
  async more() {
    if (!this.source || !this.at || this.next === null || this.moreBtn.disabled) return;
    const seq = this.seq;
    this.moreBtn.disabled = true;
    let part;
    try {
      part = await Store.readPassage(this.at.name, this.next, false);
    } catch (e) {
      part = { fail: 'error' };
    }
    // תשובה של מקור שכבר הוחלף אינה משחררת את הכפתור: ייתכן שהוא נעול
    // עכשיו בשביל "המשך" של המקור החדש.
    if (seq !== this.seq) return;
    this.moreBtn.disabled = false;
    const text = this.bodyEl.querySelector('.preview-text');
    if (!text) return;
    const old = this.bodyEl.querySelector('.preview-more-note');
    if (old) old.remove();
    if (part.fail) {
      // תקלה חולפת (מסד בסנכרון) אינה סוף הספר: הכפתור נשאר לניסיון נוסף.
      if (part.fail === 'end') { this.next = null; this.moreBtn.hidden = true; }
      this.bodyEl.insertAdjacentHTML('beforeend', '<p class="preview-note preview-more-note">' +
        (part.fail === 'end' ? 'סוף הספר.' : 'לא הצלחתי לקרוא את ההמשך. אפשר לנסות שוב.') + '</p>');
      return;
    }
    this.next = part.next;
    text.insertAdjacentHTML('beforeend', '<br>' + bookHtml(part.html));
  },

  close() {
    // מיקוד שהיה בחלונית חוזר לשורה שפתחה אותה, ולא נופל לראש העמוד.
    const back = this.source && this.el.contains(document.activeElement)
      ? document.querySelector('#content .source[data-act="open"][data-src="' +
          CSS.escape(this.source.id) + '"]')
      : null;
    this.seq++;
    this.source = null;
    this.at = null;
    this.next = null;
    this.moreBtn.disabled = false;
    this.el.hidden = true;
    this.bodyEl.innerHTML = '';
    this.mark();
    if (back) back.focus();
  },

  note(text) {
    this.bodyEl.innerHTML = '<p class="preview-note">' + esc(text) + '</p>';
  },

  /** מסמן במסך את המקור שבחלונית. נקרא גם אחרי כל ציור של #content. */
  mark() {
    const id = this.source ? this.source.id : null;
    document.querySelectorAll('#content .source[data-act="open"]').forEach((el) => {
      const on = el.getAttribute('data-src') === id;
      el.classList.toggle('is-previewed', on);
      if (on) el.setAttribute('aria-current', 'true');
      else el.removeAttribute('aria-current');
    });
  }
};
