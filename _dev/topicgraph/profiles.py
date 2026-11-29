# -*- coding: utf-8 -*-
"""טביעת אצבע נלמדת לכל עניין, לספרים שהגרף אינו מגיע אליהם.

ספר דרוש, חסידות או שו"ת אינו מקושר שורה-לשורה לגמרא, ולכן הגרף אינו רואה
אותו. כאן לומדים מהטקסט שהגרף כן אסף: לכל עניין נבנה פרופיל של המילים
והצירופים ש**מבדילים** אותו משאר העניינים (TF-IDF, כשכל עניין הוא מסמך).
מילה שמופיעה בכל העניינים ("סוכה", "אמר") מקבלת משקל אפס מעצמה; מה שנשאר
הוא "לבוד" ו"דופן עקומה" לדפנות, "הדר" ו"חזזית" לאתרוג.

סעיף מועמד מקבל ציון דמיון (קוסינוס) לכל פרופיל, ומשויך רק אם העניין המוביל
עובר סף **וגם** גובר בבירור על השני. סעיף שמדבר על החג בכללות אינו משויך.
"""

import math
import re

from . import sections
from .selection import AMBIGUOUS_MAX

_NIKUD = re.compile('[֑-ׇ]')
_TAGS = re.compile(r'<[^>]*>')
_WORD = re.compile('[א-ת]{2,}')
_FINAL = str.maketrans('ךםןףץ', 'כמנפצ')

TOP_TERMS = 400
MIN_SIM = 0.16
MIN_LEAD = 1.3        # המוביל גדול לפחות פי 1.3 מהשני
MAX_LINES = 600


def tokens(text):
    text = _NIKUD.sub('', _TAGS.sub(' ', text or '')).translate(_FINAL)
    words = _WORD.findall(text)
    return words + [a + ' ' + b for a, b in zip(words, words[1:])]


def _text(con, line_ids):
    out = []
    ids = list(line_ids)
    for k in range(0, len(ids), 500):
        chunk = ids[k:k + 500]
        out += [r[0] or '' for r in con.execute(
            'SELECT content FROM line WHERE id IN (%s)' % ','.join('?' * len(chunk)), chunk)]
    return out


def build(con, train):
    """{topic: [lineId]} → {topic: {term: weight}} מנורמל לאורך 1."""
    tf, df = {}, {}
    for topic, lines in train.items():
        counts = {}
        for content in _text(con, lines):
            for w in tokens(content):
                counts[w] = counts.get(w, 0) + 1
        # מילה שהופיעה פעם אחת היא רעש של מקור יחיד, לא סימן של העניין.
        counts = {w: c for w, c in counts.items() if c >= 3}
        tf[topic] = counts
        for w in counts:
            df[w] = df.get(w, 0) + 1
    n = len(train)
    profiles = {}
    for topic, counts in tf.items():
        total = sum(counts.values()) or 1
        vec = {w: (c / total) * math.log(n / df[w]) for w, c in counts.items() if df[w] < n}
        top = sorted(vec.items(), key=lambda kv: -kv[1])[:TOP_TERMS]
        norm = math.sqrt(sum(v * v for _, v in top)) or 1
        profiles[topic] = {w: v / norm for w, v in top}
    return profiles


def similarity(profiles, words):
    counts = {}
    for w in words:
        counts[w] = counts.get(w, 0) + 1
    # אורך הסעיף נמדד רק על אוצר המילים של הפרופילים: השאר אינו אומר דבר.
    vocab = {w for p in profiles.values() for w in p}
    norm = math.sqrt(sum(c * c for w, c in counts.items() if w in vocab)) or 1
    return {t: sum(c * p[w] for w, c in counts.items() if w in p) / norm
            for t, p in profiles.items()}


