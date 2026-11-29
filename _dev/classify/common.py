# -*- coding: utf-8 -*-
"""משותף לסיווג בסוכני משנה: נתיבים, האונטולוגיה, רשימת העניינים לכל מועד וחתימותיה.

הסיווג עובד באצוות לפי מועד: כותרת האצווה נושאת את העניינים של המועד ושל
משפחתו (KIN לשני הכיוונים), והסוכן עונה במזהי עניין. שינוי ברשימת העניינים של
מועד משנה את החתימה שלו (`topic_hash`), ורק הפסקים של אותו מועד נפסלים.
"""

import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))              # _dev/classify
DEV = os.path.dirname(HERE)                                     # _dev
sys.path.insert(0, DEV)
from devload import load_script as load_dev  # noqa: E402,F401
from topicgraph.kin import bounced, family, header_moadim  # noqa: E402,F401

PROMPT_VERSION = 1
KINDS = ('din', 'lomdus', 'drush', 'mention', 'seder', 'other')
CACHE = os.path.join(HERE, 'cache.json')
META = os.path.join(HERE, 'meta.json')
SCOPES = os.path.join(HERE, 'scopes.json')
IN_DIR = os.path.join(HERE, 'in')
OUT_DIR = os.path.join(HERE, 'out')
ONTOLOGY = os.path.join(DEV, 'topics', 'moadim.json')
NIDON = os.path.join(DEV, 'nidon.json')


def load_json(path, default=None):
    if not os.path.exists(path):
        return {} if default is None else default
    return json.load(open(path, encoding='utf-8'))


def save_json(path, data, sort_keys=False):
    with open(path, 'w', encoding='utf-8', newline='\n') as out:
        json.dump(data, out, ensure_ascii=False, indent=0, sort_keys=sort_keys)
        out.write('\n')


def header_topics(moed, topics, kin):
    """העניינים שהסוכן בוחר מהם באצווה של מועד, לפי סדר האונטולוגיה. עניין
    "שונות" (content_only) אינו מוצע: סעיף בלי עניין מקבל t=null ונוחת שם ממילא."""
    allowed = set(header_moadim(moed, kin))
    return [t for t in topics if t['moed'] in allowed and not t.get('content_only')]


# מועדים של המילון (כותרת אצווה) שאין להם עניינים משלהם, וכתיבים שגויים חוזרים של סוכנים.
# צום גדליה ועשרה בטבת: העניינים שלהם תחת ארבע הצומות (ריצה מלאה, 25.9.2026).
MOED_ALIAS = {'tzom-gedalia': 'arba-tzomot', 'tzom-gedaliah': 'arba-tzomot',
              'asara-btevet': 'arba-tzomot', 'chanukah': 'chanuka'}


def normalize(v):
    """פסק שבחר בעניין "שונות" במפורש שקול ל-t=null; מועד בכינוי מתורגם למזהה שלו."""
    if isinstance(v, dict):
        if v.get('m') in MOED_ALIAS:
            v['m'] = MOED_ALIAS[v['m']]
        for k in ('t', 's'):
            if isinstance(v.get(k), str) and v[k].endswith('-misc'):
                v[k] = None
    return v


def topic_hash(moed, topics, kin):
    ids = ['%s|%s' % (t['id'], t['name']) for t in header_topics(moed, topics, kin)]
    return hashlib.sha1('\n'.join(ids).encode('utf-8')).hexdigest()[:12]


def db_sig(path):
    st = os.stat(path)
    return '%d-%d' % (st.st_size, int(st.st_mtime))


def verdict_ok(v, moadim, topics_by_id, header_ids=None):
    """האם פסק אחד תקין: מזהים מוכרים, עניין של המועד, סוג מהרשימה."""
    if not isinstance(v, dict):
        return False
    normalize(v)
    m, t, s = v.get('m'), v.get('t'), v.get('s')
    if m is not None and m not in moadim:
        return False
    for x in (t, s):
        if x is not None and (x not in topics_by_id or (header_ids is not None and x not in header_ids)):
            return False
    if t is not None and m is None:
        return False
    if s is not None and s == t:
        return False
    if v.get('k') not in KINDS:
        return False
    if v.get('conf') not in (1, 2, 3) or v.get('main') not in (0, 1):
        return False
    return True
