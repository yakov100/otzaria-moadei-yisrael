/* ---------------------------------------------------------------------------
   חיווט: מחזור החיים, ערכת הנושא, הניווט, ואצילת האירועים.

   window.Otzaria מוזרק על ידי אוצריא — אין מה לייבא. כל מה שנוגע ל-Host
   מתחיל אחרי plugin.boot; קריאה לפני זה לא עושה כלום.
--------------------------------------------------------------------------- */

'use strict';

/* ---------------------------------------------------------- ערכת נושא */

/**
 * דוחף את ערכת הנושא של אוצריא אל תוך משתני ה-CSS. תפקידי צבע חדשים הם
 * אופציונליים — תוסף שרץ על גרסה ישנה פשוט לא יקבל אותם, ולכן כל אחד נבדק
 * בנפרד ולא מונח כקיים.
 */
/** '#RRGGBB' מתוך #RGB / #RRGGBB / #RRGGBBAA, או null לכל צורה אחרת. */
function hex6(v) {
  const m = /^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$/.exec(String(v || ''));
  if (!m) return null;
  const h = m[1];
  if (h.length === 3) return '#' + h.split('').map((c) => c + c).join('');
  return '#' + h.slice(0, 6);
}

function applyTheme(theme) {
  if (!theme || !theme.colorScheme) return;
  const cs = theme.colorScheme;
  const root = document.documentElement;
  const set = (name, value) => { if (value) root.style.setProperty(name, value); };

  set('--color-primary',    cs.primary);
  set('--color-on-primary', cs.onPrimary);
  set('--color-secondary',    cs.secondary);
  set('--color-on-secondary', cs.onSecondary);
  set('--color-surface',            cs.surface);
  set('--color-on-surface',         cs.onSurface);
  set('--color-on-surface-variant', cs.onSurfaceVariant);
  set('--color-surface-container-high',    cs.surfaceContainerHigh);
  set('--color-surface-container-highest', cs.surfaceContainerHighest);
  set('--color-error',    cs.error);
  set('--color-on-error', cs.onError);
  set('--color-outline',  cs.outline);

  // ארבע הדרגות נגזרות מ-primary של הערכה ולא נשלחות ממנה, ולכן הן מחושבות
  // כאן. הספרות הן האלפא בסוף ההקסה, ולכן הצבע מנורמל קודם ל-#RRGGBB (גם
  // מ-#RGB ומ-#RRGGBBAA); ערך בצורה אחרת (שם צבע, rgb) משאיר את הדרגות של
  // :root במקום להפוך למחרוזת שבורה.
  const primary = hex6(cs.primary);
  if (primary) {
    set('--color-primary-tint',   primary + '0F');
    set('--color-primary-subtle', primary + '1F');
    set('--color-primary-edge',   primary + '59');
  }
  const outline = hex6(cs.outline);
  if (outline) set('--color-line', outline + '33');

  if (theme.typography) {
    const t = theme.typography;
    if (t.uiFontFamily) set('--font-ui', "'" + t.uiFontFamily + "', system-ui, sans-serif");
    if (t.fontFamily)   set('--font-main', "'" + t.fontFamily + "', 'David', serif");
    // fontSize הוא גופן הקריאה של המשתמש ויכול להגיע ל-36px, ולכן הוא מזין
    // רק את טקסט המקורות. הזנה שלו לבסיס ה-UI מנפחת את הסרגל ואת הפקדים.
    if (t.fontSize)   set('--font-size-reading', t.fontSize + 'px');
    if (t.lineHeight) set('--line-height', String(t.lineHeight));
  }
}

/* ---------------------------------------------------------------- ניווט */

const Nav = {
  tab: 'moadim',
  stacks: { moadim: [], search: [] },
  // scope הוא התחום שנבחר בשורת החיפוש הקבועה: 'topic' (מה שפתוח כרגע —
  // מועד, קבוצה או עניין) או 'all' (כל המאגר). scopeCtx הוא ההקשר שננעל
  // ברגע החיפוש; בלעדיו, המעבר למסך התוצאות היה מאבד את מה שחיפשנו בתוכו.
  searchState: {
    query: '', ran: false, results: [],
    scope: 'all', scopeCtx: null,
    filters: { moed: '', group: '', type: '', kind: '', origin: '' }
  },
  currentMoed: null,
  lastTopic: null,
  updateNotice: '',
  bookCheckRunning: false,  // בדיקת זמינות ספרים בעיצומה
  bookCheckDirty: false,    // מסך צויר בזמן הבדיקה וממתין לבדיקה משלו
  renderedKey: null,        // המסך שצויר לאחרונה, כדי לדעת אם זה מעבר או ציור מחדש

  defaultRoute(tab) {
    if (tab === 'search') return { t: 'search' };
    return { t: 'home' };
  },

  // ההגדרות אינן שייכות לאף לשונית, ולכן הן שכבה מעל ולא רשומה במחסנית של
  // הלשונית הפעילה. בלי ההפרדה, פתיחת הגדרות מתוך "חיפוש" הייתה נשארת שם:
  // חזרה ללשונית חיפוש הייתה מציגה את ההגדרות.
  overlay: null,

  stack() { return this.stacks[this.tab]; },

  route() {
    if (this.overlay) return this.overlay;
    const st = this.stack();
    return st.length ? st[st.length - 1] : this.defaultRoute(this.tab);
  },

  push(route) {
    this.overlay = null;
    this.stack().push(route);
    render();
  },

  pop() {
    if (this.overlay) this.overlay = null;
    else this.stack().pop();
    render();
  },

  /** לחיצה על הלשונית שנמצאים בה מחזירה לשורש שלה — כמו בכל סרגל לשוניות. */
  goTab(tab) {
    if (!this.stacks[tab]) return;
    if (this.tab === tab && !this.overlay) this.stacks[tab] = [];
    this.overlay = null;
    this.tab = tab;
    render();
  },

  canGoBack() { return !!this.overlay || this.stack().length > 0; },

  /**
   * ההקשר שאפשר לחפש בתוכו מהמסך הנוכחי, או null כשאין כזה. במסך התוצאות
   * מוחזר ההקשר שננעל בחיפוש עצמו, כך שאפשר להחליף בין "בנושא זה" ל"בהכל"
   * גם אחרי שכבר עזבנו את המסך שממנו חיפשנו.
   */
  topicContext() {
    const r = this.route();
    if (r.t === 'search') return this.searchState.scopeCtx || this.lastTopic;
    if (r.t === 'moed') {
      const m = Store.moedById(r.moed);
      return m ? { moed: m.id, group: '', topic: '', type: '', label: m.name } : null;
    }
    if (r.t === 'group') {
      const m = Store.moedById(r.moed);
      const g = Store.groupById(r.moed, r.group);
      if (!m || !g) return null;
      return { moed: m.id, group: g.id, topic: '', type: '',
               label: m.name + ' › ' + g.name };
    }
    if (r.t === 'topic') {
      const m = Store.moedById(r.moed);
      const g = Store.groupById(r.moed, r.group);
      const tp = Store.topicById(r.topic);
      if (!m || !g || !tp) return null;
      return { moed: m.id, group: g.id, topic: tp.id, type: '',
               label: m.name + ' › ' + tp.name };
    }
    return null;
  }
};

