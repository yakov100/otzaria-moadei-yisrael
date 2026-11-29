# -*- coding: utf-8 -*-
"""טעינת סקריפט מ-_dev כמודול.

הסקריפטים של הצינור נקראים במקף (build-topics.py, emit-topics-js.py) ולכן אי
אפשר לייבא אותם ב-import רגיל; מי שצריך פונקציה מהם טוען אותם לפי קובץ. עד
5.10.2026 הטוען הזה היה מועתק לחמישה סקריפטים ולכמה בדיקות.

הטעינה ממוטמנת לפי הקובץ: audit-topics.py טוען את emit-topics-js.py, שבעצמו
טוען את build-topics.py, ואז טוען את build-topics.py שוב; בלי המטמון הבנייה
הייתה נטענת פעמיים, ושני העותקים לא היו אותו אובייקט.
"""

import importlib.util
import os

DEV = os.path.dirname(os.path.abspath(__file__))
_LOADED = {}


def load_script(name, file, base=DEV):
    """מודול מתוך `base/file`, רשום בשם `name`. אותו קובץ נטען פעם אחת לתהליך."""
    path = os.path.normcase(os.path.abspath(os.path.join(base, file)))
    mod = _LOADED.get(path)
    if mod is None:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _LOADED[path] = mod
    return mod
