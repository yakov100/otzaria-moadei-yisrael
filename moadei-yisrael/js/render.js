/* ---------------------------------------------------------------------------
   בוני HTML. הכול מחרוזות טהורות — אין כאן קריאות ל-Otzaria ואין האזנות.
   ההאזנה מרוכזת ב-app.js דרך אצילת אירועים על #content, ולכן כל אלמנט
   שאפשר ללחוץ עליו נושא data-act ואת המזהים שהפעולה צריכה.

   כל טקסט שמגיע מהמאגר, מהספרייה או מהמשתמש עובר esc(). המאגר יורד מהרשת,
   ולכן הוא לא פחות "לא אמון" מקלט של משתמש.
--------------------------------------------------------------------------- */

'use strict';

const Render = {

  /* ------------------------------------------------------------ עזרי בסיס */

  /**
   * מחלקת המיכל של כל רשימה בתוסף. הפריסה היא העדפה אחת שנשמרת, ולא מצב
   * לכל מסך בנפרד — המשתמש בוחר איך הוא קורא, לא איפה.
   */
  listClass() {
    return 'row-list' + (Store.settings.layout === 'grid' ? ' is-grid' : '');
  },

  /** אותה העדפה בדיוק, למסכים שבנויים מכרטיסים ולא משורות. */
  cardsClass() {
    return 'card-grid' + (Store.settings.layout === 'grid' ? ' is-grid' : '');
  },

  empty(title, text) {
    return '<div class="empty">' +
      '<div class="empty-title">' + esc(title) + '</div>' +
      (text ? '<div class="small">' + esc(text) + '</div>' : '') +
      '</div>';
  },

  /** כותרת מסך: שם גדול, שורת הקשר מתחתיו, ופעולות (HTML מוכן) בקצה הנגדי. */
  pageHead(name, meta, acts) {
    return '<div class="page-head"><span class="page-head-text">' +
      '<span class="page-head-name">' + esc(name) + '</span>' +
      (meta ? '<span class="page-head-meta">' + esc(meta) + '</span>' : '') +
      '</span>' +
      (acts ? '<span class="page-head-acts">' + acts + '</span>' : '') +
      '</div>';
  },

  /** תיאור הקשר של מקור — "פסח › ליל הסדר › הלכה". */
  linkPath(link) {
    const m = Store.moedById(link.moed);
    const g = Store.groupById(link.moed, link.group);
    const t = Store.typeById(link.type);
    return [m && m.name, g && g.name, t && t.name].filter(Boolean).join(' › ');
  },

  /** סמל לפי קבוצת הסוג — אותה חלוקה לשלוש שב-Store.kindGroup. */
  kindIcon(source) {
    const g = Store.kindGroup(source);
    return Icons.get(g === 'books' ? 'book' : g === 'docs' ? 'doc' : 'link');
  },

  /**
   * כותרת מקטע: שם, קו שממלא את מה שנשאר, ומספר בקצה הנגדי. הקו הוא שמפריד
   * בין מקטע למקטע — בלעדיו רשימה ארוכה נקראת כרצף אחד ארוך שהכותרות רק
   * צפות בתוכו. `extra` היא פעולה בקצה הנגדי (HTML מוכן, כמו "הכול ›");
   * כשהיא נמסרת — גם ריקה — המספר עובר לצד השם, כי הקצה שמור לה.
   */
  sectionHead(name, count, extra) {
    const n = count == null ? '' : '<span class="section-count">' + esc(String(count)) + '</span>';
    return '<div class="section-head">' +
      '<span class="section-title">' + esc(name) + '</span>' +
      (extra != null ? n + '<span class="section-rule"></span>' + extra
                     : '<span class="section-rule"></span>' + n) +
      '</div>';
  },

  chevron() {
    return '<span class="row-chevron">' + Icons.get('chevron') + '</span>';
  },

  /**
   * כפתור פעולה שנושא את המזהים שהפעולה צריכה — רק אלה שנמסרו. "הוספה"
   * ו"הצעה" מופיעים בשלושה מסכים, וזה מה שמונע שלוש גרסאות של אותו כפתור.
   * `cls` היא מחלקת הכפתור המלאה; ברירת המחדל שקטה.
   */
  actBtn(act, label, ids, cls) {
    const o = ids || {};
    return '<button class="' + (cls == null ? 'btn is-quiet' : cls) + '" type="button" data-act="' + act + '"' +
      (o.moed  ? ' data-moed="'  + esc(o.moed)  + '"' : '') +
      (o.group ? ' data-group="' + esc(o.group) + '"' : '') +
      (o.type  ? ' data-type="'  + esc(o.type)  + '"' : '') +
      '>' + label + '</button>';
  },

  /** `<option>` לכל פריט עם id ו-name, והנבחר מסומן. */
  options(items, selected) {
    return items.map((x) =>
      '<option value="' + esc(x.id) + '"' + (selected === x.id ? ' selected' : '') + '>' +
      esc(x.name) + '</option>').join('');
  },

  /** תגית עניין: שם ומספר, מובילה למסך העניין. */
  topicChip(moedId, groupId, t) {
    return '<button class="chip topic-chip" type="button" data-act="goTopic" data-moed="' +
      esc(moedId) + '" data-group="' + esc(groupId) + '" data-topic="' + esc(t.id) + '">' +
      esc(t.name) + '<span class="chip-count">' + t.count + '</span></button>';
  },

  /** מצב ריק של מסך מקורות, עם הצעה למה אפשר לעשות במקום. */
  noSources(hint) {
    return this.empty('אין כאן מקורות עדיין',
      hint || 'אפשר להוסיף תוכן אישי, או להציע מקור למאגר המרכזי.');
  },

  /**
   * שם האתר, במקום הכתובת המלאה.
   *
   * כתובת של אשכול נושאת את הכותרת העברית מקודדת באחוזים, ושורת מידע שכולה
   * ‎%D7%90%D7%A9%D7%9B‎ אינה אומרת דבר ודוחקת את מה שכן. השם לבדו עונה על
   * השאלה היחידה שנשאלת כאן — לאן זה מוביל.
   *
   * `new URL` נכשל על כתובת פגומה, והמאגר יורד מהרשת; לכן try/catch ולא
   * הנחה שהשדה תקין.
   */
  siteLabel(url) {
    try {
      return new URL(url).hostname.replace(/^www\./, '');
    } catch (e) {
      return '';
    }
  },

  /* ------------------------------------------------------------- מקור בודד */

  /**
   * שורת מקור. `showPath` מוסיף את השיוך מתחת לכותרת, וזה מה שהופך תוצאת
   * חיפוש לשימושית: המשתמש רואה לאיזה מועד וקבוצה המקור משויך בלי להיכנס.
   * עם `actions` (HTML של כפתורים) השורה אינה כפתור אלא כרטיס עם כפתורים
   * משלו — "התוכן שלי" וההצעות — ו-`icon` מחליף את סמל הסוג.
   */
  source(source, options) {
    const o = options || {};
    const missing = source.kind === 'book' &&
      Store.bookAvailability[source.bookId] === false;

    /* שורת המידע אומרת מאיפה המקור ייפתח בפועל, ולא מאיפה הוא הגיע: מסמך
       שבתוך התוסף אינו מציג את שם האתר שממנו נלקח. */

    /* המוסר בא ראשון: בשיעור זה מה שמבדיל בין שתי שורות באותו נושא. */
    const meta = [];
    if (source.author) meta.push(source.author);
    if (source.kind === 'book' && source.origin === 'scan') {
      // שם הספר הוא כבר הכותרת; שורת המידע היא המקום בו.
      if (source.ref) meta.push(source.ref);
    } else if (source.kind === 'book') {
      meta.push(source.bookId + (source.ref ? ' · ' + source.ref : ''));
    } else if (source.kind === 'file' && source.fileName) {
      meta.push(source.fileName);
    } else if (source.url) {
      meta.push(this.siteLabel(source.url) || source.url);
    }
    if (source.note) meta.push(source.note);
    // "אינו מותקן" עובר לתגית בקצה הכרטיס: מצב, ולא עוד פרט בשורת המידע.

    // span ולא div: כפתור אינו יכול להכיל div, וזו שורה בתוך כפתור.
    let paths = '';
    if (o.showPath && o.links) {
      paths = o.links.length
        ? '<span class="source-meta">' + o.links.map((l) => esc(this.linkPath(l))).join('<br>') + '</span>'
        : (o.emptyPath ? '<span class="source-meta">' + esc(o.emptyPath) + '</span>' : '');
    }

    const tag = o.actions ? 'div' : 'button';
    const cls = 'source' + (missing ? ' is-missing' : '') +
      (source.personal ? ' is-personal' : '') + (o.actions ? ' is-static' : '');
    const badge = source.personal ? '<span class="badge is-personal">אישי</span>' : '';

    /* הנידון — על מה הסעיף — הוא השורה הראשית כשיש כזה: הוא מה שמבדיל בין
       עשרים סעיפים באותו עניין, ושם הספר והסימן הם רק הכתובת שלו. אז שם הספר
       יורד לראש שורת המידע. בלי נידון הכותרת נשארת השורה הראשית. */
    const head = source.nidon
      ? '<span class="source-nidon">' + esc(source.nidon) + '</span>' +
        '<span class="source-meta"><span class="source-title">' + esc(source.title) + badge + '</span>' +
          (meta.length ? ' · ' + esc(meta.join(' · ')) : '') + '</span>'
      : '<span class="source-title">' + esc(source.title) + badge + '</span>' +
        (meta.length ? '<span class="source-meta">' + esc(meta.join(' · ')) + '</span>' : '');

    const row = '<' + tag + ' class="' + cls + '"' +
      (o.actions ? '' : ' type="button" data-act="open"') +
      ' data-src="' + esc(source.id) + '">' +
      '<span class="source-kind" aria-hidden="true">' + (o.icon || this.kindIcon(source)) + '</span>' +
      '<span class="source-body">' +
        head +
        paths +
        (o.actions ? '<span class="btn-row mt-2">' + o.actions + '</span>' : '') +
      '</span>' +
      (missing ? '<span class="state-badge">אינו מותקן</span>' : '') +
      '</' + tag + '>';

    /* דיווח על טעות — רק במקור מהמאגר: תוכן אישי הוא של המשתמש, ואין למי
       לדווח עליו. המשולש הוא אח של השורה ולא בתוכה, כי כפתור אינו יכול להכיל
       כפתור — לחיצה עליו הייתה פותחת גם את הספר. הכיתוב מצויר ב-CSS מ-data-tip,
       ולא ב-title, שמופיע רק אחרי השהיה. */
    if (o.actions || source.personal) return row;
    return '<div class="source-item">' + row +
      '<button class="source-report" type="button" data-act="report" data-src="' +
        esc(source.id) + '" data-tip="טעות, לא שייך לכאן" aria-label="טעות, לא שייך לכאן">' +
        Icons.get('warning') + '</button></div>';
  },

  sourceList(sources, options) {
    if (!sources.length) return '';
    return '<div class="' + this.listClass() + '">' +
      sources.map((s) => this.source(s, options)).join('') +
      '</div>';
  },

  /* ------------------------------------------- מסך ראשי: רשימת המועדים */

  home(ctx) {
    let html = '';

    if (ctx.updateNotice) {
      html += '<div class="notice">' +
        '<strong>מאגר מועדי ישראל עודכן</strong><br>' +
        '<span class="small">' + esc(ctx.updateNotice) + '</span></div>';
    }

    // המועד הנוכחי נקבע לפי התאריך, המועדף נקבע בידי המשתמש — שתי הגדרות
    // שונות שיכולות להצביע על אותו מועד, ולכן שני כרטיסים נפרדים (§11, §12).
    // הנוכחי הוא ה"באנר" הגדול בראש המסך; המועדף — כרטיס משני מתחתיו.
    // מונה אחד לכל מועד, במעבר אחד על המאגר — ואותו מספר שמסך המועד יראה.
    const counts = Store.countsByMoed();

    if (ctx.current || ctx.favorite) {
      html += '<div class="today">';
      if (ctx.current) {
        const m = ctx.current;
        const n = counts[m.id] || 0;
        const groups = (m.groups || []).length;
        html += '<button class="banner now-card" type="button" data-act="goMoed" data-moed="' +
          esc(m.id) + '">' +
          '<span class="now-deco" aria-hidden="true">' + Icons.get('calendar') + '</span>' +
          '<span class="now-text">' +
            '<span class="now-label">עכשיו' + (ctx.hebDate ? ' · ' + esc(ctx.hebDate) : '') + '</span>' +
            '<span class="now-name">' + esc(m.name) + '</span>' +
            '<span class="now-meta">' +
              (groups ? groups + ' קבוצות · ' : '') + n + ' מקורות</span>' +
          '</span>' +
          '<span class="now-go">פתיחה ' + Icons.get('chevron') + '</span>' +
          '</button>';
      }
      if (ctx.favorite) {
        html += '<button class="fav-card" type="button" data-act="goMoed" data-moed="' +
          esc(ctx.favorite.id) + '">' +
          '<span class="fav-ico">' + Icons.get('star', true) + '</span>' +
          '<span class="fav-text"><span class="fav-label">המועד שלי</span>' +
          '<span class="fav-name">' + esc(ctx.favorite.name) + '</span></span>' +
          this.chevron() + '</button>';
      }
      html += '</div>';
    }

    /* לוח השנה: חודש לכל כרטיס, והמועדים שבו כתגיות. כך כל השנה נראית
       במבט אחד, במקום רשימה של שלושים שורות שצריך לגלול כדי למצוא בה.
       ההעדפה "רשימה" פורשת את אותם חודשים כשורות רחבות. */
    const curMonth = Store.jewishDate ? String(Store.jewishDate.monthName || '') : '';
    html += '<div class="home-head"><span class="home-title">לוח השנה</span>' +
      '<span class="home-count">' + Store.moadim().length + ' מועדים</span></div>';
    html += '<div class="months ' + this.listClass() + '">';
    Store.moadimByMonth().forEach((row) => {
      const hasCurrent = ctx.current && row.moadim.some((m) => m.id === ctx.current.id);
      const isNow = hasCurrent || (curMonth && row.month.name === curMonth);
      html += '<div class="month' + (isNow ? ' is-now' : '') + '">' +
        '<div class="month-name">' + esc(row.month.name) + '</div>' +
        '<div class="month-moadim">';
      row.moadim.forEach((m) => {
        const count = counts[m.id] || 0;
        const isCurrent = ctx.current && ctx.current.id === m.id;
        html += '<button class="moed-chip' + (isCurrent ? ' is-current' : '') +
          '" type="button" data-act="goMoed" data-moed="' + esc(m.id) + '">' +
          '<span class="moed-chip-name">' + esc(m.name) + '</span>' +
          '<span class="moed-chip-count">' + count + '</span></button>';
      });
      html += '</div></div>';
    });
    html += '</div>';

    return html;
  },

  /* --------------------------------- מסך מועד: עץ העניינים והחלונית */

  /**
   * מסך מועד בשתי עמודות: מימין עץ של הקבוצות והעניינים, משמאל מה שנבחר בו.
   *
   * שלושת הנתיבים — moed, group, topic — מציירים את אותה מעטפת, ורק החלונית
   * מתחלפת. כך מעבר מעניין לעניין אינו מאבד את המקום: העץ נשאר במקומו,
   * והבחירה מסומנת בו. `sel` הוא מה שנבחר ({ group, topic }) ו-`sel.ids` הם
   * המזהים שהכפתורים הצפים ממלאים בטופס ההוספה. `sel.auto` מסמן בחירה שלא
   * נעשתה בעץ אלא נקבעה בכניסה למועד (moedDefault).
   *
   * בחלון צר (style.css) העמודות הופכות לירידה במדרגות: בנתיב המועד רואים את
   * העץ בלבד (גם כשבחלון רחב נפתח בו הפריט הראשון), ובנתיב קבוצה או עניין את החלונית בלבד, ו"חזרה" בסרגל העליון
   * מחזירה לעץ. זו הסיבה ש-has-sel יושב על המעטפת ולא מחושב ב-CSS.
   */
  moedSplit(moed, sel, pane, ctx) {
    const all = Store.sourcesFor(moed.id);
    return this.pageHead(moed.name,
        [ctx.subtitle, all.length + ' מקורות'].filter(Boolean).join(' · ')) +
      this.fabs(moed, sel.ids) +
      '<div class="moed-split' + (sel.group && !sel.auto ? ' has-sel' : '') + '">' +
        '<nav class="moed-tree" aria-label="קבוצות ועניינים" data-moed="' + esc(moed.id) + '">' +
          this.moedTree(moed, sel) + '</nav>' +
        '<div class="moed-pane">' + pane + '</div>' +
      '</div>';
  },

  /**
   * קבוצות שהמשתמש כיווץ בעץ, לפי מועד. הציור מחדש בונה את העץ מאפס, ובלי
   * הזיכרון הזה כל לחיצה על עניין הייתה פותחת מחדש את מה שנסגר.
   */
  treeOpen: {},

  /**
   * העץ: קבוצה אחרי קבוצה. בכל קבוצה — המקורות
   * שנערכו ביד ("מקור") ואחריהם העניינים מסריקת הספרייה, כל אחד
   * עם מספר המקורות שלו. שורה ריקה אינה מוצגת: היא הייתה מובילה למסך ריק.
   */
  moedTree(moed, sel) {
    const open = this.treeOpen[moed.id] || {};
    let html = '';
    (moed.groups || []).forEach((g) => {
      const curated = Store.sourcesFor(moed.id, g.id).filter((s) => s.origin !== 'scan').length;
      const topics = Store.topicsIn(moed.id, g.id);
      const isOpen = Object.prototype.hasOwnProperty.call(open, g.id) ? open[g.id] : true;
      html += '<details class="tree-grp" data-group="' + esc(g.id) + '"' + (isOpen ? ' open' : '') + '>' +
        '<summary class="tree-grp-head">' + esc(g.name) + '</summary>';
      if (curated) {
        html += this.treeItem(moed.id, g.id, '', 'מקור', curated,
          sel.group === g.id && !sel.topic, ' is-curated');
      }
      topics.forEach((t) => {
        html += this.treeItem(moed.id, g.id, t.id, t.name, t.count, sel.topic === t.id, '');
      });
      if (!curated && !topics.length) html += '<span class="tree-empty">טרם נוספו מקורות</span>';
      html += '</details>';
    });
    return html;
  },

  treeItem(moedId, groupId, topicId, name, count, on, cls) {
    return '<button class="tree-item' + cls + (on ? ' is-sel' : '') + '" type="button" ' +
      'data-act="treeSel" data-moed="' + esc(moedId) + '" data-group="' + esc(groupId) + '"' +
      (topicId ? ' data-topic="' + esc(topicId) + '"' : '') + (on ? ' aria-current="page"' : '') + '>' +
      '<span class="tree-name">' + esc(name) + '</span>' +
      '<span class="tree-count">' + count + '</span></button>';
  },

  /** כותרת החלונית: מה שנבחר בעץ, וההקשר שלו. קטנה משם המועד שמעליה. */
  paneHead(name, meta) {
    return '<div class="pane-head"><span class="pane-head-name">' + esc(name) + '</span>' +
      (meta ? '<span class="pane-head-meta">' + esc(meta) + '</span>' : '') + '</div>';
  },

  /**
   * מה שנפתח בחלונית בכניסה למועד: הפריט הראשון בעץ — "מקור" של הקבוצה
   * הראשונה שיש בה מקורות שנערכו ביד, או העניין הראשון בה. בחלון רחב אין
   * מסך מועד נפרד; בחלון צר החלונית מוסתרת כאן ממילא, ורואים את העץ.
   * `ctx` כולל את מצב התצוגה שעל הנתיב (סוג, שכבה), כדי שהשבבים יעבדו גם כאן.
   */
  moedDefault(moed, ctx) {
    for (const g of moed.groups || []) {
      const curated = Store.sourcesFor(moed.id, g.id).some((s) => s.origin !== 'scan');
      if (curated) {
        const type = ctx.type || '';
        return { sel: { group: g.id, auto: true, ids: { group: g.id, type: type } },
                 pane: this.group(moed, g, type, ctx) };
      }
      const first = Store.topicsIn(moed.id, g.id)[0];
      const tp = first && Store.topicById(first.id);
      if (tp) {
        return { sel: { group: g.id, topic: tp.id, auto: true, ids: { group: g.id } },
                 pane: this.topic(moed, g, tp, ctx) + this.moedActions(moed) };
      }
    }
    return { sel: {}, pane: this.noSources() + this.moedActions(moed) };
  },

  /**
   * כפתורי הפעולה הצפים — "המועד שלי" והוספה — בפינה השמאלית התחתונה, עגולים
   * ובלי טקסט; השם מופיע בריחוף (ובמיקוד מהמקלדת), ולקוראי מסך ב-aria-label.
   * מופיעים במסך המועד ובכל מה שמתחתיו; ההוספה ממלאת מראש את המקום הנוכחי.
   */
  fabs(moed, ids) {
    const o = Object.assign({ moed: moed.id }, ids);
    const isFav = Store.settings.favoriteMoed === moed.id;
    const fab = (act, icon, tip, cls, data) =>
      '<button class="fab' + (cls || '') + '" type="button" data-act="' + act + '"' + data +
      ' data-tip="' + esc(tip) + '" aria-label="' + esc(tip) + '"' +
      (act === 'star' ? ' aria-pressed="' + isFav + '"' : '') + '>' + icon + '</button>';
    const data = ['moed', 'group', 'type'].map((k) =>
      o[k] ? ' data-' + k + '="' + esc(o[k]) + '"' : '').join('');
    return '<div class="fab-stack">' +
      fab('star', Icons.get('star', isFav), isFav ? 'הסרה מהמועד שלי' : 'קבע כמועד שלי',
        ' is-quiet star-btn' + (isFav ? ' is-on' : ''), ' data-moed="' + esc(moed.id) + '"') +
      fab('addPersonal', Icons.get('plus'), o.group ? 'הוספת תוכן אישי כאן' : 'הוספת תוכן אישי', '', data) +
      '</div>';
  },

  moedActions(moed) {
    // "הוספה" יושבת בכפתורים הצפים; כאן, בסוף הקריאה, רק ההצעה למאגר.
    return '<div class="btn-row page-foot">' +
      this.actBtn('suggest', 'הצעת מקור למאגר', { moed: moed.id }) + '</div>';
  },

  /* ------------------------- חלונית קבוצה: המקורות שנערכו ביד, לפי סוג */

  /** כמה מקורות מסריקת הספרייה מוצגים בכל שכבה במסך עניין בפתיחה, וכמה "עוד" מוסיף. */
  SCAN_INITIAL: 15,
  SCAN_PAGE: 30,

  group(moed, group, activeType, ctx) {
    let html = this.paneHead(group.name, moed.name);

    const types = Store.typesIn(moed.id, group.id);
    if (types.length) {
      const chip = (id, name) => {
        const on = (activeType || '') === id;
        return '<button class="chip' + (on ? ' is-active' : '') + '" type="button" ' +
          'data-act="filterType" data-type="' + esc(id) + '" aria-pressed="' + on + '">' +
          esc(name) + '</button>';
      };
      html += '<div class="chips filter-chips">' + chip('', 'הכול') +
        types.map((t) => chip(t.id, t.name)).join('') + '</div>';
    }

    // שלוש שכבות, מופרדות במסך ולא רק בנתונים (§27). Store.sourcesFor כבר
    // הסתיר את המקוון כשאין רשת (§8) — גם מסמך שאין לו קובץ מקומי — ולכן
    // מה שנשאר כאן הוא מה שאפשר לפתוח עכשיו.
    const all = Store.sourcesFor(moed.id, group.id, activeType);
    const books = all.filter((s) => Store.kindGroup(s) === 'books');
    const docs  = all.filter((s) => Store.kindGroup(s) === 'docs');
    const online = all.filter((s) => Store.kindGroup(s) === 'online');
    // התגיות מצייתות לסינון הסוג כמו המקורות שלצדן.
    const topics = Store.topicsIn(moed.id, group.id, activeType);

    if (!books.length && !docs.length && !online.length && !topics.length) {
      return html + this.noSources(activeType
        ? 'אפשר להסיר את הסינון לפי סוג התוכן, או להוסיף תוכן אישי.' : '');
    }

    /* מה שנמצא בסריקת הספרייה עשוי להגיע למאות בקבוצה אחת, ולכן הוא בא
       אחרי המאגר שנערך ביד, בסדר הרלוונטיות שהסריקה קבעה, ובעמודים. */
    const curated = books.filter((s) => s.origin !== 'scan');
    /* בחלון רחב העניינים כבר בעץ שבצד, והתגיות מוסתרות (style.css). בחלון
       צר העץ אינו גלוי במסך הזה, והן הדרך מכאן אל העניינים. */
    if (topics.length) {
      html += '<div class="pane-topics">' + this.sectionHead('עניינים', topics.length) +
        '<div class="topic-chips">';
      topics.forEach((t) => { html += this.topicChip(moed.id, group.id, t); });
      html += '</div></div>';
    }
    if (curated.length) {
      html += this.sectionHead('ספרים', curated.length);
      html += this.sourceList(curated);
    }
    if (docs.length) {
      html += this.sectionHead('מסמכים', docs.length);
      html += this.sourceList(docs);
    }
    if (online.length) {
      html += this.sectionHead('קישורים', online.length);
      html += this.sourceList(online);
    }

    const ids = { moed: moed.id, group: group.id, type: activeType };
    html += '<div class="btn-row page-foot">' +
      this.actBtn('suggest', 'הצעת מקור למאגר', ids) + '</div>';

    return html;
  },

  /* ------------------------------ חלונית עניין: המקורות לפי שכבות הדורות */

  LAYER_NAMES: [['makor', 'מקור הדין'], ['shut', 'שאלות ותשובות'],
                ['lomdut', 'חידושים ומערכות'], ['drush', 'דרוש ומחשבה'],
                ['mefarshim', 'מפרשים על נקודות שנידונו הרבה']],

  /**
   * מצב התצוגה של מסך עניין, שנשמר על ה-route (ולכן שורד "חזרה"): השכבה
   * שנבחרה בשבבים, כמה מוצג בכל שכבה ואילו שכבות מכווצות.
   * אף אחד מהם אינו מעבר למסך אחר — app.js מתעלם מהם במפתח הגלילה.
   */
  TOPIC_VIEW_KEYS: ['layer', 'layerShown', 'collapsed'],

  topic(moed, group, topic, ctx) {
    const c = ctx || {};
    const n = this.topicSources(moed, group, topic).length;
    const html = this.paneHead(topic.name, group.name + ' · ' + n + ' מקורות');
    if (!n) return html + this.empty('אין כאן מקורות', '');
    return html + '<div id="topic-list">' + this.topicBody(moed, group, topic, c) + '</div>';
  },

  topicSources(moed, group, topic) {
    return Store.sourcesFor(moed.id, group.id, '', topic.id)
      .sort((a, b) => (b.score || 0) - (a.score || 0));
  },

  /**
   * גוף מסך העניין: שבבי השכבות, ושכבה אחרי שכבה. שבב מסנן — מציג את השכבה
   * שלו בלבד — ו"הכול" מחזיר את כולן. לכל שכבה תקציב משלה: תקציב משותף נבלע
   * כולו בשכבה הראשונה, והמשתמש לא ראה שיש שו"ת.
   */
  topicBody(moed, group, topic, c) {
    const list = this.topicSources(moed, group, topic);
    const layers = this.LAYER_NAMES.map((pair) => ({
      id: pair[0], name: pair[1],
      list: list.filter((s) => (s.layer || 'lomdut') === pair[0])
    })).filter((l) => l.list.length);

    // שכבה שנבחרה ואינה קיימת בעניין הזה (נתיב ישן) אינה מרוקנת את המסך.
    const active = layers.some((l) => l.id === c.layer) ? c.layer : '';

    let html = '';
    if (layers.length > 1) {
      const chip = (id, name, count) => {
        const on = active === id;
        return '<button class="chip' + (on ? ' is-active' : '') + '" type="button" ' +
          'data-act="filterLayer" data-layer="' + id + '" aria-pressed="' + on + '">' + esc(name) +
          '<span class="chip-count">' + count + '</span></button>';
      };
      html += '<div class="chips layer-chips" role="group" aria-label="שכבות">' +
        chip('', 'הכול', list.length) +
        layers.map((l) => chip(l.id, l.name, l.list.length)).join('') + '</div>';
    }

    layers.filter((l) => !active || l.id === active).forEach((l) => {
      const closed = !!(c.collapsed && c.collapsed[l.id]);
      const toggle = '<button class="layer-toggle" type="button" data-act="toggleLayer" ' +
        'data-layer="' + l.id + '" aria-expanded="' + !closed + '" title="' +
        (closed ? 'הרחבה' : 'כיווץ') + '">' + Icons.get('chevron') + '</button>';
      html += '<section class="layer' + (closed ? ' is-collapsed' : '') + '" id="lyr-' + l.id + '">';
      html += this.sectionHead(l.name, l.list.length, toggle);
      if (!closed) {
        const limit = (c.layerShown && c.layerShown[l.id]) || this.SCAN_INITIAL;
        const shown = l.list.slice(0, limit);
        const hidden = l.list.length - shown.length;
        html += this.sourceList(shown);
        if (hidden) {
          html += '<div class="btn-row more-row"><button class="btn is-quiet" type="button" ' +
            'data-act="moreScan" data-layer="' + l.id + '">עוד ' +
            Math.min(this.SCAN_PAGE, hidden) + ' מתוך ' + hidden + '</button></div>';
        }
      }
      html += '</section>';
    });
    return html;
  }
};