/* -------------------------------------------------------------- תצוגה */

const contentEl = document.getElementById('content');
const titleEl = document.getElementById('page-title');
const crumbsEl = document.getElementById('page-crumbs');
const backBtn = document.getElementById('btn-back');
const layoutBtn = document.getElementById('btn-layout');
const layoutGlyph = document.getElementById('layout-glyph');

function hebDateLabel() {
  const jd = Store.jewishDate;
  if (!jd) return '';
  return hebrewDay(Number(jd.day)) + ' ב' + String(jd.monthName || '');
}

/* שמות הלשוניות נקראים מהסרגל עצמו, כדי ששורת הדרך ו-index.html לא יסטו זה מזה. */
const TAB_NAMES = {};
document.querySelectorAll('#tabbar .tab[data-tab]').forEach((el) => {
  const label = el.querySelector('.rail-label');
  TAB_NAMES[el.getAttribute('data-tab')] = label ? label.textContent.trim() : '';
});

/** שם קצר של מסך, לחוליה בשורת הדרך. */
function routeTitle(r) {
  if (r.t === 'moed')  { const m = Store.moedById(r.moed); return m ? m.name : ''; }
  if (r.t === 'group') { const g = Store.groupById(r.moed, r.group); return g ? g.name : ''; }
  if (r.t === 'topic') { const tp = Store.topicById(r.topic); return tp ? tp.name : ''; }
  return '';
}

/**
 * שורת הדרך מעל שם המסך: שם הלשונית ואחריו כל מסך שבדרך, וכל חוליה לחיצה —
 * קפיצה ישירה לרמה שרוצים במקום לחיצות חוזרות על "חזרה". במסך השורש, שאין
 * לו דרך, מופיע התאריך העברי.
 */
function crumbsHtml(r) {
  if (Nav.overlay) return esc(hebDateLabel());
  const st = Nav.stack();
  if (!st.length) return r.t === 'home' ? esc(hebDateLabel()) : '';
  const parts = ['<button class="crumb" type="button" data-crumb="0">' +
    esc(TAB_NAMES[Nav.tab] || '') + '</button>'];
  st.slice(0, -1).forEach((route, i) => {
    const name = routeTitle(route);
    if (name) {
      parts.push('<button class="crumb" type="button" data-crumb="' + (i + 1) + '">' +
        esc(name) + '</button>');
    }
  });
  return parts.join('<span class="crumb-sep" aria-hidden="true">›</span>');
}

crumbsEl.addEventListener('click', (e) => {
  const el = e.target.closest('[data-crumb]');
  if (!el) return;
  Nav.overlay = null;
  Nav.stack().length = Number(el.getAttribute('data-crumb')) || 0;
  render();
});

