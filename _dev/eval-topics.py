# -*- coding: utf-8 -*-
"""מדידת המנוע מול סט הזהב (gold/moadim-gold.json).

    python _dev/eval-topics.py [--gold PATH] [--topics _dev/topics-out.json] [--out _dev/topics-eval.txt]

לכל פריט זהב (יחידה עם מועד ועניין שנקבעו בידי שני שופטים או המשתמש) נבדק מה
המנוע אומר עליה — פעם על כל המקורות החופשיים ב-topics-out.json, ופעם על מה
שמוצג בפועל (אחרי pick של emit-topics-js.py):

  precision (מועד)  מבין היחידות שהמנוע שם תחת מועד — כמה באמת שלו (או של משפחתו)
  recall (מועד)     מבין יחידות הזהב שעל מועד — כמה המנוע מצא, גם לפי פס הדגימה
  topic accuracy    מבין הנכונות במועד ועם עניין בזהב — כמה בעניין הנכון
                    (עניין "שונות" נחשב נכון ליחידה שהזהב לא מצא לה עניין)
  placed            הצבה: הזהב אומר "אין עניין מתאים" והמנוע שם בעניין קיים של
                    אותו מועד, או להפך (הזהב נתן עניין והמנוע "שונות"). זה ויכוח
                    על עץ העניינים (עניין חסר), לא טעות זיהוי — 40% מפריטי הזהב
                    שעל מועד הם בלי עניין מתאים (25.9.2026)
  topic strict      דיוק העניין בלי ההצבות: נכון מול טעות בין שני עניינים ספציפיים.
                    זה הסף (test_eval.py); topic accuracy נשאר לדיווח
  leakage           פריטי זהב מסוג "על הסדר" בלי עניין (סיכום הלכות טהור) שמוצגים.
                    סעיף שהשופטים סימנו "על הסדר" אבל נתנו לו עניין (העניין עצמו
                    הוא סדר הקריאה, סדר היום) אינו זליגה.

מחוץ לתחום: פריט זהב מסוג תפילה/פיוט/מפתח (`other`) או סיכום על הסדר (`seder`)
ניטרלי (הכרעת משתמש 4.10.2026: לא להוסיף אותם; overlay זורק את הסוגים האלה).
חסר — אינו פספוס; מוצג — אינו טעות (רובם בעניין הנכון: תפילות יוה"כ, סליחות,
סדר היום — המסווג ראה בהם דיון). הזליגה עדיין נבדקת עליהם.

הפלט `topics-eval.txt` — מספרים בלבד. הספים נבדקים ב-test_eval.py.
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from devload import load_script as load  # noqa: E402
from topicgraph.kin import family  # noqa: E402


def predictions(data, kin, pick=None):
    """{toc: set(topic)} מהמקורות החופשיים; עם pick — רק המוצגים."""
    pred = {}
    for t in data['topics']:
        own = family(t['moed'], kin)
        sources = pick(t['sources'], own) if pick else t['sources']
        for p in sources:
            if p.get('kind') == 'free' and p.get('toc'):
                pred.setdefault(p['toc'], set()).add(t['id'])
    return pred


# סוגי טקסט שהתוסף אינו מציג (overlay.REJECT_KINDS בלי mention, שכבר שלילי בזהב).
OUT_OF_SCOPE = ('other', 'seder')


def measure(items, pred, moed_of, kin, misc_of=None, out_of_scope=()):
    """items: פריטי זהב; pred: {toc: set(topic)}; → מדדים.
    out_of_scope: סוגי פריט (kind) ניטרליים — לא נספרים ב-precision/recall (רק בזליגה)."""
    misc_of = misc_of or {}
    m = {'items': len(items), 'positives': 0, 'correct_moed': 0, 'gold_moed': 0, 'found': 0,
         'topic_cases': 0, 'topic_correct': 0, 'placed': 0, 'leak': 0, 'by_band': {}}
    for it in items:
        toc, g_m, g_t = it['toc'], it.get('moed'), it.get('topic')
        topics = pred.get(toc, set())
        if it.get('kind') in out_of_scope:
            # ניטרלי: לא פספוס כשחסר ולא טעות כשמוצג; רק הזליגה נבדקת.
            m['neutral'] = m.get('neutral', 0) + 1
            if it.get('kind') == 'seder' and g_t is None and topics:
                m['leak'] += 1
            continue
        moeds = {moed_of[t] for t in topics if t in moed_of}
        band = it.get('band') or '-'
        b = m['by_band'].setdefault(band, {'gold': 0, 'found': 0})
        ok_moed = bool(g_m) and any(g_m in family(x, kin) or x in family(g_m, kin) for x in moeds)
        if topics:
            m['positives'] += 1
            if ok_moed:
                m['correct_moed'] += 1
        if g_m:
            m['gold_moed'] += 1
            b['gold'] += 1
            if ok_moed:
                m['found'] += 1
                b['found'] += 1
                if g_t is not None or misc_of:
                    m['topic_cases'] += 1
                    wanted = {g_t, it.get('secondary')} - {None}
                    if not wanted:
                        wanted = {misc_of.get(g_m)}
                    if wanted & topics:
                        m['topic_correct'] += 1
                    else:
                        same = {t for t in topics if moed_of.get(t) in family(g_m, kin)
                                or g_m in family(moed_of.get(t), kin)}
                        misc = {t for t in same if t in misc_of.values()}
                        if (g_t is None and same - misc) or (g_t is not None and same and same == misc):
                            m['placed'] += 1
        if it.get('kind') == 'seder' and g_t is None and topics:
            m['leak'] += 1
    m['precision'] = round(m['correct_moed'] / m['positives'], 3) if m['positives'] else 0.0
    m['recall'] = round(m['found'] / m['gold_moed'], 3) if m['gold_moed'] else 0.0
    pr = m['precision'] + m['recall']
    m['f1'] = round(2 * m['precision'] * m['recall'] / pr, 3) if pr else 0.0
    m['topic_accuracy'] = round(m['topic_correct'] / m['topic_cases'], 3) if m['topic_cases'] else 0.0
    strict_cases = m['topic_cases'] - m['placed']
    m['topic_strict'] = round(m['topic_correct'] / strict_cases, 3) if strict_cases else 0.0
    return m


def lines_for(title, m):
    out = ['== %s' % title,
           '   precision %.3f   recall %.3f   f1 %.3f   topic accuracy %.3f   topic strict %.3f   leakage %d' % (
               m['precision'], m['recall'], m['f1'], m['topic_accuracy'], m['topic_strict'], m['leak']),
           '   items %d   positives %d   correct-moed %d   gold-moed %d   found %d   topic cases %d/%d   placed %d' % (
               m['items'], m['positives'], m['correct_moed'], m['gold_moed'], m['found'],
               m['topic_correct'], m['topic_cases'], m['placed'])]
    for band, b in sorted(m['by_band'].items()):
        out.append('   recall[%-11s] %3d/%3d' % (band, b['found'], b['gold']))
    return out + ['']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gold', default=os.path.join(HERE, 'gold', 'moadim-gold.json'))
    ap.add_argument('--topics', default=os.path.join(HERE, 'topics-out.json'))
    ap.add_argument('--out', default=os.path.join(HERE, 'topics-eval.txt'))
    a = ap.parse_args()
    build = load('build', 'build-topics.py')
    emit = load('emit', 'emit-topics-js.py')
    gold = json.load(open(a.gold, encoding='utf-8'))
    data = json.load(open(a.topics, encoding='utf-8'))
    moed_of = {t['id']: t['moed'] for t in data['topics']}
    misc_of = {t['moed']: t['id'] for t in data['topics'] if t.get('content_only')}
    items = gold['items']
    all_m = measure(items, predictions(data, build.KIN), moed_of, build.KIN, misc_of, OUT_OF_SCOPE)
    ship_m = measure(items, predictions(data, build.KIN, emit.pick), moed_of, build.KIN, misc_of,
                     OUT_OF_SCOPE)
    out = ['מדידה מול סט הזהב: %d פריטים (%s)' % (len(items), gold.get('db_sig', '')), '']
    out += lines_for('כל המקורות החופשיים (topics-out.json)', all_m)
    out += lines_for('המוצג בפועל (אחרי pick)', ship_m)
    open(a.out, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    json.dump({'all': all_m, 'shipped': ship_m}, open(a.out[:-4] + '.json', 'w', encoding='utf-8'))
    print('\n'.join(out))


if __name__ == '__main__':
    main()
