# -*- coding: utf-8 -*-
"""מדיניות הבחירה: מה מכל מה שהגרף מצא ראוי להיות מוצג תחת עניין.

הגרף מוצא הכול — גם את מראי המקומות שכל לומד מגיע אליהם לבד: מפרשי הדף,
נושאי הכלים של השולחן ערוך והרמב"ם. אלה **אינם** המטרה. המטרה היא מה שאינו
יושב על הסדר: תשובה בספר שו"ת, מערכה למדנית, דרשה — ספר "חופשי" שדן בעניין
במקום שלא היית מנחש.

שלושה סוגים נשארים:
  makor     מקור הדין עצמו — שורות העוגן והגשר (גמרא, משנה, רמב"ם, שו"ע).
  free      קטע בספר חופשי: ספר שאינו פירוש צמוד לספר אחר (`book_base_text`).
            קטע = סעיף שלם (תשובה, דרוש), והציון עולה עם מספר ההפניות שבו
            אל שורות הליבה של העניין — אזכור אחד הוא אגב, שלושה הם דיון.
  mefarshim מפרש צמוד נכנס רק על **נקודה חמה**: שורת ליבה שהרבה ספרים
            חופשיים מפנים אליה. שם הדיון רחב, וראוי להביא גם את המפרשים.
"""

HOT = 10              # ספרים חופשיים שונים שמפנים לשורת ליבה → נקודה חמה
MAX_MAKOR_SCORE = 2.0


def free_books(con, open_categories=()):
    """מזהי הספרים שאינם פירוש צמוד לספר אחר.

    שלושה סימנים לספר צמוד, ודי באחד: הספרייה רשמה לו ספר בסיס; הוא הצד
    המפרש בעשרות קשרי פירוש; או ששמו "X על Y" כש-Y הוא ספר בספרייה.

    `open_categories` (policy.open_categories): קטגוריות עליונות שכל ספריהן
    חופשיים גם כשהם צמודים — פירוש על המחזור דן בתפילת היום, והמשתמש רוצה אותו.
    """
    attached = {b for (b,) in con.execute('SELECT DISTINCT bookId FROM book_base_text')}
    kinds = [i for i, n in con.execute('SELECT id, name FROM connection_type')
             if n in ('COMMENTARY', 'SUPER_COMMENTARY', 'DIBUR_HAMATCHIL',
                      'ELUCIDATION', 'EXPLICATION')]
    attached |= {b for b, n in con.execute(
        'SELECT targetBookId, COUNT(*) FROM link WHERE connectionTypeId IN (%s) '
        'GROUP BY targetBookId' % ','.join('?' * len(kinds)), kinds) if n >= 30}
    titles = dict(con.execute('SELECT id, title FROM book'))
    known = set(titles.values())
    for bid, title in titles.items():
        if ' על ' in title:
            base = title.split(' על ', 1)[1].strip()
            if base in known or base.replace('מסכת ', '') in known                     or any(base.startswith(k) for k in ('שולחן ערוך', 'שלחן ערוך', 'משנה תורה',
                                                        'אורח חיים', 'התורה', 'משנה ')):
                attached.add(bid)
    # חז"ל ומקרא הם מקור ולא דיון; ספרות עזר (אנציקלופדיות, מילונים) אינה דיון כלל.
    attached |= {b for (b,) in con.execute(
        'SELECT bg.bookId FROM book_generation bg JOIN generation g ON g.id = bg.generationId '
        "WHERE g.name IN ('חז\"ל', 'תורה שבכתב', 'תרגומים')")}
    attached |= {b for (b,) in con.execute(
        'SELECT b.id FROM book b JOIN category_closure cc ON cc.descendantId = b.categoryId '
        "JOIN category c ON c.id = cc.ancestorId WHERE c.parentId IS NULL AND c.title IN "
        "('ספרות עזר', 'מילונים וספרי יעץ', 'אודות התוכנה', 'תלמוד בבלי', 'תלמוד ירושלמי', "
        "'משנה', 'תוספתא')")}
    opened = set()
    if open_categories:
        opened = {b for (b,) in con.execute(
            'SELECT b.id FROM book b JOIN category_closure cc ON cc.descendantId = b.categoryId '
            'JOIN category c ON c.id = cc.ancestorId WHERE c.parentId IS NULL AND c.title IN (%s)'
            % ','.join('?' * len(open_categories)), list(open_categories))}
    return (set(titles) - attached) | opened


def on_the_seder(passages):
    """קטעים בספר "חופשי" שבכל זאת יושבים על הסדר: כותרת הסעיף שלהם היא כותרת
    הסעיף של מקור הדין עצמו ("סימן תרלג" בערוך השולחן). מחזיר את המפתחות."""
    heads = {}
    for p in passages:
        if p['via'] in ('anchor', 'bridge') and p.get('head'):
            heads.setdefault(p['topic'], set()).add(p['head'])
    return {(p['topic'], p['bookId'], p['toc']) for p in passages
            if p.get('head') and p['head'] in heads.get(p['topic'], ())}