function render() {
  const r = Nav.route();
  const ctx = { online: Store.online };
  let html = '';
  let title = 'מועדי ישראל';

  if (r.t === 'home') {
    html = Render.home({
      current: Nav.currentMoed,
      favorite: Store.settings.favoriteMoed
        ? Store.moedById(Store.settings.favoriteMoed)
        : null,
      hebDate: hebDateLabel(),
      updateNotice: Nav.updateNotice
    });
  } else if (r.t === 'moed') {
    // שלושת מסכי המועד חולקים מעטפת אחת — העץ מימין — ורק החלונית מתחלפת.
    const m = Store.moedById(r.moed);
    if (!m) { Nav.stack().pop(); return render(); }
    title = m.name;
    // אין מסך "סקירה": בחלונית נפתח הפריט הראשון שבעץ (בחלון צר רואים רק את העץ).
    const d = Render.moedDefault(m, Object.assign({}, r, ctx));
    html = Render.moedSplit(m, d.sel, d.pane, { subtitle: monthLabel(m) });
  } else if (r.t === 'group') {
    const m = Store.moedById(r.moed);
    const g = Store.groupById(r.moed, r.group);
    if (!m || !g) { Nav.stack().pop(); return render(); }
    title = g.name;
    html = Render.moedSplit(m, { group: g.id, ids: { group: g.id, type: r.type || '' } },
      Render.group(m, g, r.type || '', ctx), { subtitle: monthLabel(m) });
  } else if (r.t === 'topic') {
    const m = Store.moedById(r.moed);
    const g = Store.groupById(r.moed, r.group);
    const tp = Store.topicById(r.topic);
    if (!m || !g || !tp) { Nav.stack().pop(); return render(); }
    title = tp.name;
    html = Render.moedSplit(m, { group: g.id, topic: tp.id, ids: { group: g.id } },
      Render.topic(m, g, tp, Object.assign({}, r, ctx)), { subtitle: monthLabel(m) });
  } else if (r.t === 'search') {
    title = 'חיפוש';
    /* מסנן "קישורים" שנבחר כשהייתה רשת אינו יכול להישאר פעיל בלעדיה: האפשרות
       נעלמת מהתפריט, והתוצאות היו מתרוקנות בלי שדבר יסביר למה. */
    if (!ctx.online && Nav.searchState.filters.kind === 'online') {
      Nav.searchState.filters.kind = '';
      Nav.searchState.results = Store.search(Nav.searchState.query, effectiveFilters());
    }
    html = Views.search(Nav.searchState, ctx);
  }

  titleEl.textContent = title;
  crumbsEl.innerHTML = crumbsHtml(r);
  backBtn.hidden = !Nav.canGoBack();

  // הפקד מראה לאן הלחיצה תוביל, ולא במה נמצאים כרגע — כך שבתצוגת רשימה
  // מופיע סמל הרשת.
  const grid = Store.settings.layout === 'grid';
  layoutGlyph.innerHTML = Icons.get(grid ? 'list' : 'grid');
  layoutBtn.title = grid ? 'תצוגת רשימה' : 'תצוגת רשת';
  syncPreviewBtn();

  /* הגלילה מתאפסת רק במעבר למסך אחר. ציור מחדש של אותו מסך — אחרי בדיקת
     זמינות הספרים, אחרי כוכב או צעד בהורדה — משאיר את
     המשתמש איפה שהיה. בלי זה המסך קפץ לראשו שנייה אחרי שנגלל, בכל פעם
     שהבדיקה האסינכרונית למדה משהו וציירה. */
  syncSearchBar(r);

  /* המפתח מתעלם ממצב התצוגה של מסך עניין ("עוד", כיווץ, קיבוץ, סינון): הם
     משנים את מה שמצויר ואינם מעבר למסך אחר — ציור שאיפס את הגלילה החזיר את
     הקורא לראש בדיוק כשביקש להמשיך למטה. */
  const keyRoute = Object.assign({}, r);
  Render.TOPIC_VIEW_KEYS.forEach((k) => { delete keyRoute[k]; });
  const routeKey = Nav.tab + '|' + JSON.stringify(keyRoute);
  const sameScreen = routeKey === Nav.renderedKey;
  const keepScroll = sameScreen ? contentEl.scrollTop : 0;
  /* ציור מחדש של אותו מסך (בדיקת זמינות שהסתיימה באמצע הקלדה) אינו לוקח
     את המיקוד משדה הטקסט שבו המשתמש כותב. */
  const focused = sameScreen && document.activeElement &&
    contentEl.contains(document.activeElement) && document.activeElement.id
    ? document.activeElement : null;
  const focusState = focused && typeof focused.selectionStart === 'number'
    ? { id: focused.id, a: focused.selectionStart, b: focused.selectionEnd }
    : (focused ? { id: focused.id } : null);
  /* העץ של מסך המועד נגלל בתוך עצמו. מעבר מעניין לעניין באותו מועד מצייר
     אותו מחדש, ובלי זה הוא היה קופץ לראשו — והעניין שנבחר, בתחתית הרשימה,
     היה נעלם מהעין ברגע הלחיצה. */
  const oldTree = contentEl.querySelector('.moed-tree');
  const treeKey = oldTree ? oldTree.getAttribute('data-moed') : null;
  const treeScroll = oldTree ? oldTree.scrollTop : 0;
  contentEl.innerHTML = html;
  contentEl.scrollTop = keepScroll;
  const newTree = contentEl.querySelector('.moed-tree');
  if (newTree) {
    if (newTree.getAttribute('data-moed') === treeKey) newTree.scrollTop = treeScroll;
    // נתיב שהגיע מבחוץ (חיפוש, תגית, "חזרה"): הבחירה נגללת לתוך העץ.
    const picked = newTree.querySelector('.tree-item.is-sel');
    if (picked && (picked.offsetTop < newTree.scrollTop ||
        picked.offsetTop + picked.offsetHeight > newTree.scrollTop + newTree.clientHeight)) {
      newTree.scrollTop = picked.offsetTop - newTree.clientHeight / 3;
    }
  }
  Nav.renderedKey = routeKey;
  /* התצוגה המקדימה שייכת למסך: מעבר למסך אחר סוגר אותה, כדי שלא תישאר
     תלויה ליד מקורות של עניין אחר. ציור מחדש של אותו מסך — רק מחליף את
     השורות, ואיתן את הסימון של המקור שבחלונית. */
  if (!sameScreen) Preview.close();
  else Preview.mark();
  if (focusState) {
    const el = document.getElementById(focusState.id);
    if (el) {
      el.focus();
      if (focusState.a != null && el.setSelectionRange) {
        try { el.setSelectionRange(focusState.a, focusState.b); } catch (e) { /* סוג שאינו תומך */ }
      }
    }
  }

  document.querySelectorAll('.tab').forEach((el) => {
    const active = el.getAttribute('data-tab') === Nav.tab;
    el.classList.toggle('is-active', active);
    el.setAttribute('aria-current', active ? 'page' : 'false');
  });

  scheduleBookCheck();
}

/**
 * בדיקת זמינות הספרים היא אסינכרונית: היא רצה אחרי הציור ומציירת מחדש רק
 * אם למדה משהו. בדיקה אחת בכל רגע — מסך שנפתח באמצע בדיקה מסומן "מלוכלך"
 * ונבדק כשהיא נגמרת, ולא נשאר בלי סימוני "אינו מותקן". דחייה (הרשאה, גשר)
 * נבלעת כ"לא נלמד דבר": בלי ה-catch דגל הריצה נשאר דולק, והבדיקות פסקו
 * לכל הסשן.
 */
