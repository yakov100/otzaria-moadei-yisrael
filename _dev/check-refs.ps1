<#
  Audits every ref in the plugin's catalogue against the real books.

  check-books.ps1 answers "does the book exist". This answers the next
  question: does the location inside it resolve, or does the source open the
  book at its beginning and leave the user to search.

  How Otzaria resolves a ref (per the plugin docs): first the per-line heRef
  index, then the table of contents. line_ref stores a hash rather than text,
  so the text lives in line.heRef and in tocText — and the TOC is the path the
  plugin's refs actually travel, because they are written the way the TOC is
  written.

  The formats differ per corpus, which is why an exact miss is not automatically
  a bug:
    שולחן ערוך / משנה ברורה   TOC "סימן תקפה"   <- the catalogue's own form
    רמב"ם                     TOC "פרק ב"        <- likewise
    תלמוד בבלי                TOC "דף כו." and "דף כו:" (amud suffix)
                              while the catalogue writes "דף כו" - a prefix
                              match, resolvable but not identical
    בני יששכר                 TOC by month, so a ref must name the month

  Verdicts: EXACT (a TOC entry is the ref), PREFIX (the ref starts a TOC entry,
  e.g. the amud suffix), INSIDE (the ref appears within a longer entry),
  HEREF (no TOC hit but a line's heRef carries it), START (empty ref, meaning
  "open at the beginning" by design), NONE (nothing carries it).

  Usage: powershell -File _dev/check-refs.ps1
  Output: _dev/ref-audit.txt (UTF-8; the console here mangles Hebrew).
#>
param(
    [string]$Catalog = "$PSScriptRoot\..\moadei-yisrael\js\catalog-sources.js",
    [string]$Out     = "$PSScriptRoot\ref-audit.txt"
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot\sqlite.ps1"

function Esc([string]$s) { $s.Replace("'", "''") }

$text = Get-Content -Raw -Encoding UTF8 $Catalog

# id, bookId and ref of every book source. title sits between them, hence the
# bounded gap rather than a greedy match.
$sources = [regex]::Matches($text,
    "id:\s*'([^']+)',\s*kind:\s*'book',[\s\S]{0,250}?bookId:\s*'([^']+)',\s*ref:\s*'([^']*)'") |
    ForEach-Object {
        [pscustomobject]@{
            Id     = $_.Groups[1].Value
            BookId = $_.Groups[2].Value
            Ref    = $_.Groups[3].Value
        }
    }

# One TOC fetch per book, reused for all of that book's refs.
$tocCache = @{}
function TocOf([string]$title) {
    if ($tocCache.ContainsKey($title)) { return $tocCache[$title] }
    $rows = [Sq]::Rows($script:SeforimDb, @"
SELECT t.text FROM tocEntry e
JOIN tocText t ON t.id = e.textId
JOIN book b ON b.id = e.bookId
WHERE b.title = '$(Esc $title)'
"@)
    $texts = @($rows | ForEach-Object { $_[0] })
    $tocCache[$title] = $texts
    return $texts
}

function HasHeRef([string]$title, [string]$ref) {
    $rows = [Sq]::Rows($script:SeforimDb, @"
SELECT 1 FROM line l JOIN book b ON b.id = l.bookId
WHERE b.title = '$(Esc $title)' AND l.heRef LIKE '%$(Esc $ref)%' LIMIT 1
"@)
    return $rows.Count -gt 0
}

$lines = @("audit of $($sources.Count) book sources: does the ref resolve inside the book?", "")
$tally = @{}

foreach ($s in $sources) {
    $verdict = ''
    $note = ''

    if (-not $s.Ref) {
        $verdict = 'START'
    } else {
        $toc = TocOf $s.BookId
        if ($toc.Count -eq 0) {
            $verdict = 'NO-BOOK'
            $note = 'the book itself is not in the library'
        } elseif ($toc -contains $s.Ref) {
            $verdict = 'EXACT'
        } else {
            $prefix = @($toc | Where-Object { $_.StartsWith($s.Ref) })
            $inside = @($toc | Where-Object { $_.Contains($s.Ref) })
            if ($prefix.Count -gt 0) {
                $verdict = 'PREFIX'
                $note = "-> $($prefix[0])"
            } elseif ($inside.Count -gt 0) {
                $verdict = 'INSIDE'
                $note = "-> $($inside[0])"
            } elseif (HasHeRef $s.BookId $s.Ref) {
                $verdict = 'HEREF'
            } else {
                $verdict = 'NONE'
            }
        }
    }

    $tally[$verdict] = 1 + [int]$tally[$verdict]
    $pad = $verdict.PadRight(8)
    # ASCII only in emitted literals: PowerShell 5.1 reads a BOM-less .ps1 as
    # ANSI, so a non-ASCII character typed here reaches the output mangled.
    $lines += "$pad $($s.Id)   $($s.BookId) / $($s.Ref)   $note"
}

$lines += ""
foreach ($k in ($tally.Keys | Sort-Object)) { $lines += "$k : $($tally[$k])" }
Write-Utf8Lines $Out $lines
Write-Host (($tally.Keys | Sort-Object | ForEach-Object { "$_=$($tally[$_])" }) -join ' ') "-> $Out"