def decide(sims):
    """(topic, sim, ambiguous) או None.

    ambiguous: המוביל עובר את הסף אבל אינו גובר בבירור על השני — סעיף שמדבר על
    החג בכללות או על שני עניינים. בעבר נזרק; עכשיו נשמר בציון שמתחת לסף התצוגה,
    כדי שסיווג מדויק יותר (candidates.py) יראה אותו ויכריע.
    """
    ranked = sorted(sims.items(), key=lambda kv: -kv[1])
    if not ranked or ranked[0][1] < MIN_SIM:
        return None
    ambiguous = len(ranked) > 1 and ranked[0][1] < MIN_LEAD * ranked[1][1]
    return ranked[0][0], ranked[0][1], ambiguous


def classify(con, profiles, candidates):
    """candidates: [(bookId, tocEntryId, lineIndex)] → קטעים."""
    found = []
    for book, toc, index in candidates:
        rows = sections.lines(con, toc, MAX_LINES)
        words = [w for (_, content) in rows for w in tokens(content)]
        if len(words) < 80:
            continue
        hit = decide(similarity(profiles, words))
        if hit:
            topic, sim, ambiguous = hit
            p = {'topic': topic, 'bookId': book, 'toc': toc, 'index': index,
                 'lines': len(rows), 'via': 'profile',
                 'score': round(min(AMBIGUOUS_MAX if ambiguous else 0.6, 0.25 + sim), 3)}
            if ambiguous:
                p['ambiguous'] = 'lead'
            found.append(p)
    return found


def affinity(con, profiles, passages, family=None, measure=None):
    """כמה הסעיף של כל קטע **דן** בעניין שלו, ולא רק מזכיר אותו.

    `sim`   דמיון הטקסט של הסעיף לפרופיל העניין שלו.
    `rival` הדמיון הגבוה ביותר לעניין ממשפחה אחרת (`family`: עניין → משפחה,
            למשל המועד). תשובה על ביטול חמץ שמצטטת אגב את סוכה דף ד. דומה
            לענייני החמץ הרבה יותר מאשר ל"גובה הסוכה" — וזה מה שמסגיר אותה.

    `marks` מה ש-`measure(text)` של התחום מחזיר על הסעיף (למשל אילו מועדים
            מוזכרים בו), לשער של התחום.

    הטקסט של סעיף נקרא ונמדד פעם אחת, מול כל הפרופילים יחד (אינדקס הפוך).
    """
    family = family or {}
    index, vocab = {}, set()
    for topic, prof in profiles.items():
        for w, v in prof.items():
            index.setdefault(w, []).append((topic, v))
            vocab.add(w)
    sims_of, marks_of = {}, {}
    for p in passages:
        toc = p.get('toc')
        if p['topic'] not in profiles or not toc:
            p['sim'], p['rival'], p['rival_same'], p['marks'] = 0.0, 0.0, 0.0, {}
            continue
        if toc not in sims_of:
            counts, raw = {}, []
            for _, c in sections.lines(con, toc, MAX_LINES):
                if measure:
                    raw.append(c or '')
                for w in tokens(c):
                    if w in vocab:
                        counts[w] = counts.get(w, 0) + 1
            marks_of[toc] = measure(' '.join(raw)) if measure else {}
            norm = math.sqrt(sum(c * c for c in counts.values())) or 1
            sims = {}
            for w, c in counts.items():
                for topic, v in index[w]:
                    sims[topic] = sims.get(topic, 0.0) + c * v / norm
            sims_of[toc] = sims
        sims = sims_of[toc]
        mine = family.get(p['topic'])
        p['sim'] = round(sims.get(p['topic'], 0.0), 3)
        p['marks'] = marks_of[toc]
        p['rival'] = round(max([v for t, v in sims.items() if family.get(t) != mine] or [0.0]), 3)
        # `rival_same`: העניין הדומה ביותר מאותה משפחה. לא מפיל את הסעיף — המועד
        # נכון — אבל מסגיר שהעניין המדויק אינו בטוח.
        p['rival_same'] = round(max([v for t, v in sims.items()
                                     if family.get(t) == mine and t != p['topic']] or [0.0]), 3)