function scheduleBookCheck() {
  if (Nav.bookCheckRunning) { Nav.bookCheckDirty = true; return; }
  Nav.bookCheckRunning = true;
  Nav.bookCheckDirty = false;
  checkVisibleBooks()
    .catch(() => false)
    .then((learned) => {
      Nav.bookCheckRunning = false;
      if (learned) render();
      else if (Nav.bookCheckDirty) scheduleBookCheck();
    });
}

function monthLabel(moed) {
  const month = Store.months().find((x) => x.id === moed.month);
  return month ? month.name : '';
}

/**
 * מוודא אילו מהספרים שמוצגים כרגע מותקנים בפועל.
 *
 * אוסף שמות ייחודיים בלבד ומעביר אותם כאצווה אחת; התוצאות נשמרות
 * ב-Store.bookAvailability לכל אורך הריצה, כך שמסך שחוזר אינו נבדק שוב.
 */
async function checkVisibleBooks() {
  const ids = [];
  contentEl.querySelectorAll('.source[data-src]').forEach((el) => {
    const s = findSource(el.getAttribute('data-src'));
    // ספרים בלבד. מסמכי המאגר נבנים לתוך התוסף ואינם בספרייה.
    const relevant = s && s.bookId && s.kind === 'book';
    if (relevant &&
        !Object.prototype.hasOwnProperty.call(Store.bookAvailability, s.bookId) &&
        ids.indexOf(s.bookId) === -1) {
      ids.push(s.bookId);
    }
  });
  if (!ids.length) return false;
  return Store.checkBooks(ids);
}

function findSource(id) {
  return Store.sourceById(id);
}

/** פותח מקור בלשונית קריאה, ואומר כשזה לא הצליח. */
async function openInReader(s) {
  const ok = await Store.openSource(s);
  /* כל ערך שאינו אמת הוא כשל, ולא רק null.

     `reader.openBook` מחזיר **false** כשהזהות אינה תואמת לשום ספר — זו
     תשובה מוצלחת מבחינת הגשר, ולכן `Store.call` מחזיר את ה-false עצמו.
     הבדיקה הקודמת השוותה ל-null בלבד, ולכן לחיצה על ספר שלא נמצא לא
     עשתה כלום ולא אמרה כלום — המסך פשוט נשאר עומד. */
  if (!ok) {
    await Store.call('ui.showWarning', {
      message: s.kind === 'book'
        ? 'לא הצלחתי לפתוח את "' + (s.bookId || s.title) + '" בספרייה.'
        : 'לא הצלחתי לפתוח את המקור.'
    });
  }
}

/* ------------------------------------------------------------- פעולות */

contentEl.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) return;
  const act = el.getAttribute('data-act');
  const moed = el.getAttribute('data-moed');
  const group = el.getAttribute('data-group');
  const type = el.getAttribute('data-type');

  if (act === 'goMoed') {
    // מגיעים לכאן גם מהבאנרים ומכל מסך אחר, ולכן זו קביעת מחסנית ולא דחיפה:
    // "חזרה" ממועד צריכה להוביל לרשימת המועדים, לא למסך שממנו נלחץ.
    Nav.overlay = null;
    Nav.tab = 'moadim';
    Nav.stacks.moadim = [{ t: 'moed', moed: moed }];
    return render();
  }
  if (act === 'treeSel') {
    /* בחירה בעץ מחליפה את מה שנבחר ולא נערמת עליו: עשר לחיצות על עניינים
       אינן עשר לחיצות "חזרה". "חזרה" מכל בחירה מובילה למסך המועד — ובחלון
       צר, שם החלונית והעץ מתחלפים, זו החזרה מהמקורות אל העץ. */
    const st = Nav.stack();
    while (st.length && (st[st.length - 1].t === 'group' || st[st.length - 1].t === 'topic')) st.pop();
    // הגיעו לקבוצה מלשונית "לפי סוג": מתחתיה אין מסך מועד, ובחירה בעץ בונה אותו.
    const top = st[st.length - 1];
    if (!top || top.t !== 'moed' || top.moed !== moed) {
      if (!group) return Nav.push({ t: 'moed', moed: moed });
    }
    if (!group) return render();
    const topic = el.getAttribute('data-topic');
    return Nav.push(topic ? { t: 'topic', moed: moed, group: group, topic: topic }
                          : { t: 'group', moed: moed, group: group, type: '' });
  }
  if (act === 'filterLayer') {
    // שבב שכבה במסך עניין: מצב תצוגה על הנתיב, ולא מסך חדש.
    const r = Nav.route();
    r.layer = el.getAttribute('data-layer') || '';
    render();
    /* השבבים נעוצים, ולכן אפשר ללחוץ עליהם מעומק הרשימה. הרשימה המסוננת
       קצרה יותר, ובלי זה הגלילה הייתה נוחתת באמצעה או אחרי סופה — מחזירים
       את ראשה אל מתחת לשורת השבבים. */
    const list = contentEl.querySelector('#topic-list');
    if (list) {
      const top = list.getBoundingClientRect().top - contentEl.getBoundingClientRect().top +
        contentEl.scrollTop - (parseFloat(getComputedStyle(contentEl).paddingTop) || 0);
      if (contentEl.scrollTop > top) contentEl.scrollTop = top;
    }
    return;
  }
  if (act === 'goGroup') {
    return Nav.push({ t: 'group', moed: moed, group: group, type: type || '' });
  }
  if (act === 'goTopic') {
    return Nav.push({ t: 'topic', moed: moed, group: group,
                      topic: el.getAttribute('data-topic') });
  }
  if (act === 'filterType') {
    const r = Nav.route();
    r.type = type || '';
    return render();
  }
  if (act === 'moreResults') {
    const st = Nav.searchState;
    st.shown = (st.shown || Views.SEARCH_PAGE) + Views.SEARCH_PAGE;
    return render();
  }
  if (act === 'moreScan') {
    // לכל שכבה "עוד" משלה: הוא מגדיל רק אותה.
    const r = Nav.route();
    const layer = el.getAttribute('data-layer') || '';
    r.layerShown = Object.assign({}, r.layerShown);
    r.layerShown[layer] = (r.layerShown[layer] || Render.SCAN_INITIAL) + Render.SCAN_PAGE;
    return render();
  }
  if (act === 'toggleLayer') {
    const r = Nav.route();
    const id = el.getAttribute('data-layer') || '';
    r.collapsed = Object.assign({}, r.collapsed);
    if (r.collapsed[id]) delete r.collapsed[id];
    else r.collapsed[id] = true;
    return render();
  }
  if (act === 'star') {
    const next = Store.settings.favoriteMoed === moed ? null : moed;
    await Store.saveSettings({ favoriteMoed: next });
    return render();
  }
  if (act === 'open') {
    const s = findSource(el.getAttribute('data-src'));
    if (!s) return;
    /* הלחיצה השנייה של לחיצה כפולה (detail 2) אינה פעולה משלה: עם תצוגה
       מקדימה היא הייתה סוגרת את מה שהראשונה פתחה, ובלעדיה — פותחת לשונית
       שנייה, כפי שקרה עד 0.17. הכפולה עצמה פותחת בספר (dblclick למטה). */
    if (e.detail > 1) return;
    /* ספר מוצג קודם בתצוגה המקדימה (js/preview.js), כמו בספרייה ובחיפוש של
       אוצריא; קובץ וקישור אישיים נפתחים ישר, כי אין להם טקסט להציג. */
    if (s.kind === 'book' && Store.settings.preview !== false) {
      // detail 0 — Enter או רווח, ולא עכבר.
      return Preview.toggle(s, e.detail === 0);
    }
    return openInReader(s);
  }
  if (act === 'report') {
    const s = findSource(el.getAttribute('data-src'));
    if (!s) return;
    const ctx = Nav.topicContext();
    return openReport(s, ctx ? ctx.label : '');
  }
  if (act === 'addPersonal') {
    return Forms.openPersonal(null, { moed: moed, group: group, type: type });
  }
  if (act === 'editPersonal') {
    const row = Store.personal.find((p) => p.id === el.getAttribute('data-id'));
    if (row) Forms.openPersonal(row, null);
    return;
  }
  if (act === 'delPersonal') {
    const id = el.getAttribute('data-id');
    const row = Store.personal.find((p) => p.id === id);
    const ok = await Store.call('ui.showConfirm', {
      title: 'מחיקת תוכן אישי',
      message: 'למחוק את "' + (row ? row.title : '') + '"? הקובץ עצמו לא יימחק.'
    });
    if (ok) { await Store.removePersonal(id); render(); }
    return;
  }
  if (act === 'suggest') {
    return Forms.openSuggest({ moed: moed, group: group, type: type });
  }
  if (act === 'delSuggestion') {
    // שואל קודם, כמו מחיקת תוכן אישי — הצעה שנכתבה היא עבודה של המשתמש.
    const id = el.getAttribute('data-id');
    const s = Store.suggestions.find((x) => x.id === id);
    const ok = await Store.call('ui.showConfirm', {
      title: 'מחיקת הצעה',
      message: 'למחוק את ההצעה "' + (s ? s.title : '') + '"?'
    });
    if (ok) { await Store.removeSuggestion(id); render(); }
    return;
  }
  if (act === 'sendSuggestion') {
    const s = Store.suggestions.find((x) => x.id === el.getAttribute('data-id'));
    if (s) Forms.openText('הצעה למאגר', suggestionText(s));
    return;
  }
});

