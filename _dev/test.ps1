<#
  Runs every test suite headlessly and reports one verdict.

  The suites are HTML pages that write their result into the DOM, so this
  starts the static server, loads each page in headless Edge with --dump-dom,
  and reads the finished markup back. That is the whole trick: no test runner,
  no Node, no browser automation protocol - just the page's own output.

  Exit code 0 means every suite passed; 1 means at least one did not, which is
  what a pre-publish check wants.

  Usage (from a plain terminal the execution policy usually needs the flag):
    powershell -ExecutionPolicy Bypass -File _dev\test.ps1
    powershell -ExecutionPolicy Bypass -File _dev\test.ps1 -Only catalog
    powershell -ExecutionPolicy Bypass -File _dev\test.ps1 -KeepServer
    powershell -ExecutionPolicy Bypass -File _dev\test.ps1 -Only e2e -Dates תשרי-10,ניסן-15,אב-9
    powershell -ExecutionPolicy Bypass -File _dev\test.ps1 -Only python

  After the HTML suites it runs the Python tests in _dev (unittest discover),
  when python is on the path and _dev holds test_*.py files. In this public
  repository there are none: the Python tests belong to the data pipeline,
  which is not published here, so the step is skipped.

  -Dates re-runs a suite once per Hebrew date given, as "<month>-<day>", and
  the host stub reports that date instead of its default. Which moed is "now"
  is the one thing in this plugin that a single day decides: the whole point of
  the narrowest-window rule is that two moadim can be right at once, and a
  suite that always runs on the same day exercises one branch of a year. The
  same shape of bug bit the sibling plugin as an hour-of-day dependency that
  passed all day and failed for one hour of it.
#>
param(
    [string]$Root       = (Join-Path $PSScriptRoot '..'),
    [int]   $Port       = 8124,
    [string]$Only       = '',
    [string]$Dates      = '',
    [switch]$KeepServer,
    [switch]$Verbose
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path $Root).Path

# -Dates arrives as one string under `powershell -File`: "תשרי-10,ניסן-15" is
# not a PowerShell expression there, and a [string[]] parameter would take the
# whole thing as a single element. Split it here and refuse anything that is
# not <month>-<day>, rather than passing nonsense to the page - which would
# ignore it, run on its default date, and report green.
$dateList = @()
if ($Dates -ne '') {
    foreach ($d in ($Dates -split '[,\s]+')) {
        if ($d -eq '') { continue }
        if ($d -notmatch '^(.+)-(\d{1,2})$' -or [int]$Matches[2] -lt 1 -or [int]$Matches[2] -gt 30) {
            Write-Host "Bad date '$d' in -Dates: use <hebrew month>-<day 1-30>, comma-separated (e.g. -Dates תשרי-10,ניסן-15)." -ForegroundColor Red
            exit 1
        }
        $dateList += @{ month = $Matches[1]; day = [int]$Matches[2] }
    }
}

