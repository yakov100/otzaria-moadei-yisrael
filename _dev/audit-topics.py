# -*- coding: utf-8 -*-
"""
ביקורת על כל מה שנכנס לתוסף מתוך מנוע העניינים: האם כל מקור באמת עוסק
במועד של העניין שתחתיו הוא מוצג.

לכל מקור חופשי (שו"ת, למדנות, דרוש) שעבר את הבחירה של emit-topics-js.py
נקרא הסעיף שלו, ונספרים בו אזכורי המועדים (`moed_terms`). מקור הוא:
  זר      אינו מזכיר את המועד של העניין (או קרוב שלו) כלל, ומזכיר מועד אחר;
  חשוד    מזכיר את המועד, אבל מועד אחר מוזכר בו יותר מפי שניים;
  שקט     אינו מזכיר שום מועד (דיון למדני טהור; לא בהכרח טעות).

בדיקת המקורות אחד אחד לא תתפוס עוגן שגוי: היא מודדת כל מקור מול העוגן, וכשהעוגן
עצמו רחוק מהמועד כל המקורות "שקטים" ואף אחד אינו זר. לכן נבדק גם העוגן: עניין
שהעוגן שלו אינו מזכיר את המועד אפילו פעם אחת, ורוב המקורות שלו אינם מזכירים
אותו גם כן, הוא "עוגן רחוק" (כך הוצמד "עבודת התשובה באלול" לפרקי הבחירה
והעולם הבא ברמב"ם). יש עניינים שהקשר שלהם למועד הוא בתוכן ולא בשם (מגילת רות,
אגדות החורבן); אצלם מאשרים את העוגן בשדה `anchor_note` שבאונטולוגיה, עם הנימוק.

פלט: `_dev/topics-audit.txt` — מספרים וכותרות בלבד. קוד יציאה 1 אם נמצאו זרים
או עוגנים רחוקים שלא אושרו.

    python _dev/audit-topics.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import moed_terms as mt  # noqa: E402
from topicgraph import ontology, sections  # noqa: E402
from topicgraph.kin import family  # noqa: E402
from topicgraph.library import connect  # noqa: E402
from devload import load_script as load  # noqa: E402


emit = load('emit', 'emit-topics-js.py')
build = load('build', 'build-topics.py')
FREE_LAYERS = ('shut', 'lomdut', 'drush')
FAR_MIN = 8        # פחות מקורות מזה אינו מדגם שאפשר לשפוט ממנו עוגן
DICT_MOADIM = {m for m, _ in mt.TERMS}      # מועדים שהמילון סופר; השאר רק בשער הטקסט


def term_hits(text):
    """אזכורי מועדים בטקסט: המילון, ובשביל מועדים שאין להם מונחים במילון (יום טוב,
    חול המועד, ארבע צומות — צירופים גנריים מדי לספירה בסריקה) — שער הטקסט של הבנייה,
    כמו שהבנייה עצמה מכניסה אותם."""
    h = mt.count_moadim(mt.normalize(text))
    for moed, gate in build.TEXT_GATE.items():
        if moed not in DICT_MOADIM:
            n = len(gate.findall(mt.normalize(text)))
            if n:
                h[moed] = n
    return h


def far_anchor(anchor_mentions, n, silent, note='', anchors=True):
    """העוגן אינו מזכיר את המועד, ולפחות מחצית המקורות לא מזכירים אותו כלל.
    עניין בלי עוגנים (תוכן בלבד, כמו "שונות") אין לו עוגן שיהיה רחוק."""
    return bool(anchors) and not note and anchor_mentions == 0 and n >= FAR_MIN and 2 * silent >= n


def main():
    data = json.load(open(os.path.join(HERE, 'topics-out.json'), encoding='utf-8'))
    onto = {t['id']: t for t in ontology.load(os.path.join(HERE, 'topics', 'moadim.json'))['topics']}
    con = connect(build.DB)
    hits_of = {}

    def anchor_mentions(topic, own):
        ids = ontology.anchor_lines(con, topic)
        text = []
        for k in range(0, len(ids), 500):
            chunk = ids[k:k + 500]
            text += [r[0] or '' for r in con.execute(
                'SELECT content FROM line WHERE id IN (%s)' % ','.join('?' * len(chunk)), chunk)]
        h = mt.count_moadim(' '.join(text))
        return sum(h.get(m, 0) for m in own)

    def hits(toc):
        if toc not in hits_of:
            hits_of[toc] = term_hits(' '.join(c or '' for _, c in sections.lines(con, toc, 600)))
        return hits_of[toc]

    total = foreign = suspect = quiet = llm_foreign = 0
    lines, worst, far = [], [], []
    for t in data['topics']:
        own = family(t['moed'], build.KIN)
        gate_own = t['moed'] not in DICT_MOADIM
        f, s, q, n, names = 0, 0, 0, 0, []
        silent = 0
        for p in emit.pick(t['sources'], own):
            if p['layer'] not in FREE_LAYERS or not p.get('toc'):
                continue
            n += 1
            h = hits(p['toc'])
            # אזכורי שער ("יום טוב") נספרים כשלנו רק לעניין של מועד־שער (יום טוב, חול
            # המועד): לעניין של פסח "יום טוב" סתמי אינו ראיה, לא לזכות ולא לחובה.
            mine = sum(h.get(m, 0) for m in own if m in DICT_MOADIM or gate_own)
            # מועדי השער (יום טוב וכו') נספרים רק כשהם משלנו: "יום טוב" מופיע בכל
            # טקסט הלכתי, ואינו ראיה שהמקור זר לעניין של מועד אחר.
            other = max([v for m, v in h.items() if m not in own and m in DICT_MOADIM] or [0])
            silent += mine == 0
            if mine == 0 and other == 0:
                q += 1
            elif mine == 0 and p.get('origin') == 'llm':
                llm_foreign += 1                    # הסוכן קרא את הטקסט; המילון לא רואה בו את המועד
                names.append('זר לפי פסק: %s · %s (toc %s)' % (p['book'], p['head'][:40], p['toc']))
            elif mine == 0:
                f += 1
                names.append('זר: %s · %s (toc %s)' % (p['book'], p['head'][:40], p['toc']))
            elif other > 2 * mine and p.get('refs', 1) < 4:
                s += 1
                names.append('חשוד (%d מול %d): %s · %s (toc %s)' % (mine, other, p['book'], p['head'][:40], p['toc']))
        total, foreign, suspect, quiet = total + n, foreign + f, suspect + s, quiet + q
        lines.append('%-22s %4d מקורות  זרים %2d  חשודים %2d  שקטים %2d   %s'
                     % (t['id'], n, f, s, q, t['name'][:40]))
        if f or s:
            worst.append((f * 3 + s, t['name'], names))
        topic = onto.get(t['id'])
        if topic and topic.get('anchors') and n >= FAR_MIN and 2 * silent >= n:
            am = anchor_mentions(topic, own)
            if far_anchor(am, n, silent, topic.get('anchor_note', ''), topic['anchors']):
                far.append('%-22s %d מתוך %d מקורות אינם מזכירים את המועד, וגם העוגן לא   %s'
                           % (t['id'], silent, n, t['name'][:40]))

    out = ['ביקורת עניינים: %d מקורות חופשיים ב-%d עניינים' % (total, len(data['topics'])),
           'זרים: %d (%.1f%%)   חשודים: %d (%.1f%%)   שקטים: %d (%.1f%%)   זרים לפי פסק: %d'
           % (foreign, 100.0 * foreign / max(total, 1), suspect, 100.0 * suspect / max(total, 1),
              quiet, 100.0 * quiet / max(total, 1), llm_foreign),
           'עוגנים רחוקים שלא אושרו: %d' % len(far), ''] + lines + ['']
    if far:
        out += ['== עוגנים רחוקים (לתקן את העוגן, או לאשר ב-anchor_note עם נימוק)']
        out += ['     ' + x for x in far] + ['']
    for _, name, names in sorted(worst, key=lambda x: -x[0])[:40]:
        out.append('== ' + name)
        out += ['     ' + x for x in names[:12]]
    open(os.path.join(HERE, 'topics-audit.txt'), 'w', encoding='utf-8',
         newline='\n').write('\n'.join(out) + '\n')
    print('\n'.join(out[:3]))
    sys.exit(1 if foreign or far else 0)


if __name__ == '__main__':
    main()
