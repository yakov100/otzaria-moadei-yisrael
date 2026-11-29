# -*- coding: utf-8 -*-
"""שכבת הפסקים: מה שסוכני הסיווג (classify/cache.json) פסקו על יחידת סעיף גובר
על מה שהגרף והפרופילים הציעו לה.

לכל יחידה שיש לה פסק:
  m ריק, או k מסוג mention / seder / other   → כל הקטעים החופשיים שלה נמחקים.
  t (עניין)                                → הקטעים שלה בעניינים אחרים נמחקים;
                                              קטע קיים ב-t נשאר (ציונו לפחות ציון
                                              הפסק); אם אין — נוסף קטע חדש.
  s (עניין משני)                           → קטע שני, בציון נמוך ב-0.10.
  m בלי t                                  → עניין "שונות" של המועד (content_only).
  ln {עניין: שורה}                         → בעניין הזה המקור נפתח בשורה ולא בראש
                                              היחידה (pin=1, והנידון לפי "toc@שורה").

ln נכתב ביד כשמשתמש מדווח על סעיף שעוסק בכמה עניינים ונפתח בעניין אחר: פרי עץ
חיים פרק ח (שמיני עצרת) פותח בהקפות, וטעם "משיב הרוח" בשורה 4229 (דיווח 18.10.2026).

ציון הפסק: 0.55 + 0.15·(conf−1) + 0.10·main. קטע שהפסק קבע מקבל origin='llm',
ולכן weak_mention (emit-topics-js) אינו מפיל אותו: הסוכן קרא את הטקסט.
קטעים חדשים צריכים מטא (ספר, שורת פתיחה, כותרת, hits = סך אזכורי המועדים) — מ-candidates.json.
הוספה טהורה (הגרף לא הביא את היחידה) מתקבלת רק כשהפסק אומר שהמועד הוא הנושא
הראשי (main=1): בפיילוט, main=0 ביחידות דלות היה אזכור אגבי 3 מתוך 3. 4.10.2026 הכלל
הורחב מיחידות דלות (פחות מ-6 אזכורים) לכל ההוספות: מול הזהב, הוספות main=0 היו
שגויות 6 מתוך 11 (precision של המוצג .899→.924, recall .895→.871).
פסק "מוקפץ" (המועד שנפסק אינו בכותרת האצווה ולא במשפחתה, hm) אינו נכנס: הסוכן
לא ראה את עניני המועד ההוא. הוא ממתין לסבב שני באצווה של המועד שלו
(classify/extract.py --bounced); בינתיים קטעי הגרף של היחידה מוסרים, כי הפסק
שלל את מועד הכותרת.
"""

from .kin import bounced  # noqa: F401  (נשאר כ-overlay.bounced לקוראים ולבדיקות)

REJECT_KINDS = ('mention', 'seder', 'other')
BASE, PER_CONF, MAIN_BONUS, SECONDARY = 0.55, 0.15, 0.10, 0.10
CONFLICT_SCORE = 0.7          # קטע גרף בציון כזה שהפסק מחק — סתירה לדוח ולסט הזהב


def verdict_score(v):
    return round(BASE + PER_CONF * (max(1, min(3, v.get('conf') or 1)) - 1)
                 + MAIN_BONUS * (1 if v.get('main') else 0), 3)


def apply(found, verdicts, topics, units=None, kin=None):
    """found: קטעים אחרי השערים. verdicts: {str(toc): פסק}. units: {toc: {book, index, head}}.
    מחזיר (קטעים, ספירות)."""
    units, kin = units or {}, kin or {}
    misc_of = {t['moed']: t['id'] for t in topics if t.get('content_only')}
    stats = {'units': 0, 'removed': 0, 'confirmed': 0, 'added': 0, 'secondary': 0,
             'misc': 0, 'conflicts': 0, 'no_meta': 0, 'weak': 0, 'bounced': 0}
    out, by_unit = [], {}
    for p in found:
        if p.get('kind') == 'free' and p.get('toc') and str(p['toc']) in verdicts:
            by_unit.setdefault(p['toc'], []).append(p)
        else:
            out.append(p)
    seen = set()
    for toc, v in verdicts.items():
        toc = int(toc)
        lst = by_unit.get(toc, [])
        if not lst and toc not in units:
            if v.get('m') and v.get('k') not in REJECT_KINDS:
                stats['no_meta'] += 1
            continue
        stats['units'] += 1
        seen.add(toc)
        if not v.get('m') or v.get('k') in REJECT_KINDS:
            stats['removed'] += len(lst)
            stats['conflicts'] += sum(1 for p in lst if p['score'] >= CONFLICT_SCORE)
            continue
        if bounced(v, kin):
            stats['bounced'] += 1
            stats['removed'] += len(lst)
            continue
        target = v.get('t') or misc_of.get(v['m'])
        if not target:
            stats['removed'] += len(lst)
            continue
        if not lst and not v.get('main'):
            stats['weak'] += 1
            continue
        if not v.get('t'):
            stats['misc'] += 1
        wanted = {target: 0.0, }
        if v.get('s'):
            wanted[v['s']] = SECONDARY
        score = verdict_score(v)
        pins = v.get('ln') or {}
        have = set()
        for p in lst:
            if p['topic'] in wanted:
                p['score'] = round(max(p['score'], score - wanted[p['topic']]), 3)
                p['origin'], p['llm'] = 'llm', 'confirm'
                if p['topic'] in pins:
                    p['index'], p['pin'] = pins[p['topic']], 1
                out.append(p)
                have.add(p['topic'])
                stats['confirmed'] += 1
            else:
                stats['removed'] += 1
                if p['score'] >= CONFLICT_SCORE:
                    stats['conflicts'] += 1
        meta = units.get(toc) or (lst and {'book': lst[0]['bookId'], 'index': lst[0]['index'],
                                           'head': lst[0].get('head', '')})
        for topic, penalty in wanted.items():
            if topic in have:
                continue
            if not meta:
                stats['no_meta'] += 1
                continue
            out.append({'topic': topic, 'bookId': meta['book'], 'toc': toc,
                        'index': pins.get(topic, meta['index']),
                        'head': meta.get('head', ''), 'lines': 0, 'score': round(score - penalty, 3),
                        'via': 'llm', 'kind': 'free', 'refs': 4, 'sim': 0.0, 'rival': 0.0,
                        'rival_same': 0.0, 'marks': {}, 'origin': 'llm', 'llm': 'add'})
            if topic in pins:
                out[-1]['pin'] = 1
            stats['added' if not penalty else 'secondary'] += 1
    return out, stats
