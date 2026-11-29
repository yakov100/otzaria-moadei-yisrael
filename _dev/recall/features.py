# -*- coding: utf-8 -*-
"""תכונות למסנן הנלמד: מילים וצירופים של יחידה, כששמות המועדים ממוסכים.

המסנן אמור למצוא קטעים שעוסקים במועד **בלי** להזכיר את שמו (הדלקת נר, ארבע
כוסות, תקיעת שופר). אילו ראה את השמות, היה לומד רק "שם המועד = מועד" — וזה
כבר מה שהסריקה עושה. לכן כל מונח מ-`moed_terms.TERMS` מוחלף באסימון אחד
(MOED), והמסווג נאלץ ללמוד מהמושגים שמסביב.

המודול אינו מדפיס טקסט.
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # _dev
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import moed_terms as mt  # noqa: E402
from topicgraph import sections  # noqa: E402

MOED = 'MOED'           # האסימון שמחליף שם מועד (אותיות לטיניות — לא יתנגש במילה עברית)
MAX_LINES = 400         # שורות ראשונות של היחידה; מספיק לזהות נושא, וחוסך קריאה
MIN_PAIR = 2            # צירוף נכנס כתכונה רק אם חזר ביחידה
_FINAL = str.maketrans('ךםןףץ', 'כמנפצ')
_STRIP = str.maketrans('', '', '"\'')


def masked_words(text, counts=None):
    """מילים מנורמלות של הטקסט, וכל רצף שתואם מונח מועד → MOED.
    counts (מילון, לא חובה) מקבל את ספירת האזכורים לכל מועד, כמו find_moadim."""
    words = mt.WORD_RE.findall(mt.normalize(text))
    out = []
    i, n = 0, len(words)
    while i < n:
        step, hit = 0, None
        for stem in mt._stems(words[i]):
            for seq, moed in mt._BY_FIRST.get(stem, ()):
                k = len(seq)
                if k == 1 or tuple(words[i + 1:i + k]) == seq[1:]:
                    step, hit = k, moed
                    break
            if step:
                break
        if step:
            out.append(MOED)
            if counts is not None:
                counts[hit] = counts.get(hit, 0) + 1
            i += step
            continue
        w = words[i].translate(_STRIP).translate(_FINAL)
        if len(w) >= 2:
            out.append(w)
        i += 1
    return out


def bag(words, min_pair=MIN_PAIR):
    """{תכונה: משקל}: מילים וזוגות מילים, log(1+tf). זוג נשמר רק אם חזר min_pair
    פעמים ביחידה (צירוף שחוזר הוא סימן של הנושא; צירוף חד-פעמי רק מנפח זיכרון),
    וזוג שכולו MOED אינו תכונה."""
    tf, pairs = {}, {}
    for w in words:
        tf[w] = tf.get(w, 0) + 1
    for a, b in zip(words, words[1:]):
        if a == MOED and b == MOED:
            continue
        k = a + ' ' + b
        pairs[k] = pairs.get(k, 0) + 1
    tf.update((k, v) for k, v in pairs.items() if v >= min_pair)
    return {k: math.log1p(v) for k, v in tf.items()}


def unit_bag(con, toc, limit=MAX_LINES, counts=None):
    """התכונות של יחידה מהספרייה (קריאה בלבד)."""
    words = []
    for _, content in sections.lines(con, toc, limit):
        words += masked_words(content or '', counts)
    return bag(words)