/* לחיצה כפולה על ספר פותחת אותו בספר, כמו בתוצאות החיפוש של אוצריא. בלי
   תצוגה מקדימה כבר הלחיצה הראשונה פתחה, ולכן כאן אין מה לעשות.

   באוצריא לחיצה אחת ממתינה עד שברור שאינה כפולה; כאן היא מגיבה מיד, ולכן
   כפולה על המקור שכבר בחלונית סוגרת אותה בלחיצה הראשונה. החלונית חוזרת
   אליו, כדי שאחרי הכפולה היא תראה את מה שנפתח. */
contentEl.addEventListener('dblclick', (e) => {
  const el = e.target.closest('[data-act="open"]');
  if (!el || Store.settings.preview === false) return;
  const s = findSource(el.getAttribute('data-src'));
  if (!s || s.kind !== 'book') return;
  if (!Preview.source || Preview.source.id !== s.id) Preview.show(s);
  openInReader(s);
});

/* קבוצה שכווצה בעץ נשארת מכווצת בציור הבא. `toggle` אינו מבעבע, ולכן
   ההאזנה בשלב הלכידה. */
contentEl.addEventListener('toggle', (e) => {
  const d = e.target;
  if (!d.classList || !d.classList.contains('tree-grp')) return;
  const tree = d.closest('.moed-tree');
  if (!tree) return;
  const m = tree.getAttribute('data-moed');
  (Render.treeOpen[m] || (Render.treeOpen[m] = {}))[d.getAttribute('data-group')] = d.open;
}, true);

contentEl.addEventListener('change', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) return;
  const act = el.getAttribute('data-act');
  const key = el.getAttribute('data-key');
  if (act === 'filter') {
    Nav.searchState.filters[key] = el.value;
    if (key === 'moed') Nav.searchState.filters.group = '';
    // הפוקוס נשאר על הבורר שהמשתמש עובד בו, ולא קופץ לשורת החיפוש.
    return runSearch({ keepFocus: true });
  }
  // הגדרה נשמרת ברגע השינוי, כמו הכוכב והפריסה — אין כפתור "שמירה" שאפשר
  // לשכוח ללחוץ עליו לפני שיוצאים מהמסך.
});

/* --------------------------------------------- שורת החיפוש הקבועה (§14) */

const searchBar = document.getElementById('globalsearch');
const searchInput = document.getElementById('search-input');
const scopeTopicBtn = document.getElementById('scope-topic');
const scopeAllBtn = document.getElementById('scope-all');
const searchClearBtn = document.getElementById('btn-search-clear');

