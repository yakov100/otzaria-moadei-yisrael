/* ---------------------------------------------------------------------------
   החלון הקופץ וכל הטפסים שבו.

   הטופס עובד מול טיוטה אחת (`Forms.draft`) והגוף נבנה מחדש בכל שינוי, במקום
   לתקן צמתים במקום. זה מה שמאפשר לשורות השיוך להיות דינמיות — מקור אחד
   משויך לכמה מועדים (§17) — בלי לנהל מצב DOM בנפרד מהמצב עצמו.
--------------------------------------------------------------------------- */

'use strict';

const Forms = {
  el: null,
  titleEl: null,
  bodyEl: null,
  footEl: null,
  draft: null,
  opened: null,      // הטיוטה כפי שנפתחה, להשוואה ב-isDirty
  mode: null,        // 'personal' | 'suggest' | 'text'
  busy: false,       // מטפל אסינכרוני (שמירה, חיפוש ספר) בעיצומו
  bookResults: [],

  init() {
    if (this.el) return;   // מחווט פעם אחת; boot שני אינו מצמיד מאזינים שוב
    this.el = document.getElementById('modal');
    this.titleEl = document.getElementById('modal-title');
    this.bodyEl = document.getElementById('modal-body');
    this.footEl = document.getElementById('modal-foot');

    document.getElementById('modal-close').addEventListener('click', () => this.close());
    // לחיצה מחוץ לחלון ו-Esc אינן סגירה מפורשת כמו "ביטול" או ה-X, ולכן הן
    // שואלות קודם אם יש מה לאבד.
    this.el.addEventListener('click', (e) => {
      if (e.target === this.el) this.requestClose();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !this.el.hidden) this.requestClose();
    });
    this.bodyEl.addEventListener('click', (e) => this.onClick(e));
    this.bodyEl.addEventListener('change', (e) => this.onChange(e));
    this.footEl.addEventListener('click', (e) => this.onClick(e));
  },

  open(title, bodyHtml, footHtml) {
    // הפוקוס נכנס לחלון ויוצא ממנו חזרה למה שפתח אותו — אחרת המקלדת נשארת
    // מאחורי החלון, וקורא-מסך אינו יודע שנפתח משהו.
    if (this.el.hidden) this.opener = document.activeElement;
    this.titleEl.textContent = title;
    this.bodyEl.innerHTML = bodyHtml;
    this.footEl.innerHTML = footHtml || '';
    this.el.hidden = false;
    const first = this.bodyEl.querySelector('input, select, textarea, button') ||
                  this.footEl.querySelector('button');
    if (first && !this.bodyEl.contains(document.activeElement)) first.focus();
  },

  close() {
    this.el.hidden = true;
    this.draft = null;
    this.opened = null;
    this.mode = null;
    this.bookResults = [];
    if (this.opener && typeof this.opener.focus === 'function') this.opener.focus();
    this.opener = null;
  },

  /** שורת שיוך אחת מתוך המסך שממנו נלחץ הכפתור — או ריקה. */
  linkFrom(prefill) {
    return {
      moed: (prefill && prefill.moed) || '',
      group: (prefill && prefill.group) || '',
      type: (prefill && prefill.type) || ''
    };
  },

  /** רק שיוכים שלמים: מועד, קבוצה וסוג. חצי שיוך אינו שיוך. */
  completeLinks(links) {
    return (links || []).filter((l) => l.moed && l.group && l.type);
  },

  /** האם הטופס השתנה מאז שנפתח — ולכן סגירה בטעות מאבדת הקלדה. */
  isDirty() {
    if (!this.draft || !this.opened) return false;
    this.collect();
    return JSON.stringify(this.draft) !== this.opened;
  },

  async requestClose() {
    if (!this.isDirty()) return this.close();
    const ok = await Store.call('ui.showConfirm', {
      title: 'סגירת הטופס',
      message: 'לסגור בלי לשמור? מה שהוקלד יאבד.'
    });
    if (ok) this.close();
  },

  /* --------------------------------------------------- טופס תוכן אישי */

  /**
   * פותח טופס הוספה או עריכה. `prefill` מגיע מהמסך שממנו נלחץ הכפתור, כך
   * שהוספה מתוך "פסח › ליל הסדר › הלכה" מגיעה עם השיוך הזה מוכן — האפיון
   * מחייב שיוך (§16), ואין סיבה לבקש מהמשתמש להקליד מה שכבר ידוע.
   */
  openPersonal(existing, prefill) {
    this.mode = 'personal';
    this.draft = existing
      ? JSON.parse(JSON.stringify(existing))
      : {
          kind: 'book', title: '', bookId: '', ref: '', url: '',
          token: '', fileName: '', note: '',
          links: [this.linkFrom(prefill)]
        };
    this.opened = JSON.stringify(this.draft);
    this.renderPersonal(existing ? 'עריכת תוכן אישי' : 'הוספת תוכן אישי');
  },

  renderPersonal(title) {
    const d = this.draft;
    let html = '';

    html += '<div class="field"><label class="field-label" for="d-kind">סוג המקור</label>' +
      '<select class="select" id="d-kind" data-f="kind">' +
      ['book:ספר מהספרייה', 'file:קובץ מהמחשב', 'link:קישור לאתר או לאשכול']
        .map((o) => {
          const p = o.split(':');
          return '<option value="' + p[0] + '"' + (d.kind === p[0] ? ' selected' : '') + '>' +
            p[1] + '</option>';
        }).join('') +
      '</select></div>';

    if (d.kind === 'book') {
      html += '<div class="field"><label class="field-label" for="d-book">ספר</label>' +
        '<div class="searchbar is-inline">' +
        '<input class="input" id="d-book" data-f="bookId" placeholder="שם הספר" ' +
          'value="' + esc(d.bookId) + '">' +
        '<button class="btn is-quiet" type="button" data-fact="findBook">חיפוש</button>' +
        '</div>';
      if (this.bookResults.length) {
        html += '<div class="' + Render.listClass() + ' mt-2">' +
          this.bookResults.map((b) =>
            '<button class="row" type="button" data-fact="pickBook" ' +
              'data-book="' + esc(b.bookId || b.title) + '">' +
            '<span class="row-title">' + esc(b.title || b.bookId) + '</span></button>')
            .join('') + '</div>';
      }
      html += '</div>';

      html += '<div class="field"><label class="field-label" for="d-ref">מיקום בתוך הספר</label>' +
        '<input class="input" id="d-ref" data-f="ref" ' +
          'placeholder="למשל: סימן תעג · דף לד · פרק ב" value="' + esc(d.ref) + '">' +
        '<div class="small muted mt-1">' +
        'אפשר להשאיר ריק — אז הספר נפתח בתחילתו.</div></div>';
    } else if (d.kind === 'file') {
      html += '<div class="field"><label class="field-label">קובץ</label>' +
        '<div class="btn-row">' +
        '<button class="btn is-quiet" type="button" data-fact="pickFile">בחירת קובץ</button>' +
        '</div>' +
        '<div class="small muted mt-2">' +
        (d.fileName
          ? esc(d.fileName)
          : 'PDF, Word או כל קובץ אחר. הקובץ נשאר במקומו — התוסף שומר רק הפניה אליו.') +
        '</div></div>';
    } else {
      html += '<div class="field"><label class="field-label" for="d-url">כתובת</label>' +
        '<input class="input" id="d-url" type="url" data-f="url" ' +
          'placeholder="https://" value="' + esc(d.url) + '"></div>';
    }

    html += '<div class="field"><label class="field-label" for="d-title">כותרת</label>' +
      '<input class="input" id="d-title" data-f="title" ' +
        'placeholder="איך זה ייקרא ברשימה" value="' + esc(d.title) + '"></div>';

    html += '<div class="field"><label class="field-label" for="d-note">הערה</label>' +
      '<textarea class="textarea" id="d-note" data-f="note">' + esc(d.note) + '</textarea></div>';

    html += '<div class="card-title mt-4">שיוך</div>' +
      '<div class="small muted mb-2">' +
      'חייב להיות שיוך אחד לפחות. אפשר לשייך את אותו קובץ לכמה מקומות — הוא ' +
      'נשמר פעם אחת ומופיע בכולם.</div>';
    html += this.linkRows(d.links);
    html += '<button class="btn is-quiet mt-2" type="button" data-fact="addLink">הוספת שיוך</button>';

    this.open(title, html,
      '<button class="btn" type="button" data-fact="savePersonal">שמירה</button>' +
      '<button class="btn is-quiet" type="button" data-fact="cancel">ביטול</button>');
  },

  /** שורות השיוך: מועד → קבוצה → סוג. הקבוצות תלויות במועד שנבחר. */
  linkRows(links) {
    return '<div class="' + Render.cardsClass() + '">' + links.map((l, i) => {
      const moed = l.moed ? Store.moedById(l.moed) : null;
      // מזהה לכל בורר, כדי שהתווית תהיה קשורה אליו ושהפוקוס יחזור אליו אחרי בנייה מחדש.
      const id = (key) => 'd-link-' + i + '-' + key;
      const sel = (key, label, placeholder, items, value, disabled) =>
        '<div class="field mb-2">' +
        '<label class="field-label" for="' + id(key) + '">' + label + '</label>' +
        '<select class="select" id="' + id(key) + '" data-link="' + i + '" data-key="' + key + '"' +
          (disabled ? ' disabled' : '') + '>' +
        '<option value="">' + placeholder + '</option>' + Render.options(items, value) +
        '</select></div>';
      let html = '<div class="card is-tight">';
      html += sel('moed', 'מועד', '— בחירת מועד —', Store.moadim(), l.moed, false);
      html += sel('group', 'קבוצת תוכן', '— בחירת קבוצה —', moed ? (moed.groups || []) : [], l.group, !moed);
      html += sel('type', 'סוג תוכן', '— בחירת סוג —', Store.types(), l.type, false);

      if (links.length > 1) {
        html += '<div class="btn-row mt-2">' +
          '<button class="btn is-danger small" type="button" data-fact="delLink" ' +
            'data-i="' + i + '">הסרת השיוך</button></div>';
      }
      html += '</div>';
      return html;
    }).join('') + '</div>';
  },

  /* ------------------------------------------------- טופס הצעה למאגר */

  openSuggest(prefill) {
    this.mode = 'suggest';
    this.draft = {
      title: '', bookId: '', ref: '', url: '', note: '',
      links: [this.linkFrom(prefill)]
    };
    this.opened = JSON.stringify(this.draft);
    this.renderSuggest();
  },

  renderSuggest() {
    const d = this.draft;
    let html = '<div class="small muted mb-3">' +
      'ההצעה נשלחת דרך אתר אוצריא אל מנהל המאגר. מקור נכנס למאגר ' +
      'המרכזי רק לאחר בדיקה ואישור, ואז הוא מופיע אצל כל המשתמשים.</div>';

    html += '<div class="field"><label class="field-label" for="s-title">מה מציעים</label>' +
      '<input class="input" id="s-title" data-f="title" ' +
        'placeholder="שם המקור" value="' + esc(d.title) + '"></div>';
    html += '<div class="field"><label class="field-label" for="s-book">ספר</label>' +
      '<input class="input" id="s-book" data-f="bookId" value="' + esc(d.bookId) + '"></div>';
    html += '<div class="field"><label class="field-label" for="s-ref">מיקום בתוך הספר</label>' +
      '<input class="input" id="s-ref" data-f="ref" value="' + esc(d.ref) + '"></div>';
    html += '<div class="field"><label class="field-label" for="s-url">קישור (אם יש)</label>' +
      '<input class="input" id="s-url" type="url" data-f="url" value="' + esc(d.url) + '"></div>';
    html += '<div class="field"><label class="field-label" for="s-note">הערה למנהל</label>' +
      '<textarea class="textarea" id="s-note" data-f="note">' + esc(d.note) + '</textarea></div>';

    html += '<div class="card-title">שיוך מוצע</div>';
    html += this.linkRows(d.links);

    this.open('הצעת מקור למאגר', html,
      '<button class="btn" type="button" data-fact="saveSuggest">שליחת ההצעה</button>' +
      '<button class="btn is-quiet" type="button" data-fact="cancel">ביטול</button>');
  },

  /* ------------------------------------------------- טופס דיווח על טעות */

  /** הסיבות לדיווח על מקור, ולדיווח כללי. `type` הוא reportType של אוצריא. */
  REPORT_REASONS: {
    source: [
      { id: 'topic',  name: 'המקור אינו עוסק בעניין הזה', type: 'content' },
      { id: 'moed',   name: 'המקור אינו שייך למועד הזה', type: 'content' },
      { id: 'nidon',  name: 'תיאור הסעיף (הנידון) שגוי', type: 'content' },
      { id: 'place',  name: 'הספר נפתח במקום הלא נכון', type: 'bug' },
      { id: 'other',  name: 'אחר', type: 'other' }
    ],
    general: [
      { id: 'bug',     name: 'תקלה בתוסף', type: 'bug' },
      { id: 'content', name: 'טעות בתוכן', type: 'content' },
      { id: 'other',   name: 'הצעה או הערה', type: 'other' }
    ]
  },

  /**
   * `info.source` — המקור שעליו מדווחים, או null לדיווח כללי. `info.where` —
   * המסך שממנו נלחץ הדגל, כטקסט. `info.needEmail` — אין לאוצריא כתובת שמורה,
   * ולכן מציעים שדה כתובת (הכתובת השמורה גוברת תמיד, ואז השדה מיותר).
   */
  openReport(info) {
    this.mode = 'report';
    const list = this.REPORT_REASONS[info.source ? 'source' : 'general'];
    this.draft = {
      source: info.source || null, where: info.where || '',
      needEmail: !!info.needEmail,
      reason: list[0].id, details: '', email: ''
    };
    this.opened = JSON.stringify(this.draft);
    this.renderReport();
  },

  renderReport() {
    const d = this.draft;
    const s = d.source;
    const list = this.REPORT_REASONS[s ? 'source' : 'general'];
    let html = '<div class="small muted mb-3">' +
      'הדיווח נשלח דרך אתר אוצריא אל מפתח התוסף. לפני השליחה אוצריא תציג ' +
      'לכם את הטקסט המלא לאישור.</div>';

    if (s) {
      html += '<div class="card is-tight mb-3">' +
        (s.nidon ? '<div>' + esc(s.nidon) + '</div>' : '') +
        '<div class="small muted">' + esc(s.title) + (s.ref ? ' · ' + esc(s.ref) : '') + '</div>' +
        (d.where ? '<div class="small muted">' + esc(d.where) + '</div>' : '') +
        '</div>';
    }

    html += '<div class="field"><label class="field-label" for="r-reason">' +
      (s ? 'מה לא נכון' : 'סוג הדיווח') + '</label>' +
      '<select class="select" id="r-reason" data-f="reason">' +
        Render.options(list, d.reason) + '</select></div>';
    html += '<div class="field"><label class="field-label" for="r-details">' +
      (s ? 'פירוט (רשות)' : 'פירוט') + '</label>' +
      '<textarea class="textarea" id="r-details" data-f="details" maxlength="4000" ' +
        'placeholder="' + (s ? 'למשל: לאיזה עניין המקור כן שייך' : 'מה קרה, ובאיזה מסך') + '">' +
        esc(d.details) + '</textarea></div>';
    if (d.needEmail) {
      html += '<div class="field"><label class="field-label" for="r-email">' +
        'כתובת מייל לחזרה (רשות)</label>' +
        '<input class="input" id="r-email" type="email" data-f="email" dir="ltr" ' +
          'value="' + esc(d.email) + '"></div>';
    }

    this.open(s ? 'דיווח על טעות במקור' : 'דיווח למפתח', html,
      '<button class="btn" type="button" data-fact="sendReport">שליחה</button>' +
      '<button class="btn is-quiet" type="button" data-fact="cancel">ביטול</button>');
  },

  /* ------------------------------------------------------- חלון טקסט */

  /** מציג טקסט לקריאה/העתקה — גיבוי, וההצעה לפני שליחה. */
  openText(title, text) {
    this.mode = 'text';
    this.open(title,
      '<div class="small muted mb-2">' +
        'סמנו את הטקסט והעתיקו אותו.</div>' +
      '<textarea class="textarea" id="text-box" rows="12" readonly>' +
        esc(text) + '</textarea>',
      '<button class="btn is-quiet" type="button" data-fact="cancel">סגירה</button>');
    const box = document.getElementById('text-box');
    if (box) box.select();
  },

  /* ------------------------------------------------------------ קלט */

  /** קורא את השדות מה-DOM לתוך הטיוטה, כדי שרינדור מחדש לא יאבד הקלדה. */
  collect() {
    if (!this.draft) return;
    this.bodyEl.querySelectorAll('[data-f]').forEach((el) => {
      this.draft[el.getAttribute('data-f')] = el.value;
    });
    this.bodyEl.querySelectorAll('[data-link]').forEach((el) => {
      const i = Number(el.getAttribute('data-link'));
      const key = el.getAttribute('data-key');
      if (this.draft.links[i]) this.draft.links[i][key] = el.value;
    });
  },

  onChange(e) {
    const el = e.target;
    if (!this.draft) return;
    if (el.hasAttribute('data-link') || el.getAttribute('data-f') === 'kind') {
      this.collect();
      // החלפת מועד מבטלת קבוצה שאינה שייכת לו יותר.
      this.draft.links.forEach((l) => {
        if (l.group && !Store.groupById(l.moed, l.group)) l.group = '';
      });
      this.rerender();
    }
  },

  /** בונה את הגוף מחדש מהטיוטה, ומחזיר את הפוקוס לשדה שהיה בו. */
  rerender() {
    const active = document.activeElement;
    const key = active && this.bodyEl.contains(active) ? active.id : '';
    if (this.mode === 'personal') this.renderPersonal(this.titleEl.textContent);
    else if (this.mode === 'suggest') this.renderSuggest();
    else if (this.mode === 'report') this.renderReport();
    const again = key ? document.getElementById(key) : null;
    if (again) again.focus();
  },

  async onClick(e) {
    const btn = e.target.closest('[data-fact]');
    if (!btn) return;
    const act = btn.getAttribute('data-fact');
    if (act === 'cancel') return this.close();
    if (!this.handlers || !this.handlers[act]) return;
    /* מטפל אחד בכל רגע. השמירה אסינכרונית — כותבת לאחסון ורק אז סוגרת —
       ולחיצה כפולה על "שמירה" הספיקה ליצור שתי רשומות לפני שהחלון נסגר.
       הכפתורים גם מנוטרלים בינתיים, כדי שהעיכוב ייראה כעיכוב ולא כתקיעה. */
    if (this.busy) return;
    this.busy = true;
    const buttons = Array.from(this.footEl.querySelectorAll('button'));
    buttons.forEach((b) => { b.disabled = true; });
    try {
      await this.handlers[act](btn, this);
    } finally {
      this.busy = false;
      buttons.forEach((b) => { b.disabled = false; });
    }
  }
};
