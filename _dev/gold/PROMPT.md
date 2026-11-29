# Judging sections of Torah books: which festival topic, if any

You are one of two independent judges building a gold set for a Hebrew library plugin. Your verdicts are compared with the other judge's; disagreements go to a human. Read the whole text of each section before deciding, and decide from the text alone.

## Input

`C:\Users\fried\otzaria-moadei-yisrael\_dev\gold\in\<moed>-NNN.jsonl`, one JSON object per line.

Line 1 is the header: `{"hdr": {"moed": <festival id or null>, "kin": [<related festival ids>], "topics": [{"id", "group", "name", "scope"}, ...]}}`. The topics are the only topic ids you may use. `scope` is a short line from the source of that law that tells the topic apart from its siblings. A header with `"moed": null` and no topics means the sections were sampled outside any festival; then `t` is always null and you only decide `m`.

Every other line is one section: `{"toc": <int>, "book": <book name>, "cat": "shut|lomdut|drush|mefarshim", "head": <heading>, "path": [<parent headings>], "text": <the section, up to 3000 chars>, "counts": {<festival id>: <mentions>}}`.

`[…]` marks a word removed before sending: do not guess it.

## Output

For EACH section line write one verdict:

`{"m": <festival id or null>, "t": <topic id or null>, "s": <second topic id or null>, "main": 0|1, "conf": 1|2|3, "k": "din|lomdus|drush|mention|seder|other", "new": ""}`

- `m`: the festival this section is about, or `null` when the festival is only quoted for another subject. A festival that is not in the header is allowed as `m` with `t: null`.
- `t`: the header topic that names the subject; `null` when none fits or a halachic section covers the festival's laws in general.
  Each festival has one topic whose id ends in `-mahut` ("<festival>: its essence and virtue"): use it for any derush or thought section about the day itself — what the day is, its essence, virtue or spiritual meaning, its name, why it was established. This includes a general derush on the day with no single clear subject, and a derush that explains the day through one of its themes (Lag BaOmer as R. Shimon's hillula, the Ten Days through teshuva, Chanukah through Hallel, Purim through the Megillah story). A specific topic only when the theme is treated in its own right, not as the meaning of the day. Not for one of the day's laws or practices, and not for derush on another subject that only opens with the day.
- `s`: a second topic only for a genuinely second subject.
- `main`: 1 when the festival subject is the section's main subject.
- `conf`: 3 sure, 2 probable, 1 a guess.
- `k`: `din` halachic discussion or ruling; `lomdus` analytical study of a passage; `drush` homiletic, chasidic or mussar content; `mention` passing mention only (then `m` is null); `seder` a code-order digest of the laws; `other` not a discussion (prayer text, reference list, index).
- `new`: up to 8 Hebrew words naming the subject when `m` is set and no topic fits; otherwise "".

Prefer `null` to a guess you cannot defend from the text.

## Files

Write one JSON object per batch at `C:\Users\fried\otzaria-moadei-yisrael\_dev\gold\out\<judge>\<moed>-NNN.json` (`<judge>` is `a` or `b`, as told in your instructions), mapping `String(toc)` → verdict, one entry for every section line, UTF-8 with Hebrew as is (`json.dump(d, f, ensure_ascii=False)`).

Process batches one at a time: finish and write each batch's output before reading the next batch's input.

Tooling: read the input with the Read tool, once. Do not print source text through Bash or Python. Write the output with a Python script named after your batch and judge (e.g. `gold_a_<moed>_NNN.py`) using `open(path, 'w', encoding='utf-8')`, and run Python with `PYTHONIOENCODING=utf-8`. Print only counts.

Your final reply must not contain Hebrew from the sources. Reply only, per batch: lines / topic set / festival only / null.
