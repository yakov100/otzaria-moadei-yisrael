# -*- coding: utf-8 -*-
"""משפחות מועדים: מועד והמועדים שאזכור של אחד מהם נחשב אזכור של חברו.

`kin` הוא המילון KIN של build-topics.py ({moed: (kin, ...)}); המנוע עצמו אינו
יודע מהו מועד, ולכן המילון תמיד מגיע כפרמטר. עד 5.10.2026 `family` הייתה
מוגדרת בשלושה קבצים ומשוכפלת inline בארבעה נוספים, ו-`bounced` בשניים.
"""


def family(moed, kin):
    """המועד ומשפחתו, המועד ראשון."""
    return (moed,) + tuple(kin.get(moed, ()))


def header_moadim(moed, kin):
    """המועד, משפחתו, ומי שהמועד במשפחתו (יום טוב ↔ פסח)."""
    out = list(family(moed, kin))
    for m, fam in kin.items():
        if moed in fam and m not in out:
            out.append(m)
    return out


def bounced(v, kin):
    """פסק שמועדו (m) אינו מועד הכותרת (hm) ולא במשפחתו, לשני הכיוונים — ממתין
    לסבב שני באצווה של המועד שלו."""
    hm, m = v.get('hm'), v.get('m')
    return bool(hm and m) and m != hm and m not in kin.get(hm, ()) and hm not in kin.get(m, ())
