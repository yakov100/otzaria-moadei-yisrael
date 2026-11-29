# -*- coding: utf-8 -*-
"""התפשטות מעוגני העניין על גרף הקישורים של הספרייה, ואיחוד שורות לקטעים.

שלושה צעדים, וכל אחד מחליש את הציון:

  גשר    עין משפט ומשנה-בתלמוד מחברים את ספרי היסוד זה לזה: מסימן בשו"ע אל
         שורות הגמרא שהוא נפסק מהן, ומהן אל הרמב"ם והמשנה. כך די בעוגן אחד.
  פירוש  מכל שורת ליבה (עוגן או גשר) אל כל מה שמקושר אליה — מפרשים, נושאי
         כלים, מקבילות, ציטוטים — במשקל לפי סוג הקשר.
  משנה   ממפרש אל מי שכותב עליו (פני יהושע על תוספות), צעד אחד ולא יותר.

שורה שהגיעה מכמה עניינים נשארת רק באלה שציונם קרוב למוביל: סימן אחד בשו"ע
אינו הופך את כל דף הגמרא לשייך לו.
"""

import math

# משקל לפי connection_type.name. מה שלא כאן אינו נחצה.
BRIDGE = {'EIN_MISHPAT': 0.9, 'MISHNAH_IN_TALMUD': 0.85}
SPREAD = {
    'COMMENTARY': 1.0, 'DIBUR_HAMATCHIL': 1.0, 'ELUCIDATION': 1.0, 'EXPLICATION': 1.0,
    'SUPER_COMMENTARY': 0.9, 'PARSHANUT': 0.9, 'LAW': 0.8, 'SUMMARY': 0.8,
    'EIN_MISHPAT': 0.8, 'MISHNAH_IN_TALMUD': 0.8,
    'ESSAY': 0.7, 'REFERENCE': 0.6, 'QUOTATION': 0.6, 'MIDRASH': 0.6, 'SOURCE': 0.6,
    'SIFREI_MITZVOT': 0.6, 'RELATED': 0.5, 'OTHER': 0.5, 'LINKER': 0.5,
    'MESORAT_HASHAS': 0.45,
}
# מי שהגיע בקשר פירוש ממש, ממנו ממשיכים צעד אחד אל מי שכותב עליו.
COMMENTARY_LIKE = {'COMMENTARY', 'DIBUR_HAMATCHIL', 'ELUCIDATION', 'EXPLICATION',
                   'SUPER_COMMENTARY'}
SECOND = {'COMMENTARY': 0.6, 'SUPER_COMMENTARY': 0.6, 'DIBUR_HAMATCHIL': 0.6,
          'OTHER': 0.45, 'REFERENCE': 0.45}

MIN_SCORE = 0.25
KEEP_RATIO = 0.75     # עניין נשאר לשורה רק אם ציונו ≥ 0.75 מהמוביל
MAX_TOPICS = 2
GAP = 3               # שורות מקושרות במרחק כזה מתאחדות לקטע אחד
HUB_BRIDGE = 12       # מעל מספר כזה של קשרי גשר השורה היא צומת, ואין ממשיכים ממנה
HUB_SPREAD = 150      # מעל מספר כזה של קשרים, עוצמת ההעברה יורדת


def connection_types(con):
    return {i: n for i, n in con.execute('SELECT id, name FROM connection_type')}


def neighbours(con, line_ids, weights, types):
    """[(fromLine, toLine, typeName)] בשני הכיוונים, רק בסוגים שב-`weights`."""
    wanted = [i for i, n in types.items() if n in weights]
    marks = ','.join('?' * len(wanted))
    out = []
    ids = list(line_ids)
    for k in range(0, len(ids), 400):
        chunk = ids[k:k + 400]
        q = ','.join('?' * len(chunk))
        for a, b, t in con.execute(
                'SELECT sourceLineId, targetLineId, connectionTypeId FROM link '
                'WHERE sourceLineId IN (%s) AND connectionTypeId IN (%s)' % (q, marks),
                chunk + wanted):
            out.append((a, b, types[t]))
        for a, b, t in con.execute(
                'SELECT targetLineId, sourceLineId, connectionTypeId FROM link '
                'WHERE targetLineId IN (%s) AND connectionTypeId IN (%s)' % (q, marks),
                chunk + wanted):
            out.append((a, b, types[t]))
    return out