/**
 * מעדכן את השורה אחרי כל ציור: איזה תחום מסומן, האם "בנושא זה" זמין בכלל,
 * ומה כתוב בתיבה. ערך התיבה נכתב רק כשהוא שונה בפועל, כי כתיבה מיותרת
 * מקפיצה את הסמן לסוף באמצע הקלדה.
 */
function syncSearchBar(route) {
  const st = Nav.searchState;
  const topic = Nav.topicContext();
  if (topic && route.t !== 'search') Nav.lastTopic = topic;

  scopeTopicBtn.disabled = !topic;
  scopeTopicBtn.title = topic
    ? 'חיפוש בתוך ' + topic.label
    : 'אין נושא פתוח — היכנסו למועד, לקבוצת תוכן או לעניין';

  // מסך בלי נושא מצייר "בהכל" כפעיל, אבל אינו מוחק את הבחירה עצמה: מעבר
  // חטוף להגדרות או למסך הראשי אינו אמור לאפס את התחום שהמשתמש בחר.
  const shown = topic ? st.scope : 'all';
  scopeTopicBtn.classList.toggle('is-active', shown === 'topic');
  scopeAllBtn.classList.toggle('is-active', shown !== 'topic');
  scopeTopicBtn.setAttribute('aria-pressed', String(shown === 'topic'));
  scopeAllBtn.setAttribute('aria-pressed', String(shown !== 'topic'));

  searchInput.placeholder = shown === 'topic'
    ? 'חיפוש ב' + topic.label
    : 'חיפוש בכל מועדי ישראל';
  if (searchInput.value !== st.query) searchInput.value = st.query;
  searchClearBtn.hidden = !st.query;
}

/** האם יש בכלל מה לחפש — מילה, תחום נושא, או סינון שנבחר במסך התוצאות. */
function hasSearchCriteria() {
  const st = Nav.searchState;
  if (String(st.query).trim()) return true;
  if (st.scope === 'topic' && Nav.topicContext()) return true;
  const f = st.filters;
  return !!(f.moed || f.group || f.type || f.kind || f.origin);
}

searchBar.addEventListener('click', (e) => {
  const scopeBtn = e.target.closest('[data-scope]');
  if (scopeBtn && !scopeBtn.disabled) {
    Nav.searchState.scope = scopeBtn.getAttribute('data-scope');
    // החלפת תחום על מסך שאינו התוצאות היא בחירה מראש ולא חיפוש: קופצים
    // למסך התוצאות רק כשכבר יש מה לחפש.
    if (hasSearchCriteria()) runSearch();
    else render();
    searchInput.focus();
    return;
  }
  if (e.target.closest('#btn-search-clear')) {
    Nav.searchState.query = '';
    searchInput.value = '';
    if (Nav.route().t === 'search') runSearch();
    else render();
    searchInput.focus();
  }
});

searchInput.addEventListener('keydown', (e) => {
  if (e.key === 'Enter') runSearch();
});

searchInput.addEventListener('input', () => {
  Nav.searchState.query = searchInput.value;
  searchClearBtn.hidden = !searchInput.value;
});

/** המסננים כפי שהחיפוש רואה אותם: הבחירה במסך, וההקשר שננעל ב"כאן" מעליה. */
function effectiveFilters() {
  const st = Nav.searchState;
  const f = Object.assign({}, st.filters);
  if (st.scopeCtx) {
    f.moed = st.scopeCtx.moed;
    f.group = st.scopeCtx.group;
    f.topic = st.scopeCtx.topic;
    if (st.scopeCtx.type) f.type = st.scopeCtx.type;
  }
  return f;
}

/**
 * מריץ את החיפוש ומעביר למסך התוצאות. בתחום "בנושא זה" ההקשר נכפה על
 * הפילטרים ולא מתערבב איתם, ולכן הוא ננעל ב-scopeCtx וגם מוצג במסך.
 */
function runSearch(opts) {
  const st = Nav.searchState;
  st.query = searchInput.value;

  if (st.scope === 'topic') {
    const topic = Nav.topicContext();
    if (topic) st.scopeCtx = topic;
    else st.scope = 'all';
  }
  if (st.scope !== 'topic') st.scopeCtx = null;

  st.ran = hasSearchCriteria();
  st.results = st.ran ? Store.search(st.query, effectiveFilters()) : [];
  st.shown = 0;

  Nav.overlay = null;
  /* חיפוש חדש מחזיר את לשונית החיפוש לתוצאות. בלי זה, מסך שנפתח מתוך
     התוצאות — מסמך, מועד, עניין — נשאר מעליהן, והחיפוש נראה כאילו לא
     עשה דבר: התוצאות החדשות נצבעות מתחת למסך הפתוח. */
  Nav.stacks.search = [];
  Nav.tab = 'search';
  render();
  // תוצאות חדשות מתחילות מלמעלה; render() שומר גלילה באותו מסך בכוונה.
  contentEl.scrollTop = 0;

  if (opts && opts.keepFocus) return;
  searchInput.focus();
  searchInput.setSelectionRange(searchInput.value.length, searchInput.value.length);
}

function suggestionText(s) {
  const lines = ['הצעת מקור למאגר "מועדי ישראל"', ''];
  lines.push('מקור: ' + (s.title || ''));
  if (s.bookId) lines.push('ספר: ' + s.bookId);
  if (s.ref) lines.push('מיקום: ' + s.ref);
  if (s.url) lines.push('קישור: ' + s.url);
  (s.links || []).forEach((l) => lines.push('שיוך: ' + Render.linkPath(l)));
  if (s.note) lines.push('', 'הערה: ' + s.note);
  return lines.join('\n');
}

/* ------------------------------------------------------------- דיווח */

/**
 * פותח את טופס הדיווח. אם לאוצריא כבר שמורה כתובת לחזרה — היא גוברת בכל
 * מקרה — לא מבקשים כתובת. תשובה שאינה true (כולל כשל) נחשבת "אין כתובת".
 */
