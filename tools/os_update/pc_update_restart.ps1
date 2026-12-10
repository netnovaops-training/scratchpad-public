<#
.SYNOPSIS
  PC Windows Update: install what is pending, restart ONLY if Windows then needs it (5-minute warning).

.DESCRIPTION
  Ticket P1-SEC-patch-cve-watch-every-machine-container, part 6/9. Jason 2026-12-07 picked option 2: restart
  automatically, but only when a restart is pending (Docker apps down ~3 min; a 5-minute warning first, cancel with
  `shutdown /a`). Runs as SYSTEM from the task "PC Windows Update (Tue 21:00)".
  Installs software updates only (no drivers: BIOS/driver updates are part 8, never automatic). The policy
  NoAutoRebootWithLoggedOnUsers=1 stays: Windows itself still never restarts on its own; this script decides.
  Log: C:\ProgramData\pc-update\pc-update.log (one line per step). Winget apps are NOT done here: the existing task
  "Update all apps (weekly)" (Sun 04:30) does them.

.EXAMPLE
  pc_update_restart.ps1 -DryRun     # search + report only; installs nothing, never restarts
  pc_update_restart.ps1             # what the task runs
#>
# 2026-12-07 Jason: "send me email 30 minutes ahead". The restart now waits 35 min; this script writes
# restart-pending.txt (the restart time), and the user task "PC restart notice (Tue 21h05)"
# (pc_restart_notice.ps1, runs as Jason: it has his NUC ssh key, SYSTEM has none) mails it through the NUC at
# 21:05, 30 minutes ahead. If the mail fails the restart still happens on time (logged).
param([switch]$DryRun, [int]$WarnSeconds = 2100)
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:ProgramData "pc-update"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$log = Join-Path $dir "pc-update.log"
function Write-Step([string]$m) {
  $line = "{0}  {1}{2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $(if ($DryRun) { "[dry] " } else { "" }), $m
  Add-Content -Path $log -Value $line
  Write-Output $line
}
function Test-RebootPending {
  (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired") -or
  (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending")
}

try {
  Write-Step "start"
  $session = New-Object -ComObject Microsoft.Update.Session
  $found = $session.CreateUpdateSearcher().Search("IsInstalled=0 and IsHidden=0 and Type='Software'").Updates
  Write-Step "pending software updates: $($found.Count)"
  foreach ($u in $found) { Write-Step "  - $($u.Title)" }

  $needReboot = $false
  if ($found.Count -gt 0 -and -not $DryRun) {
    $todo = New-Object -ComObject Microsoft.Update.UpdateColl
    foreach ($u in $found) {
      if (-not $u.EulaAccepted) { $u.AcceptEula() }
      [void]$todo.Add($u)
    }
    $dl = $session.CreateUpdateDownloader(); $dl.Updates = $todo; $d = $dl.Download()
    Write-Step "download result: $($d.ResultCode) (2 = ok)"
    $ins = $session.CreateUpdateInstaller(); $ins.Updates = $todo; $r = $ins.Install()
    Write-Step "install result: $($r.ResultCode) (2 = ok, 3 = ok with errors), reboot required: $($r.RebootRequired)"
    $needReboot = [bool]$r.RebootRequired
  }
  $needReboot = $needReboot -or (Test-RebootPending)
  if (-not $needReboot) { Write-Step "no restart needed; done"; exit 0 }
  if ($DryRun) { Write-Step "a restart IS pending; a real run would restart in $WarnSeconds s"; exit 0 }
  $at = (Get-Date).AddSeconds($WarnSeconds)
  Set-Content -Path (Join-Path $dir "restart-pending.txt") -Value $at.ToString("yyyy-MM-dd HH:mm")
  Write-Step "restart needed: restarting at $($at.ToString('HH:mm')) (cancel: shutdown /a)"
  & shutdown.exe /r /t $WarnSeconds /d p:2:17 /c "Windows updates are installed. The PC restarts at $($at.ToString('HH:mm')). Save your work. To cancel: shutdown /a"
  exit 0
} catch {
  Write-Step "ERROR $($_.Exception.Message)"
  exit 1
}
