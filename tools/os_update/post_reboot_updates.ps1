<#
.SYNOPSIS
  One-time run after the 2026-12-22 reboot: update Claude Code, GitHub CLI, Git, then the Tuesday maintenance
  (NVIDIA driver, Docker Desktop, every container image, Hermes, Ollama) and Windows Update. Removes its own task.

.DESCRIPTION
  Jason 2026-12-22: "reboot and update all containers, PC OS and Claude and GitHub on PC". The PC was choked before
  the reboot (246 powershell.exe processes, WMI hung), so updating then would have failed; this runs from the task
  "PC updates after reboot (once)" at the first sign-in after the reboot, as Jason, elevated.
  1. winget: GitHub.cli, Git.Git (Git's update moves git.exe; Controlled Folder Access already allows ucrt64\git.exe)
  2. claude update (Claude Code CLI). The Claude desktop app is a Store app: the Store updates it.
  3. pc_maintenance.ps1 (its own hello / needs-a-look email through the NUC)
  4. pc_update_restart.ps1 (Windows Update; restarts only if needed, 35 min later) + pc_restart_notice.ps1 (email)
  Log: C:\ProgramData\pc-update\pc-update.log (steps 3-4) and %LOCALAPPDATA%\pc-update\post-reboot.log (1-2).
#>
$ErrorActionPreference = "Continue"
$me = Join-Path $env:LOCALAPPDATA "pc-update"; New-Item -ItemType Directory -Force $me | Out-Null
$log = Join-Path $me "post-reboot.log"
function Write-Step([string]$m) { Add-Content $log ("{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) }
Start-Sleep -Seconds 120                                   # let Docker Desktop and the stack start first
Write-Step "start"
foreach ($id in "GitHub.cli", "Git.Git") {
  winget upgrade --id $id -e --silent --accept-package-agreements --accept-source-agreements --disable-interactivity *> $null
  Write-Step "winget $id exit $LASTEXITCODE"
}
$claude = Get-Command claude -ErrorAction SilentlyContinue
if ($claude) { $o = & claude update 2>&1 | Select-Object -Last 2; Write-Step "claude update: $($o -join ' ')" } else { Write-Step "claude CLI not on PATH" }
& powershell -NoProfile -ExecutionPolicy Bypass -File "D:\scratchpad\tools\os_update\pc_maintenance.ps1"
Write-Step "pc_maintenance exit $LASTEXITCODE"
& powershell -NoProfile -ExecutionPolicy Bypass -File "C:\ProgramData\pc-update\pc_update_restart.ps1"
Write-Step "pc_update_restart exit $LASTEXITCODE"
& powershell -NoProfile -ExecutionPolicy Bypass -File "D:\scratchpad\tools\os_update\pc_restart_notice.ps1"
Write-Step "restart notice exit $LASTEXITCODE"
Unregister-ScheduledTask -TaskName "PC updates after reboot (once)" -Confirm:$false -ErrorAction SilentlyContinue
Write-Step "done; one-time task removed"