$edge = @(
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if (-not $edge) {
    Write-Host "Microsoft Edge not found - cannot run the suites headlessly." -ForegroundColor Red
    exit 1
}

# Each suite prints its own tally; the pattern is what this script looks for.
# `budget` is the virtual-time allowance: the e2e run reloads the plugin once
# per scenario, so it needs far more than the data-only pages.
$suites = @(
    @{ name = 'catalog'; page = '_catalog_test.html'; budget = 15000; dated = $false },
    @{ name = 'store';   page = '_store_test.html';   budget = 20000; dated = $false },
    @{ name = 'e2e';     page = '_e2e_test.html';     budget = 120000; dated = $true }
)
if ($Only -eq 'python') { $suites = @() }
elseif ($Only) { $suites = @($suites | Where-Object { $_.name -eq $Only }) }
if (@($suites).Count -eq 0 -and $Only -ne 'python') { Write-Host "No suite named '$Only'." -ForegroundColor Red; exit 1 }

# ---------------------------------------------------------------- the server
function Test-Server { try { $null = Invoke-WebRequest "http://localhost:$Port/" -UseBasicParsing -TimeoutSec 2; $true } catch { $false } }
# A server that already holds the port may be serving another folder - then
# every suite would test that folder and report on it as if it were this one.
function Test-ServedRoot {
    try {
        $m = (Invoke-WebRequest "http://localhost:$Port/manifest.json" -UseBasicParsing -TimeoutSec 2).Content
        return ($m -match 'com\.otzaria\.moadei-yisrael')
    } catch { return $false }
}

$startedServer = $false
if (@($suites).Count -and (Test-Server) -and -not (Test-ServedRoot)) {
    Write-Host "Port $Port is already serving something that is not this plugin. Stop it or pass -Port." -ForegroundColor Red
    exit 1
}
if (@($suites).Count -and -not (Test-Server)) {
    Start-Process powershell -ArgumentList @(
        '-ExecutionPolicy', 'Bypass', '-NoProfile', '-File', (Join-Path $PSScriptRoot 'serve.ps1'),
        '-Root', $Root, '-Port', $Port
    ) -WindowStyle Hidden
    $startedServer = $true
    $deadline = (Get-Date).AddSeconds(15)
    while (-not (Test-Server) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 300 }
    if (-not (Test-Server)) { Write-Host "Server did not come up on port $Port." -ForegroundColor Red; exit 1 }
}

$profileDir = Join-Path $env:TEMP ("otztest-" + [guid]::NewGuid().ToString('N').Substring(0, 8))

function Invoke-Suite($suite, $date) {
    $url = "http://localhost:$Port/$($suite.page)"
    if ($date.month) {
        $url += "?hmonth=" + [uri]::EscapeDataString($date.month) + "&hday=" + $date.day
    }
    # Start-Process with file redirection, not `& edge ... 2>$null`: Edge chatters
    # on stderr about unrelated component updates, and PowerShell turns a native
    # command's stderr into an ErrorRecord that stops the script under
    # $ErrorActionPreference = 'Stop'. Redirecting to a file keeps the two streams
    # apart and leaves the exit path to us.
    # Named by port as well: two runs of the same suite side by side (two
    # terminals, two agents) would otherwise write over each other's output.
    $outFile = Join-Path $env:TEMP ("otztest-" + $suite.name + "-" + $Port + ".html")
    $errFile = Join-Path $env:TEMP ("otztest-" + $suite.name + "-" + $Port + ".err")
    $p = Start-Process -FilePath $edge -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput $outFile -RedirectStandardError $errFile `
        -ArgumentList @(
            '--headless=new', '--disable-gpu', '--hide-scrollbars',
            "--virtual-time-budget=$($suite.budget)",
            "--user-data-dir=$profileDir", '--dump-dom', $url
        )
    # The budget is virtual time, not wall time; give the process a real ceiling
    # so a hung page cannot stall the whole run.
    if (-not $p.WaitForExit([int]($suite.budget * 1.5) + 30000)) {
        try { $p.Kill() } catch {}
        return @{ ok = $false; pass = 0; fail = 0; note = 'timed out'; lines = @(); warns = @() }
    }
    $dom = if (Test-Path $outFile) { Get-Content $outFile -Raw -Encoding UTF8 } else { '' }
    Remove-Item $outFile, $errFile -Force -ErrorAction SilentlyContinue

    $m = [regex]::Match($dom, '(\d+)\s*pass,\s*(\d+)\s*fail')
    if (-not $m.Success) {
        return @{ ok = $false; pass = 0; fail = 0; note = 'no result line in the page - it did not finish'; lines = @(); warns = @() }
    }
    # Anchored to a line start or a tag boundary. Without that the pattern also
    # matches the harness's own source, which the dumped DOM contains - the page
    # ships the script that prints the word FAIL.
    $failures = [regex]::Matches($dom, '(?m)(?:^|>)FAIL\s+([^<\r\n]+)') |
                ForEach-Object { $_.Groups[1].Value.Trim() }
    # WARN lines are the catalogue's coverage census - gaps in content rather
    # than breaks in structure. They must not fail the run, but printing them
    # here is the whole reason they exist: a number buried in a page nobody
    # opens is a number nobody acts on.
    $warnings = [regex]::Matches($dom, '(?m)(?:^|>)WARN\s+([^<\r\n]+)') |
                ForEach-Object { $_.Groups[1].Value.Trim() }
    return @{
        ok    = ([int]$m.Groups[2].Value -eq 0)
        pass  = [int]$m.Groups[1].Value
        fail  = [int]$m.Groups[2].Value
        note  = ''
        lines = $failures
        warns = $warnings
    }
}

# ------------------------------------------------------------------ run them
Write-Host ""
Write-Host "  moadei-yisrael test run" -ForegroundColor Cyan
Write-Host "  $Root"
Write-Host ""

$allOk = $true
$totalPass = 0
$totalFail = 0

# The cleanup is in a finally so that Ctrl+C halfway through a run does not
# leave the server holding the port and the Edge profile on disk.
try {
foreach ($s in $suites) {
    # Without -Dates every suite runs once, on the stub's own date. The sentinel
    # is an empty hashtable and NOT $null: `foreach ($x in @($null))` iterates
    # zero times in PowerShell 5.1, which ran no suites at all and still
    # reported "all passing".
    $runs = if ($dateList.Count -and $s.dated) { $dateList } else { @(@{}) }
    foreach ($date in $runs) {
        $label = if ($date.month) { "$($s.name) @$($date.month)-$($date.day)" } else { $s.name }
        Write-Host ("  {0,-22} " -f $label) -NoNewline
        $r = Invoke-Suite $s $date
        $totalPass += $r.pass
        $totalFail += $r.fail
        if ($r.ok) {
            Write-Host ("{0,4} pass" -f $r.pass) -ForegroundColor Green
        } else {
            $allOk = $false
            if ($r.note) { Write-Host $r.note -ForegroundColor Red }
            else { Write-Host ("{0,4} pass, {1} FAIL" -f $r.pass, $r.fail) -ForegroundColor Red }
            foreach ($line in $r.lines) { Write-Host "                         $line" -ForegroundColor Red }
        }
        foreach ($w in $r.warns) { Write-Host "                         $w" -ForegroundColor Yellow }
        if ($Verbose -and $r.ok) { Write-Host "                         (page: $($s.page))" -ForegroundColor DarkGray }
    }
}

# ------------------------------------------------------------ python
# The data pipeline's own tests. unittest prints to stderr, and under
# $ErrorActionPreference = 'Stop' a native command's stderr is fatal, so the
# streams go to files like the Edge runs above.
$hasPyTests = @(Get-ChildItem -Path $PSScriptRoot -Filter 'test_*.py' -File -ErrorAction SilentlyContinue).Count -gt 0
if ($hasPyTests -and ($Only -eq '' -or $Only -eq 'python')) {
    $python = Get-Command python -ErrorAction SilentlyContinue
    if ($python) {
        Write-Host ("  {0,-22} " -f 'python') -NoNewline
        $pyOut = Join-Path $env:TEMP ("otztest-python-" + $Port + ".txt")
        $pyErr = Join-Path $env:TEMP ("otztest-python-" + $Port + ".err")
        $pp = Start-Process -FilePath $python.Source -PassThru -WindowStyle Hidden -WorkingDirectory (Split-Path $PSScriptRoot -Parent) `
            -RedirectStandardOutput $pyOut -RedirectStandardError $pyErr `
            -ArgumentList @('-B', '-m', 'unittest', 'discover', '-s', $PSScriptRoot)
        # ExitCode stays empty after WaitForExit unless the handle was touched first
        # (a PowerShell 5.1 quirk of Start-Process -PassThru).
        $null = $pp.Handle
        if (-not $pp.WaitForExit(600000)) { try { $pp.Kill() } catch {} }
        $text = ((Get-Content $pyOut -Raw -ErrorAction SilentlyContinue) + "`n" + (Get-Content $pyErr -Raw -ErrorAction SilentlyContinue))
        Remove-Item $pyOut, $pyErr -Force -ErrorAction SilentlyContinue
        $ran = [regex]::Match($text, 'Ran (\d+) tests?')
        if ($ran.Success -and $pp.ExitCode -eq 0 -and $text -match '(?m)^OK\s*$') {
            $n = [int]$ran.Groups[1].Value
            $totalPass += $n
            Write-Host ("{0,4} pass" -f $n) -ForegroundColor Green
        } else {
            $allOk = $false
            $bad = [regex]::Matches($text, '(?m)^(FAIL|ERROR): .+$') | ForEach-Object { $_.Value }
            $totalFail += [Math]::Max(1, @($bad).Count)
            Write-Host ("FAIL ({0})" -f (@($bad).Count)) -ForegroundColor Red
            foreach ($line in ($bad | Select-Object -First 10)) { Write-Host "                         $line" -ForegroundColor Red }
            if (-not $ran.Success) { Write-Host "                         $($text.Trim().Split("`n") | Select-Object -Last 1)" -ForegroundColor Red }
        }
    } else {
        Write-Host "  python                 (skipped: no python on PATH)" -ForegroundColor DarkGray
    }
}
} finally {
    Remove-Item $profileDir -Recurse -Force -ErrorAction SilentlyContinue
    if ($startedServer -and -not $KeepServer) {
        # The exact port, as a whole argument: "*8124*" also matches 18124.
        Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" |
            Where-Object { $_.CommandLine -like '*serve.ps1*' -and $_.CommandLine -match "-Port\s+$Port(\s|$)" } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }
}

Write-Host ""
if ($allOk) {
    Write-Host "  $totalPass assertions, all passing." -ForegroundColor Green
    Write-Host ""
    exit 0
} else {
    Write-Host "  $totalPass passing, $totalFail failing." -ForegroundColor Red
    Write-Host ""
    exit 1
}
