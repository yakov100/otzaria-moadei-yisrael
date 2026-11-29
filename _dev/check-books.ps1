<#
  Audits every bookId in the plugin's catalogue against the real library.

  The plugin decides "הספר אינו מותקן בספרייה" by asking the host whether the
  bookId resolves to a book. This script answers the same question straight
  from the databases, so a false badge can be told apart from a bookId that
  genuinely does not exist in the library.

  Both catalogues are checked, because a book can live in either:
    seforim.db    - the installed אוצריא library
    user_books.db - user books, PDFs and external catalogues

  Two numbers matter per name:
    hits  - how many books carry exactly that title. 0 means the badge is
            right. More than 1 means the name is ambiguous, and
            library.resolveBooks answers null for it by design ("זהות קנונית
            רק להתאמה יחידה") - which is why the plugin must fall back to a
            title search before it declares anything missing.
    cands - when there is no exact hit, the titles found by loosening the
            spaces (שולחן ערוך אורח חיים -> %שולחן%ערוך%אורח%חיים%), which is
            usually what the library really calls the book.

  Usage: powershell -File _dev/check-books.ps1
  Output: _dev/book-audit.txt (UTF-8; the console here mangles Hebrew).
#>
param(
    [string]$Catalog = "$PSScriptRoot\..\moadei-yisrael\js\catalog-sources.js",
    [string]$Out     = "$PSScriptRoot\book-audit.txt"
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\sqlite.ps1"

# user_books.db runs in WAL mode; a read-only open needs to touch the -shm
# sidecar, so work on a copy instead of the live file.
$userDbLive = "$env:APPDATA\otzaria\databases\user_books.db"
$userDb = $null
if (Test-Path $userDbLive) {
    $tmp = Join-Path $env:TEMP 'otz-userbooks'
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    Copy-Item "$userDbLive*" $tmp -Force
    $userDb = Join-Path $tmp 'user_books.db'
}

# The catalogue file is UTF-8; -Encoding UTF8 is what keeps the Hebrew intact,
# and reading names from the file is also why they never touch the command line.
$text = Get-Content -Raw -Encoding UTF8 $Catalog
$names = [regex]::Matches($text, "bookId:\s*'([^']+)'") |
    ForEach-Object { $_.Groups[1].Value } |
    Sort-Object -Unique

function Esc([string]$s) { $s.Replace("'", "''") }

function Hits([string]$db, [string]$name) {
    if (-not $db) { return @() }
    return [Sq]::Rows($db, "SELECT id FROM book WHERE title = '$(Esc $name)' LIMIT 20")
}

function Candidates([string]$db, [string]$name) {
    if (-not $db) { return @() }
    $loose = '%' + (($name -split '\s+' | ForEach-Object { Esc $_ }) -join '%') + '%'
    return [Sq]::Rows($db, "SELECT title FROM book WHERE title LIKE '$loose' ORDER BY length(title) LIMIT 4")
}

$lines = @("audit of $($names.Count) distinct bookIds", "",
           "  library: $script:SeforimDb", "  user:    $userDb", "")
$missing = @()
$ambiguous = @()

foreach ($name in $names) {
    $lib = Hits $script:SeforimDb $name
    $usr = Hits $userDb $name
    $total = $lib.Count + $usr.Count

    if ($total -eq 1) {
        $lines += "OK         $name"
        continue
    }
    if ($total -gt 1) {
        $ambiguous += $name
        $lines += "AMBIGUOUS  $name   (library $($lib.Count), user $($usr.Count))"
        continue
    }

    $missing += $name
    $lines += "MISSING    $name"
    foreach ($c in (Candidates $script:SeforimDb $name)) { $lines += "           library -> $($c[0])" }
    foreach ($c in (Candidates $userDb $name))           { $lines += "           user    -> $($c[0])" }
}

$lines += ""
$lines += "single exact match: $($names.Count - $missing.Count - $ambiguous.Count)"
$lines += "ambiguous (resolveBooks returns null, title search decides): $($ambiguous.Count)"
$lines += "not in the library at all: $($missing.Count)"
Write-Utf8Lines $Out $lines
Write-Host "ok=$($names.Count - $missing.Count - $ambiguous.Count) ambiguous=$($ambiguous.Count) missing=$($missing.Count) -> $Out"