def spread(con, anchors, types=None):
    """מזהי שורות העוגן → {lineId: (score, via)}; `via` הוא הצעד האחרון."""
    types = types or connection_types(con)
    # הערך: (ציון, הצעד האחרון, שורת הליבה שממנה הגענו).
    core = {i: (1.0, 'anchor', i) for i in anchors}

    # גשר: פעמיים, כדי להגיע משו"ע דרך הגמרא אל הרמב"ם והמשנה.
    frontier = set(anchors)
    for hop in range(2):
        nxt = set()
        edges = neighbours(con, frontier, BRIDGE, types)
        degree = {}
        for a, b, t in edges:
            degree[a] = degree.get(a, 0) + 1
        for a, b, t in edges:
            if b is None:
                continue
            # צומת: שורה שעין-משפט מקשר אותה לעשרות הלכות (שורת סמ"ג שלמה,
            # למשל) אינה שייכת לעניין אחד, ומה שמעבר לה אינו שייך אליו כלל.
            if hop > 0 and degree[a] > HUB_BRIDGE:
                continue
            s = core[a][0] * BRIDGE[t]
            if s >= MIN_SCORE and s > core.get(b, (0,))[0]:
                core[b] = (s, 'bridge', b)
                nxt.add(b)
        frontier = nxt

    # צומת נשאר צומת גם בצעד הבא: קשרי הגשר שלו אינם נחצים גם כ"פירוש".
    bridge_degree = {}
    for a, b, t in neighbours(con, core, BRIDGE, types):
        bridge_degree[a] = bridge_degree.get(a, 0) + 1
    hubs = {l for l, n in bridge_degree.items() if n > HUB_BRIDGE and core[l][1] != 'anchor'}

    found = dict(core)
    commentary = set()
    edges = [e for e in neighbours(con, core, SPREAD, types)
             if not (e[0] in hubs and e[2] in BRIDGE)]
    degree = {}
    for a, b, t in edges:
        degree[a] = degree.get(a, 0) + 1
    for a, b, t in edges:
        if b is None or b in core:
            continue
        # אותו ריסון בפירוש: שורה שמאות מקומות מקושרים אליה (פסוק, משנה
        # ידועה) מעבירה את העניין הלאה בעוצמה שקטנה עם מספר הקשרים.
        damp = min(1.0, (HUB_SPREAD / degree[a]) ** 0.5)
        s = core[a][0] * SPREAD[t] * damp
        if s >= MIN_SCORE and s > found.get(b, (0,))[0]:
            found[b] = (s, t, a)
            if t in COMMENTARY_LIKE:
                commentary.add(b)

    for a, b, t in neighbours(con, commentary, SECOND, types):
        if b is None or b in core:
            continue
        s = found[a][0] * SECOND[t]
        if s >= MIN_SCORE and s > found.get(b, (0,))[0]:
            found[b] = (s, 'second:' + t, found[a][2])
    return found


def assign(per_topic):
    """{topic: {line: (score, via)}} → {line: [(topic, score, via)]}, רק המובילים."""
    by_line = {}
    for topic, lines in per_topic.items():
        for line, v in lines.items():
            by_line.setdefault(line, []).append((topic, v[0], v[1]) + tuple(v[2:3]))
    for line, lst in by_line.items():
        lst.sort(key=lambda x: -x[1])
        best = lst[0][1]
        by_line[line] = [x for x in lst if x[1] >= best * KEEP_RATIO][:MAX_TOPICS]
    return by_line


