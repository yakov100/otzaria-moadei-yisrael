# Writing "הנידון" lines

You write short Hebrew subject lines ("הנידון") for sections of Torah books (responsa, halachic analysis, derush, commentaries), shown on tiles in a Hebrew library plugin.

Input: `C:\Users\fried\otzaria-moadei-yisrael\_dev\nidon\in\batch-NNN.jsonl` — one JSON object per line:
`{"toc": <int or "toc@line" string>, "book": <book name>, "head": <section heading, usually a locator like "סימן קכג">, "text": <opening ~700 chars of the section>}`.

When "toc" is a string like "29249@87", the text starts at that line in the middle of a long section (a halacha inside a chapter, a passage inside a daf). Describe what the text from that line discusses — not what the chapter or daf as a whole is about.

For EACH line write one nidon: what this section discusses, in Hebrew.

- 4 to 12 words. A topic phrase. Good forms: "בדין ברכת שהחיינו בנר שני של חנוכה", "האם מותר לטלטל שופר ביום טוב", "טעם אכילת מצה בליל הסדר".
- State the halachic/conceptual subject itself. Do not start with "בסעיף זה", "המחבר דן", "תשובה ל…". No addressee names, greetings, honorifics or dates.
- Base it only on the given text. Paraphrase in your own words; do not copy long phrases.
- For commentary on a verse/mishna/gemara, name the point explained (e.g. "ביאור מחלוקת בית שמאי ובית הלל בהדלקת נרות").
- If the opening does not reveal the subject (only greetings, cut too early, garbled), output "" — never guess.
- No nikud, no trailing period, do not wrap the value in quotes. Abbreviations keep their mark, written as gershayim ״ (e.g. שו״ת, רמב״ם, יו״ט).

Output: one JSON object at `C:\Users\fried\otzaria-moadei-yisrael\_dev\nidon\out\batch-NNN.json`, mapping String(toc) → nidon (a "toc@line" key is used as is), one entry for every input line, UTF-8 with Hebrew written as is (Python `json.dump(d, f, ensure_ascii=False)`). Easiest: read the file, write your answers into a dict in a Python script, dump it.

Your final reply must NOT contain Hebrew from the sources or your nidons. Reply only: input lines, non-empty nidons, empty ones.

Note: `[…]` in the text marks a word removed before sending. Don't guess it and don't try to reconstruct it. If it seems central, describe the subject in general halachic terms.

Process batches one at a time: finish and write each batch's output file before you read the next batch's input. Final reply: per batch, input lines / non-empty / empty.

Tooling: read the input with the Read tool, once. Don't print source text through Bash/Python (the Windows console garbles Hebrew, and garbled text gets blocked). Write output with a Python script named after your batch (e.g. `nidon_NNN.py`, other agents work in the same folder) that uses `open(path, 'w', encoding='utf-8')`, and run Python with `PYTHONIOENCODING=utf-8`. Print only counts.