async function openReport(source, where) {
  const has = await Store.call('feedback.hasReporterEmail', {});
  Forms.openReport({ source: source, where: where, needEmail: has !== true });
}

/** הטקסט שנשלח: מה שהמשתמש כתב, ואחריו כל מה שצריך כדי למצוא את המקור. */
function reportText(d) {
  const kind = d.source ? 'source' : 'general';
  const reason = Forms.REPORT_REASONS[kind].find((x) => x.id === d.reason) ||
                 Forms.REPORT_REASONS[kind][0];
  const lines = [(d.source ? 'דיווח על מקור: ' : 'דיווח: ') + reason.name];
  if (d.details.trim()) lines.push('', d.details.trim());
  const s = d.source;
  if (s) {
    lines.push('', '— פרטי המקור —');
    lines.push('מזהה: ' + s.id);
    if (s.nidon) lines.push('נידון: ' + s.nidon);
    lines.push('ספר: ' + (s.bookId || s.title || ''));
    if (s.ref) lines.push('מיקום: ' + s.ref);
    if (s.url) lines.push('קישור: ' + s.url);
    if (d.where) lines.push('נמצא במסך: ' + d.where);
    (s.links || []).forEach((l) => {
      const path = Render.linkPath(l);
      const tp = l.topic ? Store.topicById(l.topic) : null;
      if (path) lines.push('שיוך: ' + path + (tp ? ' › ' + tp.name : ''));
    });
  }
  lines.push('', 'גרסת התוסף: ' + PLUGIN_VERSION +
             ' · גרסת המאגר: ' + ((Store.central && Store.central.revision) || '—'));
  return { text: lines.join('\n'), type: reason.type };
}

/** הודעה למשתמש לפי מה שאוצריא החזירה. ביטול בדיאלוג אינו דורש הודעה. */
async function reportOutcome(res) {
  if (res === 'sent') {
    await Store.call('ui.showSuccess', { message: 'הדיווח נשלח. תודה!' });
    return true;
  }
  if (res === 'queued') {
    await Store.call('ui.showMessage', {
      message: 'אין כרגע חיבור. הדיווח נשמר ויישלח אוטומטית כשהחיבור יחזור.'
    });
    return true;
  }
  if (res === 'cancelled') return false;
  await Store.call('ui.showError', {
    message: Store.lastError && Store.lastError.code === 'unsupported'
      ? 'הגרסה הזו של אוצריא אינה תומכת בשליחת דיווחים. עדכנו את אוצריא ונסו שוב.'
      : 'שליחת הדיווח נכשלה. נסו שוב מאוחר יותר.'
  });
  return false;
}

function recomputeCurrent() {
  const list = Store.currentMoadim(Store.jewishDate);
  Nav.currentMoed = list.length ? list[0] : null;
}

/* -------------------------------------------------- מטפלי החלון הקופץ */

Forms.handlers = {
  async findBook(btn, F) {
    F.collect();
    const q = (F.draft.bookId || '').trim();
    if (q.length < 2) return;
    const data = await Store.call('library.findBooks', { query: q, limit: 8 });
    F.bookResults = Array.isArray(data) ? data : [];
    F.rerender();
    if (!F.bookResults.length) {
      await Store.call('ui.showMessage', { message: 'לא נמצא ספר בשם הזה בספרייה.' });
    }
  },

  pickBook(btn, F) {
    F.collect();
    F.draft.bookId = btn.getAttribute('data-book');
    if (!F.draft.title) F.draft.title = F.draft.bookId;
    F.bookResults = [];
    F.rerender();
  },

  async pickFile(btn, F) {
    F.collect();
    const data = await Store.call('fs.pickUserFile', { title: 'בחירת קובץ' });
    if (!data || data.cancelled) return;
    F.draft.token = data.token;
    F.draft.fileName = data.name || '';
    if (!F.draft.title) F.draft.title = data.name || '';
    F.rerender();
  },

  addLink(btn, F) {
    F.collect();
    F.draft.links.push({ moed: '', group: '', type: '' });
    F.rerender();
  },

  delLink(btn, F) {
    F.collect();
    F.draft.links.splice(Number(btn.getAttribute('data-i')), 1);
    F.rerender();
  },

  async savePersonal(btn, F) {
    const d = await validDraft(F, true);
    if (!d) return;
    if (d.id) await Store.updatePersonal(d.id, d);
    else await Store.addPersonal(d);
    F.close();
    render();
  },

  reportGeneral() {
    return openReport(null, '');
  },

  async sendReport(btn, F) {
    F.collect();
    const d = F.draft;
    // בדיווח כללי אין מקור שמסביר את עצמו, ולכן הפירוט חובה.
    if (!d.source && !d.details.trim()) {
      await Store.call('ui.showWarning', { message: 'כתבו בקצרה מה תרצו לדווח.' });
      return;
    }
    const r = reportText(d);
    const payload = { details: r.text, reportType: r.type };
    if (d.needEmail && d.email.trim()) payload.reporterEmail = d.email.trim();
    const res = await Store.call('feedback.report', payload);
    // ביטול בדיאלוג של אוצריא משאיר את הטופס פתוח, עם מה שנכתב בו.
    if (await reportOutcome(res)) F.close();
  },

  async saveSuggest(btn, F) {
    const d = await validDraft(F, false);
    if (!d) return;
    /* ההצעה נשלחת למפתח באותו ערוץ של הדיווחים. רק כשהמארח אינו מכיר את
       הקריאה (אוצריא ישנה) היא נשמרת כמו פעם, ומוצגת להעתקה. */
    const res = await Store.call('feedback.report', {
      details: suggestionText(d) + '\n\nגרסת התוסף: ' + PLUGIN_VERSION,
      reportType: 'content'
    });
    if (res === null && Store.lastError && Store.lastError.code === 'unsupported') {
      await Store.addSuggestion(d);
      Forms.openText('הצעה למאגר', suggestionText(d));
      return;
    }
    if (await reportOutcome(res)) F.close();
  }
};

