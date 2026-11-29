<#
  Minimal static file server for previewing a plugin in a browser.

  Otzaria's own dev loop (otzaria --dev-plugins) is the real test environment,
  but it is a GUI. This exists so logic can be exercised in a plain browser -
  the workflow the SDK README calls "development in a regular browser" - which
  makes assertions runnable without clicking through the app.

  Uses .NET HttpListener directly so it needs nothing beyond PowerShell -
  no Node, no Python, whatever the machine happens to have.

  Usage:  powershell -File _dev/serve.ps1 -Root .\moadei-yisrael -Port 8123

  8123 is the dev-server port everywhere (README, _shot.html, launch.json);
  _dev/test.ps1 deliberately uses its own 8124 so a running dev server and a
  test run never serve each other's files.
#>
param(
    [string]$Root = ".",
    [int]$Port = 8123
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path $Root).Path

$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://localhost:$Port/")
try {
    $listener.Start()
} catch {
    Write-Host "Could not bind port $Port : $($_.Exception.Message)"
    exit 1
}
Write-Host "serving $Root at http://localhost:$Port/"

$mime = @{
    '.html' = 'text/html; charset=utf-8'
    '.htm'  = 'text/html; charset=utf-8'
    '.js'   = 'application/javascript; charset=utf-8'
    '.css'  = 'text/css; charset=utf-8'
    '.json' = 'application/json; charset=utf-8'
    '.png'  = 'image/png'
    '.svg'  = 'image/svg+xml'
    # The built-in document viewer loads these; as octet-stream Chromium
    # downloads a PDF instead of rendering it, and refuses a font.
    '.pdf'  = 'application/pdf'
    '.woff2' = 'font/woff2'
    '.woff' = 'font/woff'
}

while ($listener.IsListening) {
    try {
        $ctx = $listener.GetContext()
    } catch { break }

    # Everything below is wrapped: a single malformed request must not end the
    # server. _dev/test.ps1 runs its whole suite against this process, so a
    # crash halfway through failed every remaining suite with "no result line
    # in the page" - a message that points at the test rather than at here.
    try {

    $rel = [Uri]::UnescapeDataString($ctx.Request.Url.AbsolutePath).TrimStart('/')

    # PUT /__save/<name> stores the request body under <Root>/_out/<name>: the
    # local review pages (_dev/gold/review.html) save their decisions through it.
    # <name> is a bare file name; anything with a path separator is refused.
    if ($ctx.Request.HttpMethod -eq 'PUT' -and $rel.StartsWith('__save/')) {
        $name = $rel.Substring(7)
        if ($name -and $name -notmatch '[\/]' -and $name -ne '..') {
            $outDir = Join-Path $Root '_out'
            if (-not (Test-Path $outDir)) { $null = New-Item -ItemType Directory -Path $outDir }
            $reader = New-Object IO.StreamReader($ctx.Request.InputStream, [Text.Encoding]::UTF8)
            $body = $reader.ReadToEnd()
            [IO.File]::WriteAllText((Join-Path $outDir $name), $body, (New-Object Text.UTF8Encoding($false)))
            $ctx.Response.StatusCode = 200
        } else {
            $ctx.Response.StatusCode = 400
        }
        $ctx.Response.ContentLength64 = 0
        $ctx.Response.OutputStream.Close()
        continue
    }

    # The bare URL serves the preview harness, not the plugin's own entrypoint.
    # index.html alone has no window.Otzaria, so app.js dies on its first line of
    # host code and the page renders as empty chrome with one console error -
    # which looks exactly like a broken plugin rather than a missing stub.
    if ([string]::IsNullOrWhiteSpace($rel)) {
        $rel = if (Test-Path (Join-Path $Root '_preview.html')) { '_preview.html' } else { 'index.html' }
    }
    $full = Join-Path $Root ($rel -replace '/', '\')

    # Refuse anything that escapes the served root.
    $resolved = $null
    try { $resolved = (Resolve-Path $full -ErrorAction Stop).Path } catch { }

    if ($resolved -and $resolved.StartsWith($Root, [StringComparison]::OrdinalIgnoreCase) -and (Test-Path $resolved -PathType Leaf)) {
        $bytes = [IO.File]::ReadAllBytes($resolved)
        $ext = [IO.Path]::GetExtension($resolved).ToLower()
        $ct = $mime[$ext]
        if (-not $ct) { $ct = 'application/octet-stream' }
        $ctx.Response.ContentType = $ct
        $ctx.Response.Headers.Add('Cache-Control', 'no-store')
        $ctx.Response.ContentLength64 = $bytes.Length
        # HEAD gets the headers and nothing else. Writing a body to it throws
        # ProtocolViolationException ("bytes exceed the Content-Length size"),
        # which used to take the whole server down with it - and Chrome sends
        # HEAD on its own, so this was not a hypothetical.
        if ($ctx.Request.HttpMethod -ne 'HEAD') {
            $ctx.Response.OutputStream.Write($bytes, 0, $bytes.Length)
        }
    } else {
        $ctx.Response.StatusCode = 404
        $msg = [Text.Encoding]::UTF8.GetBytes("404 $rel")
        $ctx.Response.ContentLength64 = $msg.Length
        if ($ctx.Request.HttpMethod -ne 'HEAD') {
            $ctx.Response.OutputStream.Write($msg, 0, $msg.Length)
        }
    }
    $ctx.Response.OutputStream.Close()

    } catch {
        Write-Host "request failed: $($_.Exception.Message)"
        try { $ctx.Response.Abort() } catch { }
    }
}
$listener.Stop()
