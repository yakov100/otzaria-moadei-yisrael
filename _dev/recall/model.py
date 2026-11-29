# -*- coding: utf-8 -*-
"""המסנן הנלמד, בפייתון טהור (אין numpy במכונה).

שני חלקים:
  רלוונטיות — רגרסיה לוגיסטית בינארית: "היחידה עוסקת במועד כלשהו?" (פסק m לא
  ריק מול פסק ריק ויחידות אקראיות מהספרייה). הציון שלה מכריע מי נשלח לסוכנים.
  מועד — log-odds לכל מועד (מילים שמבחינות אותו מכל השאר). קובע לאיזו אצווה
  היחידה הולכת, והוא גם מילון המושגים שהמשתמש בודק.

הכול דטרמיניסטי: סדר קבוע וזרע קבוע.
"""

import math
import random

SEED = 7
EPOCHS = 6
RATE = 0.5
L2 = 1e-6
MIN_DF = 5              # תכונה שמופיעה בפחות יחידות היא רעש
CONCEPT_DF = 8          # מושג של מועד: מופיע לפחות ב-8 יחידות חיוביות שלו
TOP_CONCEPTS = 3000     # תכונות log-odds שנשמרות לכל מועד
ALPHA = 0.5             # החלקה ל-log-odds


def _norm(bag):
    s = math.sqrt(sum(v * v for v in bag.values())) or 1.0
    return {k: v / s for k, v in bag.items()}


def vocabulary(bags, min_df=MIN_DF, reject=()):
    df = {}
    for b in bags:
        for k in b:
            df[k] = df.get(k, 0) + 1
    reject = set(reject)
    return {k for k, n in df.items() if n >= min_df and k not in reject}


def restrict(bag, vocab):
    return {k: v for k, v in bag.items() if k in vocab}


def _sigmoid(z):
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def train_relevance(bags, labels, epochs=EPOCHS, rate=RATE, l2=L2, seed=SEED):
    """bags: [{תכונה: משקל}] (כבר מצומצמים לאוצר המילים), labels: [0/1] → (משקלות, הטיה).
    SGD עם דעיכת קצב; משקל המחלקה מאוזן כדי שהיחס חיוביים/שליליים לא יקבע את הסף."""
    xs = [_norm(b) for b in bags]
    pos = sum(labels) or 1
    neg = (len(labels) - pos) or 1
    cw = {1: len(labels) / (2.0 * pos), 0: len(labels) / (2.0 * neg)}
    w, bias = {}, 0.0
    order = list(range(len(xs)))
    rnd = random.Random(seed)
    step = 0
    for ep in range(epochs):
        rnd.shuffle(order)
        for i in order:
            step += 1
            lr = rate / (1.0 + step * 1e-4)
            x, y = xs[i], labels[i]
            z = bias + sum(w.get(k, 0.0) * v for k, v in x.items())
            g = (_sigmoid(z) - y) * cw[y]
            bias -= lr * g
            for k, v in x.items():
                wk = w.get(k, 0.0)
                w[k] = wk - lr * (g * v + l2 * wk)
    return {k: round(v, 5) for k, v in sorted(w.items()) if abs(v) >= 1e-4}, round(bias, 5)


def relevance(model, bag):
    x = _norm(restrict(bag, model['vocab_set']))
    return _sigmoid(model['bias'] + sum(model['w'].get(k, 0.0) * v for k, v in x.items()))


def concepts(bags, moeds, vocab, alpha=ALPHA, min_df=CONCEPT_DF, top=TOP_CONCEPTS):
    """moeds: [מועד או None] לכל יחידה → {מועד: {תכונה: log-odds}} מול כל השאר.
    רק תכונות שמופיעות ב-min_df יחידות של המועד, ובלי MOED (שם המועד אינו מושג)."""
    cnt, df, tot = {}, {}, {}
    all_cnt, all_tot = {}, 0.0
    for b, m in zip(bags, moeds):
        key = m or ''
        c = cnt.setdefault(key, {})
        d = df.setdefault(key, {})
        for k, v in b.items():
            if k not in vocab:
                continue
            c[k] = c.get(k, 0.0) + v
            d[k] = d.get(k, 0) + 1
            all_cnt[k] = all_cnt.get(k, 0.0) + v
            tot[key] = tot.get(key, 0.0) + v
            all_tot += v
    nv = len(vocab) or 1
    out = {}
    for m in sorted(k for k in cnt if k):
        c, d, n = cnt[m], df[m], tot.get(m, 0.0)
        rest = all_tot - n
        lo = {}
        for k, v in c.items():
            if d[k] < min_df or 'MOED' in k:
                continue
            r = all_cnt[k] - v
            lo[k] = (math.log((v + alpha) / (n + alpha * nv))
                     - math.log((r + alpha) / (rest + alpha * nv)))
        best = sorted(lo.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
        out[m] = {k: round(v, 4) for k, v in best if v > 0}
    return out


def moed_scores(model, bag):
    """[(מועד, ציון)] מהגבוה לנמוך: סכום log-odds של המושגים ביחידה, מנורמל לאורכה."""
    x = _norm(bag)
    out = []
    for m, lo in model['concepts'].items():
        s = sum(lo.get(k, 0.0) * v for k, v in x.items())
        out.append((m, round(s, 4)))
    out.sort(key=lambda kv: (-kv[1], kv[0]))
    return out


def why(model, bag, moed, k=3):
    """שלושת המושגים שתרמו הכי הרבה לשיוך היחידה למועד."""
    lo = model['concepts'].get(moed, {})
    x = _norm(bag)
    contrib = sorted(((lo[f] * v, f) for f, v in x.items() if f in lo), reverse=True)
    return [f for _, f in contrib[:k]]


def auc(scores, labels):
    """שטח מתחת לעקומת ROC (Mann–Whitney), עם דירוג ממוצע לשוויונות."""
    pairs = sorted(zip(scores, labels))
    ranks, i = [0.0] * len(pairs), 0
    while i < len(pairs):
        j = i
        while j + 1 < len(pairs) and pairs[j + 1][0] == pairs[i][0]:
            j += 1
        for t in range(i, j + 1):
            ranks[t] = (i + j) / 2.0 + 1
        i = j + 1
    pos = sum(1 for _, y in pairs if y)
    neg = len(pairs) - pos
    if not pos or not neg:
        return float('nan')
    s = sum(r for r, (_, y) in zip(ranks, pairs) if y)
    return (s - pos * (pos + 1) / 2.0) / (pos * neg)


def load(path):
    import json
    m = json.load(open(path, encoding='utf-8'))
    m['vocab_set'] = set(m['vocab'])
    return m
