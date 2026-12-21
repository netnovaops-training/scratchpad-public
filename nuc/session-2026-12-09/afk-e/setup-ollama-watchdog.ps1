<#
  setup-ollama-watchdog.ps1 (2026-12-09 afk e) -- run ONCE in a normal (not admin) PowerShell.
  Copies ollama-watchdog.ps1 next to gpu-rotation.ps1 and registers the task "Ollama watchdog": every 10 min,
  as Jason, hidden, only while signed in (Docker Desktop runs in the session anyway).
  Undo: Unregister-ScheduledTask "Ollama watchdog" -Confirm:$false
  Pause (long GPU work that keeps Ollama off): New-Item C:\Logs\ollama-watchdog.pause   (delete it after)
#>
$ErrorActionPreference = 'Stop'
$dst = 'C:\Jasons New Site\www\pc-cleanup\ollama-watchdog.ps1'
Copy-Item (Join-Path $PSScriptRoot 'ollama-watchdog.ps1') $dst -Force
$act = New-ScheduledTaskAction -Execute 'powershell.exe' `
       -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$dst`""
$trg = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 10)
$set = New-ScheduledTaskSettingsSet -ExecutionTimeLimit (New-TimeSpan -Minutes 2) -MultipleInstances IgnoreNew `
       -StartWhenAvailable -AllowStartIfOnBatteries
Register-ScheduledTask 'Ollama watchdog' -Action $act -Trigger $trg -Settings $set `
  -Description 'Starts Docker Ollama when a GPU job left it stopped > 30 min (afk 12-09). Log C:\Logs\ollama-watchdog.log' | Out-Null
"registered 'Ollama watchdog' (every 10 min); dry run now:"
& $dst -DryRun
