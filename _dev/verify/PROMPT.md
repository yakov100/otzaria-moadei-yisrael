# Verifying graph-selected passages against a festival topic

A Hebrew Torah-library plugin shows, under each festival topic, the primary sources and commentaries that discuss it. Those passages were selected by walking the library's link graph (Ein Mishpat, Masoret HaShas, commentary links), not by reading them. You read each passage and say whether it actually discusses the topic it was filed under. A wrong passage misleads the reader; dropping a relevant one only costs coverage. Precision first.

## Input

`<in-dir>\<moed>-NNN.jsonl`, one JSON object per line.

Line 1 is the header: `{"hdr": {"moed": <festival id>, "topics": [{"id", "name", "scope"}, ...]}}` — every topic of that festival. `name` is the topic's title; `scope` is one line from the source of the law that tells it apart from its siblings.

Every other line is one passage: `{"id": <key>, "topic": <topic id it was filed under>, "book": <book name>, "ref": <section heading, e.g. a daf or a siman>, "kind": "makor|mefarshim", "via": "bridge|commentary", "text": <the passage, up to 1200 chars>}`.

`makor` is a primary text (Gemara, Rambam, Tur, Shulchan Aruch, a Rishon); `mefarshim` is a commentary line on such a text. `[…]` marks a word removed before sending: do not guess it.

## Output

For EACH passage line write one verdict:

`{"r": "yes|partial|no", "conf": 1|2|3, "t": <topic id or null>, "why": <up to 8 Hebrew words>}`

- `r`:
  - `yes` — the passage discusses the topic (its law, its reasoning, its case), or a commentary explains the text of that law. The passage may be short: a Gemara line stating the law, a Rambam halacha, a commentary's note on a word of it.
  - `partial` — the topic appears in it, but as one point among others, as a quoted parallel, or the passage is about a neighbouring law of the same festival and only touches this one.
  - `no` — the passage is about something else. The link that brought it here was incidental: a Gemara line on a different subject that an Ein Mishpat happens to tie to the same Rambam chapter; a commentary on an adjacent line; an aggadic passage from the same daf.
- `conf`: 3 sure, 2 probable, 1 a guess. A `no` with `conf` 1 does not remove the passage.
- `t`: when the passage belongs to a different topic of the SAME festival (one of the header's topics), that topic's id; the passage is moved there. Otherwise `null`. Do not use `t` to express `partial`.
- `why`: a few Hebrew words naming what the passage is actually about. Never quote the source.

Judge from the text and the heading together. A commentary line that explains the word or the law in the anchor text is `yes` even when the topic's name is not written in it. A Gemara passage that cites the topic's verse for another derasha is `no`.

## Files

Write one JSON object per batch at `<out-dir>\<moed>-NNN.json`, mapping `id` → verdict, one entry for every passage line (not the header), UTF-8 with Hebrew as is (`json.dump(d, f, ensure_ascii=False)`).

Process batches one at a time: finish and write each batch's output before reading the next batch's input.

Tooling: read the input with the Read tool, once. Do not print source text through Bash or Python. Write the output with inline Python (a heredoc; no helper script files in the repository) using `open(path, 'w', encoding='utf-8')`, and run Python with `PYTHONIOENCODING=utf-8`. Print only counts. Duplicate ids inside a batch are the same passage: one entry.

Your final reply must not contain Hebrew from the sources. Reply only, per batch: `<batch-name> <items-written> yes=<n> partial=<n> no=<n>`.
