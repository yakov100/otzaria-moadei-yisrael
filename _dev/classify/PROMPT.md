# Classifying sections of Torah books by festival topic

You classify sections of Hebrew Torah books (responsa, halachic analysis, derush, chasidut, mussar, prayer commentaries) into a fixed list of festival topics. The result decides which sections a Hebrew library plugin shows under each topic, so precision matters more than coverage: a wrong topic misleads the reader, a null does not.

## Input

`C:\Users\fried\otzaria-moadei-yisrael\_dev\classify\in\<moed>-NNN.jsonl`, one JSON object per line.

Line 1 is the header: `{"hdr": {"moed": <festival id>, "kin": [<related festival ids>], "topics": [{"id", "group", "name", "scope"}, ...]}}`. The topics are the only ids you may answer with. `name` is the topic's title; `scope` is a short line from the source of that law, telling the topic apart from its siblings.

Every other line is one section: `{"toc": <int>, "book": <book name>, "cat": "shut|lomdut|drush|mefarshim", "head": <section heading>, "path": [<parent headings>], "open": <opening of the section, up to 600 chars>, "peak": <the line with most festival mentions, when it is not in the opening, or "">, "counts": {<festival id>: <mentions in the whole section>}, "gate": [<festival ids whose day is named in the text>], "nidon": <a subject line written earlier for this section, or null>, "hint": {"g": [<topic ids the link graph suggested>], "p": [<topic ids a word profile suggested>]}}`.

Hints are advisory and are often wrong; contradict them when the text says otherwise. `[…]` marks a word removed before sending: do not guess it.

## Output

For EACH section line write one verdict:

`{"m": <festival id or null>, "t": <topic id or null>, "s": <second topic id or null>, "main": 0|1, "conf": 1|2|3, "k": "din|lomdus|drush|mention|seder|other", "new": ""}`

- `m`: the festival this section is about. `null` when the festival is only quoted for another subject (a section on damages that cites a Chanukah case is not about Chanukah). If the section is about a festival that is not in the header, answer that festival's id with `t: null`.
- `t`: the topic from the header that names the section's subject. `null` when no topic fits, when a halachic section covers the festival's laws in general, or when you are not sure. Use the `scope` lines to separate sibling topics.
  Each festival has one topic whose id ends in `-mahut` ("<festival>: its essence and virtue"). Use it for any derush or thought section about the day itself: what the day is, its essence, virtue or spiritual meaning, its name, why it was established, what the day accomplishes. This includes (a) a general derush on the day with no single clear subject, and (b) a derush that explains the day through one of its themes (Lag BaOmer as the hillula of R. Shimon, the Ten Days of Repentance through teshuva, Chanukah through its Hallel, Purim through the Megillah story). Use a specific topic only when the section treats that theme in its own right, not as the meaning of the day (its laws, its details, a derush on the theme itself). Do not use `-mahut` for a section about one of the day's laws or practices (use that topic), or for derush on another subject that only opens with the day (`t: null`).
- `s`: a second topic only when the section substantively discusses two subjects (a responsum with two questions). Otherwise `null`.
- `main`: 1 when the festival subject is the section's main subject; 0 when it is one point among others.
- `conf`: 3 sure, 2 probable, 1 a guess. A guess with `conf: 1` will be checked again; prefer `t: null` to a guess you cannot defend.
- `k`: what kind of text it is. `din` halachic discussion or ruling; `lomdus` analytical study of a passage; `drush` homiletic, chasidic or mussar content; `mention` the festival is mentioned in passing only (then `m` is null); `seder` a code-order digest of the laws that follows the Shulchan Aruch or a similar order (these are filtered out later); `other` not a discussion at all (a prayer text, a list of references, an index, a table of contents).
- `new`: up to 8 Hebrew words naming the subject when `m` is set and no topic fits. Otherwise "".

Decide from `open`, `peak` and `nidon` together with the heading and the counts. A section whose counts are dominated by another festival is usually that festival's. A `cat` of `mefarshim` is a prayer commentary: classify by the prayer's day.

## Files

Write one JSON object per batch at `C:\Users\fried\otzaria-moadei-yisrael\_dev\classify\out\<moed>-NNN.json`, mapping `String(toc)` → verdict, one entry for every section line (not the header), UTF-8 with Hebrew as is (`json.dump(d, f, ensure_ascii=False)`).

Process batches one at a time: finish and write each batch's output before reading the next batch's input.

Tooling: read the input with the Read tool, once. Do not print source text through Bash or Python. Write the output with a Python script named after your batch (e.g. `cls_<moed>_NNN.py`; other agents work in the same folder) using `open(path, 'w', encoding='utf-8')`, and run Python with `PYTHONIOENCODING=utf-8`. Print only counts.

Your final reply must not contain Hebrew from the sources. Reply only, per batch: lines / classified (t set) / festival only (m set, t null) / null / bounced to another festival.
