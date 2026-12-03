<#
topdf.ps1 IN [OUT] - turn any document into a PDF with the Pi's Gotenberg (T1146, 2026-11-30).

    powershell -File D:\scratchpad\tools\topdf.ps1 report.md            -> report.pdf next to it
    powershell -File D:\scratchpad\tools\topdf.ps1 sheet.xlsx C:\out.pdf

Copies IN to the Pi over Tailscale (ssh -p 1143 jason@100.64.0.11), runs ~/bin/topdf there (Gotenberg on
127.0.0.1:3005, no open port), copies the PDF back, removes the two remote files by name. Works for Word, Excel,
PowerPoint, ODF, RTF, TXT, CSV, HTML, Markdown. Never touches IN.
OUTCOME 2026-11-30: md, html, txt, csv, rtf, docx, xlsx all converted on the Pi (T1146 Review).
#>
param([Parameter(Mandatory)][string]$In, [string]$Out)
$ErrorActionPreference = 'Stop'
$src = (Resolve-Path $In).Path
if (-not $Out) { $Out = [IO.Path]::ChangeExtension($src, '.pdf') }
$ext = [IO.Path]::GetExtension($src).ToLower()
$name = 'job-' + [guid]::NewGuid().ToString('N').Substring(0, 12)
$pi = 'jason@100.64.0.11'
scp -q -P 1143 $src "${pi}:/tmp/$name$ext"
ssh -p 1143 $pi "~/bin/topdf /tmp/$name$ext /tmp/$name.pdf >/dev/null; rc=`$?; rm -f -- /tmp/$name$ext; exit `$rc"
if ($LASTEXITCODE -ne 0) { throw "conversion failed for $In" }
scp -q -P 1143 "${pi}:/tmp/$name.pdf" $Out
ssh -p 1143 $pi "rm -f -- /tmp/$name.pdf"
$Out
