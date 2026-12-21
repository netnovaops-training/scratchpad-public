<#
novashare-sendto.ps1 - Windows "Send to > Novashare" (T1066, 2026-11-28). Served by Novashare at /capture/sendto.ps1.

  Run it once with no arguments (right-click > Run with PowerShell): it asks for your Novashare key, keeps it
  ENCRYPTED for your Windows user only (DPAPI, %APPDATA%\Novashare\key.dat), copies itself next to it and adds
  "Novashare" to the right-click > Send to menu. This file holds no key.
  After that, right-click any file(s) > Send to > Novashare: each file is sent to @@CAPTURE_URL@@ and a
  message says where it went.
  Undo: delete %APPDATA%\Novashare and "Novashare.lnk" in shell:sendto, and turn the key off on the Novashare page.
Works in Windows PowerShell 5.1 (built in) and PowerShell 7: it uses .NET HttpClient, not curl, so the key is
never on a command line.
#>
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Paths)
$ErrorActionPreference = 'Stop'
$Url = '@@CAPTURE_URL@@'
$Dir = Join-Path $env:APPDATA 'Novashare'
$KeyFile = Join-Path $Dir 'key.dat'
$Self = Join-Path $Dir 'novashare-send.ps1'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Net.Http

function Show-Note([string]$text, [string]$icon = 'Information') {
    [void][System.Windows.Forms.MessageBox]::Show($text, 'Novashare', 'OK', $icon)
}

if (-not $Paths -or $Paths.Count -eq 0) {
    # --- setup
    New-Item -ItemType Directory -Force -Path $Dir | Out-Null
    $sec = Read-Host -AsSecureString 'Paste your Novashare key (from the Novashare "Save from anywhere" page)'
    if ($sec.Length -lt 20) { Show-Note 'That does not look like a Novashare key. Nothing was changed.' 'Warning'; exit 1 }
    $sec | ConvertFrom-SecureString | Set-Content -Path $KeyFile -Encoding ASCII
    Copy-Item -Path $PSCommandPath -Destination $Self -Force
    $sendTo = [Environment]::GetFolderPath('SendTo')
    $ws = New-Object -ComObject WScript.Shell
    $lnk = $ws.CreateShortcut((Join-Path $sendTo 'Novashare.lnk'))
    $lnk.TargetPath = (Get-Command powershell.exe).Source
    $lnk.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Self`""
    $lnk.Description = 'Send to Novashare'
    $lnk.Save()
    Show-Note 'Done. Right-click any file > Send to > Novashare.'
    exit 0
}

# --- send
if (-not (Test-Path $KeyFile)) { Show-Note 'Novashare is not set up on this PC. Run the setup script first.' 'Warning'; exit 1 }
$sec = Get-Content $KeyFile | ConvertTo-SecureString
$key = [System.Net.NetworkCredential]::new('', $sec).Password
$client = [System.Net.Http.HttpClient]::new()
$client.Timeout = [TimeSpan]::FromMinutes(60)
$client.DefaultRequestHeaders.Authorization = [System.Net.Http.Headers.AuthenticationHeaderValue]::new('Bearer', $key)
$lines = @()
foreach ($p in $Paths) {
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { $lines += "$([IO.Path]::GetFileName($p)): skipped (a folder or missing)"; continue }
    $form = [System.Net.Http.MultipartFormDataContent]::new()
    $stream = [IO.File]::OpenRead($p)
    try {
        $form.Add([System.Net.Http.StreamContent]::new($stream), 'file', [IO.Path]::GetFileName($p))
        $res = $client.PostAsync($Url, $form).GetAwaiter().GetResult()
        $body = $res.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        try { $msg = ($body | ConvertFrom-Json).message } catch { $msg = "HTTP $([int]$res.StatusCode)" }
        $lines += "$([IO.Path]::GetFileName($p)): $msg"
    } catch {
        $lines += "$([IO.Path]::GetFileName($p)): not sent ($($_.Exception.GetType().Name)). Check the connection and try again."
    } finally { $stream.Dispose(); $form.Dispose() }
}
$client.Dispose()
Show-Note ($lines -join "`n")