def passages(line_info, by_line):
    """שורות → קטעים. `line_info`: {lineId: (bookId, lineIndex, tocEntryId)}.

    קטע הוא רצף שורות מקושרות באותו ספר, באותו סעיף ובאותו עניין, שהמרחק בין
    שכנות בו אינו עולה על GAP. הציון: המרבי, בתוספת קטנה לפי מספר השורות.
    """
    rows = {}
    for line, topics in by_line.items():
        if line not in line_info:
            continue
        book, idx, toc = line_info[line]
        for item in topics:
            topic, score, via = item[:3]
            rows.setdefault((topic, book, toc), []).append((idx, score, via) + tuple(item[3:4]))

    out = []
    for (topic, book, toc), lst in rows.items():
        lst.sort()
        group = [lst[0]]
        for item in lst[1:] + [None]:
            if item is not None and item[0] - group[-1][0] <= GAP:
                group.append(item)
                continue
            best = max(group, key=lambda x: x[1])
            # קטע שיש בו שורות עוגן נפתח בשורת העוגן הראשונה, לא בשורת גשר שקדמה לה
            # באותו סעיף: שבת כג. מעוגן ב"המדליק נר של חנוכה צריך לברך" (שורה ו), ושורות
            # קודמות באותו עמוד מקושרות דרך הרי"ף — בלי זה "ברכות ההדלקה" נפתח בראש העמוד (12.11.2026).
            anchored = [g[0] for g in group if g[2] == 'anchor']
            out.append({
                'topic': topic, 'bookId': book, 'toc': toc,
                'index': anchored[0] if anchored else group[0][0], 'lines': len(group),
                'score': round(best[1] + 0.05 * math.log(len(group)), 3),
                'via': best[2],
                # שורות הליבה שהקטע נשען עליהן — לזיהוי נקודות שנידונו הרבה.
                'cores': sorted({g[3] for g in group if len(g) > 3}),
            })
            if item is not None:
                group = [item]
    return out


def refine(con, passages, per_topic):
    """קטע גשר שנחת על שורת הפתיחה של סעיף, כשהשורה היא צומת — עין משפט מפנה
    אליה מעשרות מקומות, כי היא "הסימן" כולו — עובר אל השורה בסעיף שמקושרת
    לשורות הליבה של העניין עצמו. סמ"ג עשה כז פותח בברכת המזון, ובסופו ברכת
    הלבנה; שו"ע תכו מפנה אל הפתיחה, וסנהדרין מב. אל שורת ברכת הלבנה (6.10.2026).
    בלי שורה כזאת — הקטע נשאר בפתיחה. מחזיר את מספר הקטעים שזזו."""
    moved = 0
    for p in passages:
        if p['via'] != 'bridge' or not p.get('toc'):
            continue
        rows = con.execute('SELECT l.id, l.lineIndex FROM line l JOIN line_toc lt ON lt.lineId = l.id '
                           'WHERE lt.tocEntryId = ? ORDER BY l.lineIndex', (p['toc'],)).fetchall()
        own = [lid for lid, i in rows if i == p['index']]
        # שורת הפתיחה: לכל היותר שורת כותרת אחת לפניה.
        if not own or sum(1 for _, i in rows if i < p['index']) > 1:
            continue
        n = con.execute('SELECT COUNT(*) FROM link WHERE sourceLineId = ? OR targetLineId = ?',
                        (own[0], own[0])).fetchone()[0]
        if n <= HUB_BRIDGE:
            continue
        core = {l for l, v in per_topic.get(p['topic'], {}).items() if v[1] in ('anchor', 'bridge')}
        index = {lid: i for lid, i in rows if i > p['index']}
        if not index or not core:
            continue
        ids = list(index)
        hits = {}
        for k in range(0, len(ids), 500):
            chunk = ids[k:k + 500]
            q = ','.join('?' * len(chunk))
            for a, b in con.execute(
                    'SELECT sourceLineId, targetLineId FROM link WHERE sourceLineId IN (%s) '
                    'UNION ALL SELECT targetLineId, sourceLineId FROM link WHERE targetLineId IN (%s)'
                    % (q, q), chunk + chunk):
                if b in core:
                    hits[a] = hits.get(a, 0) + 1
        if hits:
            best = max(hits, key=lambda l: (hits[l], -index[l]))
            p['index'] = index[best]
            moved += 1
    return moved
