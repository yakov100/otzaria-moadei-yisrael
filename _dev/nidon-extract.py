# -*- coding: utf-8 -*-
"""
הכנת קלט לניסוח שורת "הנידון" של כל מקור שנכנס לתוסף מתוך מנוע העניינים.

הנידון נכתב לפי הסעיף (toc) ולא לפי העניין: אותו סעיף יכול להופיע תחת כמה
עניינים, והנושא שלו אחד. סעיפים שכבר יש להם נידון ב-`nidon.json` מדולגים,
כך שבנייה מחדש שולחת לניסוח רק את מה שנוסף.

מקור מהגרף שנכנס בגלל שורה באמצע סעיף ארוך (גשר מסימן בשו"ע אל הלכה ח בפרק
של הרמב"ם, אל אמצע דף גמרא) מקבל נידון משלו, במפתח "toc@שורה", על הטקסט
שמהשורה ההיא: פתיחת הסעיף עוסקת בדבר אחר, והנידון שלה מטעה (קטנים פטורים מן
הסוכה תחת "שיעור הסוכה").

פלט: `_dev/nidon/in/batch-NNN.jsonl`, שורה לכל סעיף:
    {"toc", "book", "head", "text"}   — toc: המפתח (מספר, או "toc@שורה");
    text: פתיחת הסעיף (או הטקסט מהשורה), טקסט נקי, עד 700 תווים.

    python _dev/nidon-extract.py [--size 60]
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from topicgraph import sections  # noqa: E402
from topicgraph.kin import family  # noqa: E402
from topicgraph.library import connect  # noqa: E402
from devload import load_script as load  # noqa: E402

CACHE = os.path.join(HERE, 'nidon.json')
IN_DIR = os.path.join(HERE, 'nidon', 'in')
TEXT_LEN = 700
# שורה שלפניה בסעיף יותר מכך תווים אינה בפתיחה שהנידון של הסעיף נכתב עליה.
MID = 600


def plain(html):
    """טקסט נקי מתוך שורות הספר: בלי תגיות, בלי רווחים כפולים."""
    text = re.sub(r'<[^>]+>', ' ', html or '')
    text = text.replace('&nbsp;', ' ')
    return re.sub(r'\s+', ' ', text).strip()


# נטפרי חוסם את כל הבקשה בגלל מילה אחת, בלי להבין הקשר: מילים תמימות בלשון
# הגמרא ובהלכה נחסמות כי בעברית המדוברת יש להן משמעות גסה. אותרו בחיפוש בינארי
# (בדיקונים שקוראים חמש שורות, ואחר כך שורה אחת). הרשימה כתובה בתעתיק ולא
# בעברית, כדי שגם הקובץ הזה לא ייחסם כשהוא נקרא. תווים: ' = א, $ = ש, E = ע,
# x = ח, T = ט, c = צ, q = ק.
MASKED_STEMS = ("zyyn", "'wns", "btwl", "znwt", "zwnh", "zwnwt", "Erwh", "Erwwt",
                "Erywt", "t$my$", "bEylh", "bEylt", "bwEl", "ny'wp", "nw'p",
                "m$gl", "pylg$",
                # גל שני (8 אצוות חסומות, השוואה מול 1031 סעיפים נקיים):
                "srswr", "txtwn", "'ns", "n'ns", "n'p", "mn'p", "zynt", "bEwl", "$wkbwt",
                # גל שלישי (17 חמישיות חסומות מול 4000 סעיפים נקיים):
                "'ndrwgyn", "'nws", "znwn", "Erl", "mzdwwg", "hnyq", "$pxt", "$pxwt",
                # גל רביעי (סט הזהב, 23.9.2026): כתיב חסר של "מזונות"
                "zwnt",
                # גל חמישי (נידונים, 24.9.2026): אבל לפני הקבורה; הכשדים (תת-מחרוזת)
                "'wnn", "$dyym", "$dyh", "mcyc", "qyny", "xzyyh",
                # גל שישי (פסח, 25.9.2026): "ואת ... ועריה" (יחזקאל טז) בדרשות פסח
                "Erwm", "Eyrwm",
                # המסנן משקלל: "מפתה" לבדה עוברת, ועם הקשר (אברי האיש, מתלבש) חוסמת
                "pth", "pytwy")
_TR = dict(zip("'bgdhwzxTyklmnsEpcqr$t", 'אבגדהוזחטיכלמנסעפצקרשת'))
_FINAL = dict(zip('כמנפצ', 'ךםןףץ'))


def _hebrew(stem):
    word = ''.join(_TR[c] for c in stem)
    return word[:-1] + _FINAL.get(word[-1], word[-1])


_STEMS = [_hebrew(s) for s in MASKED_STEMS]
_MASK = re.compile('(?<![א-ת])[והבלמשכד]{0,3}(?:%s)[א-ת]{0,3}(?![א-ת])'
                   % '|'.join(sorted(set(_STEMS + [s[:-1] + {v: k for k, v in _FINAL.items()}.get(s[-1], s[-1]) for s in _STEMS]), key=len, reverse=True)))


def mask(text):
    """מחליף מילה חסומה ב-[…]. מספיק כדי לנסח נידון, ולא מפיל את האצווה."""
    return _MASK.sub('[…]', text)


def opening(lines, head, limit=TEXT_LEN):
    """פתיחת הסעיף. השורה הראשונה היא בדרך כלל הכותרת עצמה, ואין בה חדש."""
    parts = [plain(x) for x in lines]
    if parts and parts[0] == plain(head):
        parts = parts[1:]
    return mask(' '.join(p for p in parts if p))[:limit]


def nidon_key(toc, index, lines):
    """מפתח הנידון של מקור: הסעיף, או "toc@שורה" כשהשורה שבגללה המקור נכנס
    רחוקה מפתיחת הסעיף. `lines` — [(lineIndex, content)] של הסעיף."""
    before = sum(len(plain(c)) + 1 for i, c in lines if i < index)
    return '%s@%s' % (toc, index) if before > MID else str(toc)


def source_key(con, p, memo, known=()):
    """המפתח ב-nidon.json של מקור שנבחר לתצוגה, וטקסט הסעיף שהוא נכתב עליו.
    רק מקורות הגרף נכנסים בשורה בודדת; יחידות המסווג מתחילות בראש הסעיף, חוץ
    מיחידה שהפסק נעץ לשורה (pin, overlay: ln).
    `known` — מפתחות nidon.json: נידון ידני "toc@שורה" למקור גרף גובר על נידון הסעיף
    גם כשהשורה קרובה לפתיחה (דיווח 26.11.2026: יומא ע. תחת קריאת התורה בחנוכה נפתח
    בשורת ר"ח טבת, ונידון הדף עסק בגלילת ספר תורה ביום הכיפורים)."""
    toc = p.get('toc')
    if not toc:
        return None, []
    if toc not in memo:
        memo[toc] = sections.lines(con, toc)
    lines = memo[toc]
    if p.get('pin'):
        return '%s@%s' % (toc, p['index']), [(i, c) for i, c in lines if i >= p['index']]
    if p.get('origin') != 'graph':
        return str(toc), lines
    key = nidon_key(toc, p['index'], lines)
    if '@' not in key and '%s@%s' % (toc, p['index']) in known:
        key = '%s@%s' % (toc, p['index'])
    if '@' in key:
        lines = [(i, c) for i, c in lines if i >= p['index']]
    return key, lines


def load_cache():
    if not os.path.exists(CACHE):
        return {}
    return json.load(open(CACHE, encoding='utf-8'))


def main():
    size = int(sys.argv[sys.argv.index('--size') + 1]) if '--size' in sys.argv else 60
    emit = load('emit', 'emit-topics-js.py')
    build = load('build', 'build-topics.py')
    data = json.load(open(os.path.join(HERE, 'topics-out.json'), encoding='utf-8'))
    con = connect(build.DB)
    cache = load_cache()

    seen, todo, memo = set(), [], {}
    for t in data['topics']:
        own = family(t['moed'], build.KIN)
        for p in emit.pick(t['sources'], own):
            key, lines = source_key(con, p, memo)
            if not key or key in seen or key in cache:
                continue
            seen.add(key)
            text = opening([c for _, c in lines[:40]], p['head'])
            if text:
                todo.append({'toc': int(key) if key.isdigit() else key, 'book': mask(p['book']),
                             'head': mask(p['head']), 'text': text})

    os.makedirs(IN_DIR, exist_ok=True)
    for f in os.listdir(IN_DIR):
        os.remove(os.path.join(IN_DIR, f))
    for i in range(0, len(todo), size):
        with open(os.path.join(IN_DIR, 'batch-%03d.jsonl' % (i // size)), 'w',
                  encoding='utf-8', newline='\n') as out:
            for row in todo[i:i + size]:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
    print('%d סעיפים לניסוח (%d לפי שורה באמצע סעיף; %d כבר במטמון), %d אצוות'
          % (len(todo), sum(isinstance(r['toc'], str) for r in todo), len(cache),
             (len(todo) + size - 1) // size))


if __name__ == '__main__':
    main()
