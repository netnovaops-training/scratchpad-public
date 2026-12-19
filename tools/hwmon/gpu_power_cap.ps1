<#
.SYNOPSIS
  Keep the RTX 4070 capped at 150 W across reboots (a startup task), or remove that task.

.DESCRIPTION
  2026-11-24, Jason: the GPU made a noise only under load. Pausing the ollama container made it
  stop while the fan kept spinning at 37%, so it was coil whine, not the fan. `nvidia-smi -pl 150`
  (stock 200 W) made it quieter; Jason: "Make that fix permanent for now".
  nvidia-smi's limit resets at every reboot, so this registers a SYSTEM task "GPU power cap 150W"
  that sets it again at startup. Run from an ADMIN PowerShell.

.EXAMPLE
  D:\scratchpad\tools\hwmon\gpu_power_cap.ps1            # install (and apply now)
  D:\scratchpad\tools\hwmon\gpu_power_cap.ps1 -Remove    # remove the task and go back to 200 W
#>
param([switch]$Remove, [int]$Watts = 150)
$ErrorActionPreference = "Stop"
$Name = "GPU power cap 150W"
$Smi  = "C:\Windows\System32\nvidia-smi.exe"

if ($Remove) {
  Unregister-ScheduledTask -TaskName $Name -Confirm:$false -ErrorAction SilentlyContinue
  & $Smi -pl 200 | Out-Null
  "removed; limit back to 200 W"
  exit 0
}
$action    = New-ScheduledTaskAction -Execute $Smi -Argument "-pl $Watts"
$trigger   = New-ScheduledTaskTrigger -AtStartup
$trigger.Delay = "PT30S"   # give the driver time to load
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -RunLevel Highest
Register-ScheduledTask -TaskName $Name -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null
& $Smi -pl $Watts | Out-Null
& $Smi --query-gpu=power.limit --format=csv,noheader
"task '$Name' installed: runs at every startup"
