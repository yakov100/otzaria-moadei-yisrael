# -*- coding: utf-8 -*-
"""הספרייה של אוצריא (seforim.db): הנתיב והחיבור לקריאה בלבד.

כל הצינור פותח את המסד באותה צורה; עד 5.10.2026 הביטוי הזה הועתק ל-11 קבצים.
כאן הוא כתוב פעם אחת. הספרייה לעולם אינה נכתבת מהצינור.

מ-5.10.2026 (db_schema_version 6) תוכן השורה אינו בטבלה `line` אלא ב-`line_content`,
דחוס ב-zstd עם מילון משותף (`zstd_dict`). כל הצנרת שואלת `SELECT content FROM line`,
ולכן החיבור כאן מגדיר תצוגה זמנית בשם `line` — סכימת temp נבדקת לפני main, אז
השאילתות הישנות ממשיכות לעבוד — ובה `content` הוא הטקסט הפרוס. במאגר ישן (התוכן
עדיין ב-`line`) החיבור רגיל.
"""

import os
import sqlite3

DB = os.path.join(os.environ.get('APPDATA', ''), 'otzaria', 'books', 'seforim.db')
_MAGIC = bytes([0x28, 0xB5, 0x2F, 0xFD])


def connect(db=DB):
    con = sqlite3.connect('file:%s?mode=ro' % db.replace(os.sep, '/'), uri=True)
    cols = {r[1] for r in con.execute('PRAGMA table_info(line)')}
    if not cols or 'content' in cols:
        return con
    import zstandard
    dicts = {i: zstandard.ZstdCompressionDict(d) for i, d in con.execute('SELECT id, dict FROM zstd_dict')}
    plain = zstandard.ZstdDecompressor()
    decs = {i: zstandard.ZstdDecompressor(dict_data=d) for i, d in dicts.items()}

    def dict_id(blob):
        # מתאר המסגרת: שני הביטים הנמוכים = גודל מזהה המילון (0, 1, 2, 4 בתים).
        n = (0, 1, 2, 4)[blob[4] & 3]
        return int.from_bytes(blob[5:5 + n], 'little') if n else 0

    def zdec(v):
        if v is None or isinstance(v, str):
            return v
        if not v.startswith(_MAGIC):
            return v.decode('utf-8', 'replace')
        d = decs.get(dict_id(v), plain)
        return d.decompress(v, max_output_size=1 << 26).decode('utf-8', 'replace')

    con.create_function('zdec', 1, zdec, deterministic=True)
    # תת-שאילתה ולא JOIN: תצוגה שיש בה JOIN אינה נפרסת כשהיא בצד ימין של LEFT JOIN
    # (sections.units), ואז SQLite מגשים את כל טבלת השורות — 6 שניות לכל ספר.
    con.execute('CREATE TEMP VIEW line AS SELECT l.id, l.bookId, l.lineIndex, l.heRef, '
                'l.tocEntryId, l.charCount, zdec((SELECT c.content FROM main.line_content c '
                'WHERE c.id = l.id)) AS content FROM main.line l')
    return con