/** אוסף את הטיוטה מהטופס ומאמת; מחזיר אותה עם השיוכים השלמים בלבד, או null אחרי אזהרה. */
async function validDraft(F, needsSource) {
  F.collect();
  const d = F.draft;
  const problem = validateDraft(d, needsSource);
  if (problem) {
    await Store.call('ui.showWarning', { message: problem });
    return null;
  }
  d.links = Forms.completeLinks(d.links);
  return d;
}

/** דורש כותרת, מקור, ולפחות שיוך שלם אחד — האפיון מחייב שיוך (§16). */
function validateDraft(d, needsSource) {
  if (!String(d.title || '').trim()) return 'צריך כותרת.';
  if (needsSource) {
    if (d.kind === 'book' && !String(d.bookId || '').trim()) return 'צריך לבחור ספר.';
    if (d.kind === 'file' && !d.token) return 'צריך לבחור קובץ.';
    if (d.kind === 'link' && !/^https?:\/\//i.test(String(d.url || ''))) {
      return 'הקישור צריך להתחיל ב-http או ב-https.';
    }
  }
  if (!Forms.completeLinks(d.links).length) return 'צריך שיוך אחד לפחות: מועד, קבוצת תוכן וסוג תוכן.';
  return '';
}

/* ------------------------------------------------------- סרגל וכפתורים */

document.getElementById('tabbar').addEventListener('click', (e) => {
  const el = e.target.closest('[data-tab]');
  if (el) Nav.goTab(el.getAttribute('data-tab'));
});

backBtn.addEventListener('click', () => Nav.pop());

layoutBtn.addEventListener('click', async () => {
  await Store.saveSettings({
    layout: Store.settings.layout === 'grid' ? 'list' : 'grid'
  });
  render();
});

const previewBtn = document.getElementById('btn-preview');

/** המתג אומר מה הלחיצה עליו תעשה, כמו מתג התצוגה המקדימה בחיפוש של אוצריא. */
function syncPreviewBtn() {
  const on = Store.settings.preview !== false;
  previewBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
  previewBtn.classList.toggle('is-on', on);
  previewBtn.title = on ? 'הסתר תצוגה מקדימה' : 'הצג תצוגה מקדימה';
}

previewBtn.addEventListener('click', async () => {
  const on = Store.settings.preview === false;
  await Store.saveSettings({ preview: on });
  if (!on) Preview.close();
  syncPreviewBtn();
});

document.getElementById('btn-about').addEventListener('click', async () => {
  const info = await Store.call('app.getInfo', {});
  Forms.mode = 'text';
  Forms.open('אודות', Views.about(info),
    '<button class="btn is-quiet" type="button" data-fact="reportGeneral">דיווח למפתח</button>' +
    '<button class="btn is-quiet" type="button" data-fact="cancel">סגירה</button>');
});

/* ------------------------------------------------------- מחזור החיים */

async function onBoot(payload) {
  applyTheme(payload && payload.theme);

  await Store.load();
  await Store.refreshConnectivity(payload);
  await Store.refreshJewishDate();
  recomputeCurrent();

  // התקנה טרייה לא אמורה להכריז "המאגר עודכן" על המאגר שהגיע איתה. רק מגרסה
  // שנייה והלאה יש מה להודיע עליו (§22).
  if (Store.settings.lastSeenRevision === null) {
    await Store.saveSettings({ lastSeenRevision: Store.central.revision });
  } else if (Store.hasUnseenUpdate()) {
    Nav.updateNotice = 'המאגר עודכן לגרסה ' + Store.central.revision + '.';
    await Store.saveSettings({ lastSeenRevision: Store.central.revision });
  }

  render();

  /* אינדקס החיפוש נבנה פעם אחת על כל המאגר. עדיף שייבנה עכשיו, אחרי הציור
     הראשון וכשהמסך פנוי, מאשר שהחיפוש הראשון של המשתמש יחכה לו. */
  const idle = window.requestIdleCallback || ((fn) => setTimeout(fn, 300));
  idle(() => { try { Store.searchIndex(); } catch (e) { /* החיפוש יבנה אותו בעצמו */ } });
}

// החלון הקופץ מחווט פעם אחת עם הסקריפט, ולא בכל boot: אוצריא יכולה לשלוח
// boot שני, ומאזין שהוצמד פעמיים היה שומר פעמיים.
Forms.init();
Preview.init(openInReader);

Otzaria.on('plugin.boot', onBoot);

// אוצריא מקפיאה את ה-WebView כשעוברים ללשונית אחרת ומפשירה אותו בלי טעינה
// מחדש, ולכן המצב שורד. resumed אינו נורה בטעינה ראשונה — מכאן שהעבודה
// מתחילה ב-boot וממשיכה כאן.
Otzaria.on('plugin.resumed', async () => {
  const before = Store.jewishDate;
  const wasOnline = Store.online;
  await Store.refreshJewishDate();
  // גם הקישוריות: מי שהתחבר לרשת בזמן שהתוסף היה מוקפא לא אמור להמשיך
  // לראות מסך בלי המקוון עד שיסגור ויפתח. אוצריא שומרת את התשובה 30 שניות,
  // ולכן השאלה כאן זולה.
  await Store.refreshConnectivity(null);
  const jd = Store.jewishDate;
  // יום, חודש ושנה: ל׳ בכסלו ול׳ בניסן הם אותו מספר יום ומועד אחר. תאריך
  // שלא נקרא נשאר הקודם (Store.refreshJewishDate), ולכן אינו "שינוי".
  const dayChanged = !!jd && (!before || jd.day !== before.day ||
    jd.monthName !== before.monthName || jd.year !== before.year);
  if (dayChanged) recomputeCurrent();
  if (dayChanged || Store.online !== wasOnline) render();
});

Otzaria.on('theme.changed', applyTheme);
