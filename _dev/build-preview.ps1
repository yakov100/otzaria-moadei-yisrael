# -----------------------------------------------------------------------------
# בונה את _preview.html מתוך index.html.
#
# עד עכשיו התצוגה המקדימה החזיקה עותק ידני של גוף הדף, והעותק הזה נשאר מאחור
# בכל פעם ששורת הכותרת השתנתה — כך שהבדיקה בדפדפן הראתה מסך שאינו מה שהמשתמש
# מקבל. כאן היא נגזרת מהמקור, ושני ההבדלים היחידים מוצהרים: כותרת אחרת,
# ו-_dev_stub.js לפני שאר הסקריפטים כדי שיהיה window.Otzaria.
#
#   powershell -ExecutionPolicy Bypass -File _dev\build-preview.ps1
# -----------------------------------------------------------------------------
param(
  [string]$Root = (Join-Path $PSScriptRoot '..\moadei-yisrael')
)

$src = Join-Path $Root 'index.html'
$dst = Join-Path $Root '_preview.html'

if (-not (Test-Path $src)) { throw "index.html not found at $src" }

$html = Get-Content -Path $src -Raw -Encoding UTF8

$html = $html.Replace(
  '<title>מועדי ישראל</title>',
  '<title>מועדי ישראל — תצוגה מקדימה</title>')

$html = $html.Replace(
  '  <script src="js/util.js"></script>',
  "  <!-- נבנה על ידי _dev\build-preview.ps1 מתוך index.html. אל תערוך ידנית. -->`r`n" +
  "  <script src=`"_dev_stub.js`"></script>`r`n" +
  '  <script src="js/util.js"></script>')

# בלי BOM: ה-WebView ו-serve.ps1 שניהם קוראים UTF-8, וה-BOM רק דולף לכותרת.
[System.IO.File]::WriteAllText($dst, $html, (New-Object System.Text.UTF8Encoding $false))
Write-Host "נבנה: $dst"
