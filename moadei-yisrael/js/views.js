/* ---------------------------------------------------------------------------
   המסכים הנותרים: חיפוש ואודות. אותה חלוקה כמו ב-render.js
   — מחרוזות בלבד, וההאזנה ב-app.js.
--------------------------------------------------------------------------- */

'use strict';

const Views = {

  /* --------------------------------------------------------- חיפוש (§14) */

  /** כמה תוצאות חיפוש מצוירות בכל פעם. */
  SEARCH_PAGE: 100,

  /**
   * מסך התוצאות: סינונים ותוצאות. בתחום "בהכל" הפילטרים הם צמצום מרצון ולא
   * הקשר שנכפה; מועד נבחר מצמצם את רשימת הקבוצות, כי קבוצות התוכן שייכות
   * למועד ואינן רשימה גלובלית. בתחום "כאן" ההקשר שננעל בחיפוש קודם לכולם.
   */
  search(state, ctx) {
    const f = state.filters;
    const topic = state.scope === 'topic' ? state.scopeCtx : null;
    let html = '';

    // תיבת החיפוש עצמה יושבת בשורה הקבועה שמעל התוכן (index.html), ולכן
    // המסך הזה הוא רק סינון ותוצאות.
    // המעבר ל"בהכל" הוא במתג שבשורת החיפוש; כפתור שני כאן היה אותה פעולה פעמיים.
    if (topic) {
      html += '<div class="scope-note">' +
        '<span>החיפוש מוגבל ל<strong>' + esc(topic.label) + '</strong>.</span></div>';
    }

    // הסינונים הם רשת אופקית של בוררים קטנים, ולא ערימה שדוחקת את התוצאות למטה.
    html += '<div class="filters">';
    // בתחום "בנושא זה" המועד והקבוצה נקבעים מהמסך שממנו חיפשנו, ולכן אין
    // כאן בוררים שיסתרו אותם — רק צמצומים שמעל אותו הקשר.
    if (!topic) {
      html += '<div class="field"><label class="field-label" for="f-moed">מועד</label>' +
        '<select class="select" id="f-moed" data-act="filter" data-key="moed">' +
        '<option value="">כל המועדים</option>' + Render.options(Store.moadim(), f.moed) +
        '</select></div>';

      const moed = f.moed ? Store.moedById(f.moed) : null;
      if (moed) {
        html += '<div class="field"><label class="field-label" for="f-group">קבוצת תוכן</label>' +
          '<select class="select" id="f-group" data-act="filter" data-key="group">' +
          '<option value="">כל הקבוצות</option>' + Render.options(moed.groups || [], f.group) +
          '</select></div>';
      }
    }

    if (!topic || !topic.type) {
      html += '<div class="field"><label class="field-label" for="f-type">סוג תוכן</label>' +
        '<select class="select" id="f-type" data-act="filter" data-key="type">' +
        '<option value="">כל הסוגים</option>' + Render.options(Store.types(), f.type) +
        '</select></div>';
    }

    html += '<div class="field"><label class="field-label" for="f-kind">מקור</label>' +
      '<select class="select" id="f-kind" data-act="filter" data-key="kind">' +
      '<option value="">הכול</option>' +
      '<option value="books"' + (f.kind === 'books' ? ' selected' : '') + '>ספרים</option>' +
      '<option value="docs"' + (f.kind === 'docs' ? ' selected' : '') + '>מסמכים</option>' +
      (ctx.online
        ? '<option value="online"' + (f.kind === 'online' ? ' selected' : '') + '>קישורים</option>'
        : '') +
      '</select></div>';

    html += '<div class="field"><label class="field-label" for="f-origin">שכבה</label>' +
      '<select class="select" id="f-origin" data-act="filter" data-key="origin">' +
      '<option value="">המאגר והתוכן שלי</option>' +
      '<option value="central"' + (f.origin === 'central' ? ' selected' : '') + '>המאגר המרכזי</option>' +
      '<option value="personal"' + (f.origin === 'personal' ? ' selected' : '') + '>התוכן שלי</option>' +
      '</select></div>';
    html += '</div>';

    if (!state.ran) {
      return html + Render.empty('חיפוש בכל המאגר',
        'הקלידו מילה בשורת החיפוש שלמעלה, או סננו כאן לפי מועד וסוג תוכן ' +
        'בלי מילת חיפוש בכלל. "כאן" מחפש בתוך המועד, הקבוצה או העניין ' +
        'שפתוחים, ו"בהכל" מחפש בכל מועדי ישראל.');
    }

    let results = state.results;
    if (!ctx.online) results = results.filter((r) => !Store.isOnlineOnly(r.source));

    if (!results.length) {
      return html + Render.empty('לא נמצאו תוצאות',
        'אפשר לנסות מילה קצרה יותר, או להסיר אחד מהסינונים.');
    }

    /* מאז סריקת הספרייה מילה כמו "פסח" מחזירה אלפים. ציור של כולן תוקע את
       המסך, ולכן התוצאות באות בעמודים. */
    const shown = Math.min(results.length, state.shown || this.SEARCH_PAGE);
    html += '<div class="card-title">' + results.length + ' תוצאות</div>';
    html += '<div class="' + Render.listClass() + '">' +
      results.slice(0, shown).map((r) =>
        Render.source(r.source, { showPath: true, links: r.links })).join('') +
      '</div>';
    if (shown < results.length) {
      html += '<div class="btn-row more-row"><button class="btn is-quiet" type="button" ' +
        'data-act="moreResults">עוד ' + Math.min(this.SEARCH_PAGE, results.length - shown) +
        ' מתוך ' + (results.length - shown) + '</button></div>';
    }
    return html;
  },

  /* ------------------------------------------------------------- אודות */

  about(info) {
    return '<dl class="kv small">' +
      '<dt>תוסף</dt><dd>מועדי ישראל</dd>' +
      '<dt>גרסה</dt><dd>' + esc(PLUGIN_VERSION) + '</dd>' +
      '<dt>גרסת המאגר</dt><dd>' + esc(Store.central.revision || '—') + '</dd>' +
      '<dt>גרסת אוצריא</dt><dd>' + esc(info && info.version ? info.version : '—') + '</dd>' +
      '</dl>' +
      '<p class="small muted">התוסף אינו מוסיף ספרים לספרייה — הוא שומר קשרים ' +
      'אל מקורות שכבר קיימים בה, ופותח אותם במקום הרלוונטי.</p>';
  }
};