def select(passages, free, talmudic_lines=None):
    """מסנן ומדרג מחדש. כל קטע מקבל `kind`: makor / free / mefarshim."""
    seder = on_the_seder(passages)
    is_free = lambda p: p['bookId'] in free and (p['topic'], p['bookId'], p['toc']) not in seder
    # חום: לכל (עניין, שורת ליבה) — כמה ספרים חופשיים שונים נשענים עליה.
    citing = {}
    for p in passages:
        if is_free(p) and p['via'] not in ('anchor', 'bridge'):
            for core in p.get('cores', []):
                citing.setdefault((p['topic'], core), set()).add(p['bookId'])
    heat = {k: len(v) for k, v in citing.items()}
    # "חמה" היא יחסית לעניין: העשירון העליון של שורות הליבה שלו, ולא פחות מ-HOT.
    bar = {}
    for (topic, _), n in heat.items():
        bar.setdefault(topic, []).append(n)
    bar = {t: max(HOT, sorted(v)[int(len(v) * 0.9)]) for t, v in bar.items()}

    # ספר חופשי: כל הקטעים שלו באותו סעיף ובאותו עניין הם דיון אחד. המקור נפתח
    # בשורת הפתיחה של הסעיף; ביחידה ענקית (ספר בלי סעיפים, build-topics.to_units
    # השאיר לכל קטע את שורתו) — בשורה שהגרף קשר הכי חזק לעניין, המוקדמת בשוויון.
    merged, out = {}, []
    for p in passages:
        if p['via'] in ('anchor', 'bridge'):
            out.append(dict(p, kind='makor', score=min(MAX_MAKOR_SCORE, 1 + p['score'])))
        elif is_free(p):
            key = (p['topic'], p['bookId'], p['toc'])
            m = merged.get(key)
            if m is None:
                merged[key] = dict(p, kind='free', refs=max(1, p['lines']), line_score=p['score'])
            else:
                m['refs'] += max(1, p['lines'])
                if p.get('unit') == 'huge':
                    if (p['score'], -p['index']) > (m['line_score'], -m['index']):
                        m['index'], m['line_score'] = p['index'], p['score']
                else:
                    m['index'] = min(m['index'], p['index'])
                m['cores'] = sorted(set(m['cores']) | set(p.get('cores', [])))
        else:
            hot = max([heat.get((p['topic'], c), 0) for c in p.get('cores', [])] or [0])
            # נושאי הכלים של השו"ע והרמב"ם אינם נכנסים גם על נקודה חמה: מפרש
            # נכנס רק כשהוא עומד על שורת גמרא או משנה שנידונה הרבה.
            on_talmud = talmudic_lines is None or any(c in talmudic_lines for c in p.get('cores', []))
            if on_talmud and hot >= bar.get(p['topic'], HOT)                     and p['via'] not in ('structure', 'profile'):
                out.append(dict(p, kind='mefarshim', heat=hot,
                                score=round(p['score'] * min(1.0, hot / 10.0 + 0.5), 3)))
    for m in merged.values():
        out.append(m)
    return out


RIVAL = 1.2           # עניין ממשפחה אחרת גובר פי כך על העניין הזה → הסעיף אינו שלו
RIVAL_SAME = 1.3      # עניין אחר של אותו מועד גובר פי כך → העניין דו-משמעי (מסומן, לא נזרק)
AMBIGUOUS_MAX = 0.44  # ציון מרבי לקטע דו-משמעי: מתחת לסף התצוגה, אבל נראה למסווג
PASSING = 0.04        # הפניה יחידה בסעיף שאינו דומה לעניין כלל — אזכור אגב
VIA_BRIDGE = 0.1      # דמיון מזערי לסעיף שהגיע רק דרך שורת גשר ולא מזכיר מועד


def rank_free(passages):
    """ציון סופי לקטעים החופשיים, אחרי ש-`profiles.affinity` מדד את `sim`.

    שני סימנים לדיון של ממש: כמה פעמים הסעיף מפנה אל מקור הדין, וכמה הלשון
    שלו היא לשון העניין. הפניה אחת בלי שום דמיון היא אזכור אגב, ונופלת.
    """
    # שורת גשר רחוקה מהעניין צעד אחד: טור חו"מ תיח (נזקי אש) נכנס ל"מאי חנוכה"
    # בגלל "נר חנוכה פטור" שבסוגיית הגמל, ומה שמקושר אליו דן בנזקין ובגרמא.
    anchors, bridges = {}, {}
    for p in passages:
        if p['via'] in ('anchor', 'bridge'):
            side = anchors if p['via'] == 'anchor' else bridges
            side.setdefault(p['topic'], set()).update(p.get('cores', []))
    out = []
    for p in passages:
        if p.get('kind') != 'free':
            out.append(p)
            continue
        sim = p.get('sim', 0.0)
        # נשען רק על שורות גשר, לא מזכיר שום מועד ואינו דומה לעניין: הגיע
        # בקפיצה שנייה בלי קשר של תוכן.
        cores = set(p.get('cores', []))
        if cores and cores <= bridges.get(p['topic'], set()) - anchors.get(p['topic'], set())                 and not p.get('marks') and sim < VIA_BRIDGE:
            continue
        # הסעיף דומה לעניין ממשפחה אחרת בבירור יותר מאשר לעניין הזה: הוא דן
        # שם, וכאן רק ציטט. ארבע הפניות ומעלה הן דיון גם כשהנושא הראשי אחר.
        if p.get('rival', 0.0) > RIVAL * max(sim, 0.01) and p.get('refs', 1) < 4:
            continue
        # עניין אחר של אותו מועד דומה יותר: אולי הסעיף שלו. המועד נכון, ולכן לא
        # זורקים אלא מסמנים — סיווג מדויק יותר יכריע בין השניים.
        if (p.get('rival_same', 0.0) > RIVAL_SAME * max(sim, 0.01) and p.get('refs', 1) < 4
                and not p.get('ambiguous')):
            p['ambiguous'] = 'rival'
        if p['via'] == 'profile':
            cap = AMBIGUOUS_MAX if p.get('ambiguous') == 'lead' else 1.0
            p['score'] = round(min(cap, 0.35 + 1.6 * sim), 3)
        else:
            if p['refs'] == 1 and sim < PASSING:
                continue
            p['score'] = round(min(1.0, 0.3 + 0.1 * min(p['refs'], 4) + 1.6 * sim), 3)
        out.append(p)
    return out
