# -*- coding: utf-8 -*-
"""כמה מקורות גשר ומפרשים מוצגים בקטלוג בלי פסק אימות, לפי מועד.

    python _dev/verify/shown-unread.py

הבדיקה שסוגרת סבב אימות: אחרי הבנייה הסופית המספר צריך להיות 0. חילוץ ריק
(`extract.py`) אינו מוכיח זאת — הוא שולח רק את המובילים בכל עניין (12.11.2026).
"""
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vcommon as common  # noqa: E402
from devload import load_script  # noqa: E402


def main():
    emit = load_script('emit', 'emit-topics-js.py')
    data = json.load(open(os.path.join(common.DEV, 'topics-out.json'), encoding='utf-8'))
    shown, unread = 0, collections.Counter()
    for t in data['topics']:
        for p in emit.pick(t['sources'], emit.family(t['moed'], emit.KIN)):
            if common.wanted(p):
                shown += 1
                if not p.get('verified'):
                    unread[t['moed']] += 1
    print('מוצגים מסוג גשר/מפרש: %d; בלי פסק אימות: %d %s' % (shown, sum(unread.values()), dict(unread)))
    return 1 if unread else 0


if __name__ == '__main__':
    sys.exit(main())
