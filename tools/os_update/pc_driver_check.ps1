<#
.SYNOPSIS
  Monthly PC driver/BIOS check: record versions, email Jason only when something is old. Never installs anything.

.DESCRIPTION
  Ticket P1-SEC-patch-cve-watch-every-machine-container, part 8/9 (2026-12-07). Jason: "check monthly, never
  auto-flash BIOS". Reads (no admin needed): board + BIOS (Win32_BIOS), NVIDIA driver (nvidia-smi), AMD chipset
  pieces, network and audio drivers (Win32_PnPSignedDriver). Writes this month's versions to
  %LOCALAPPDATA%\pc-update\drivers-<yyyy-MM>.json and compares with the last file (changes are listed).
  Mails (through the NUC: ~/pc-drivers.alert + nuc_alert_mail.py, same path as pc_restart_notice.ps1) only when a
  driver is older than its limit, with where to update it by hand:
    GPU 60 days      -> NVIDIA App (it also checks daily: task NvDriverUpdateCheckDaily)
    chipset 120 days -> amd.com/en/support/download/drivers.html (Chipset, B650) or Gigabyte Control Center
    network 120 days -> Gigabyte Control Center (LAN + Wi-Fi) or Windows Update optional drivers
    BIOS 180 days    -> Gigabyte Control Center or gigabyte.com B650 AORUS ELITE AX support page; flash by hand,
                        on mains power, never from this script
  Runs as Jason from task "PC driver check (monthly)" (first Saturday 10:00).

.EXAMPLE
  pc_driver_check.ps1 -NoMail     # print the report, send nothing
#>
param([switch]$NoMail)
$ErrorActionPreference = "Stop"
$me = Join-Path $env:LOCALAPPDATA "pc-update"
New-Item -ItemType Directory -Force -Path $me | Out-Null
$now = Get-Date
$limits = @{ GPU = 60; Chipset = 120; Network = 120; BIOS = 180 }

$bios = Get-CimInstance Win32_BIOS
$board = Get-CimInstance Win32_BaseBoard
$items = [System.Collections.Generic.List[object]]::new()
$items.Add([pscustomobject]@{ Kind = "BIOS"; Name = "$($board.Manufacturer -replace ' Technology.*','') $($board.Product)"; Version = $bios.SMBIOSBIOSVersion; Date = $bios.ReleaseDate })
$drv = Get-CimInstance Win32_PnPSignedDriver
foreach ($d in $drv) {
  if (-not $d.DeviceName -or -not $d.DriverDate) { continue }
  $kind = $null
  if ($d.DeviceClass -eq 'DISPLAY' -and $d.DriverProviderName -match 'NVIDIA') { $kind = 'GPU' }
  elseif ($d.DeviceClass -eq 'SYSTEM' -and $d.DriverProviderName -match 'Advanced Micro|AMD' -and $d.DeviceName -match 'GPIO|SMBUS|PCI|PSP|I2C|Chipset') { $kind = 'Chipset' }
  # Microsoft's own inbox adapters (e.g. Wi-Fi Direct Virtual Adapter) carry a fixed 2006 date: not vendor drivers
  elseif ($d.DeviceClass -eq 'NET' -and $d.DriverProviderName -notmatch '^Microsoft' -and $d.DeviceName -match 'Ethernet|GbE|Wi-?Fi|Wireless|NIC') { $kind = 'Network' }
  if ($kind) { $items.Add([pscustomobject]@{ Kind = $kind; Name = $d.DeviceName; Version = $d.DriverVersion; Date = $d.DriverDate }) }
}
$items = $items | Sort-Object Kind, Name -Unique
$gpu = (& nvidia-smi --query-gpu=driver_version --format=csv,noheader 2>$null)
$rows = foreach ($i in $items) {
  $age = [int]($now - $i.Date).TotalDays
  [pscustomobject]@{ kind = $i.Kind; name = $i.Name; version = $(if ($i.Kind -eq 'GPU' -and $gpu) { "$gpu ($($i.Version))" } else { $i.Version });
                     date = $i.Date.ToString("yyyy-MM-dd"); age_days = $age; old = ($age -gt $limits[$i.Kind]) }
}

# compare with last month's file
$prevFile = Get-ChildItem $me -Filter "drivers-*.json" | Where-Object Name -ne ("drivers-{0}.json" -f $now.ToString("yyyy-MM")) | Sort-Object Name | Select-Object -Last 1
$changes = @()
if ($prevFile) {
  $prev = Get-Content $prevFile.FullName -Raw | ConvertFrom-Json
  foreach ($r in $rows) {
    $p = $prev | Where-Object { $_.name -eq $r.name } | Select-Object -First 1
    if ($p -and $p.version -ne $r.version) { $changes += "$($r.name): $($p.version) -> $($r.version)" }
  }
}
$rows | ConvertTo-Json | Set-Content (Join-Path $me ("drivers-{0}.json" -f $now.ToString("yyyy-MM"))) -Encoding utf8

$where = @{ GPU = "NVIDIA App > Drivers"; Chipset = "amd.com drivers page (Chipset > B650) or Gigabyte Control Center";
            Network = "Gigabyte Control Center (LAN/Wi-Fi) or Windows Update > Optional updates";
            BIOS = "Gigabyte Control Center or gigabyte.com B650 AORUS ELITE AX > Support > BIOS (flash by hand, on mains power)" }
$old = @($rows | Where-Object old)
$report = @("PC driver check $($now.ToString('yyyy-MM-dd')) (SUPERNOVA). Nothing was installed.", "")
$report += ($rows | ForEach-Object { "{0,-8} {1,-44} {2,-28} {3} ({4} days){5}" -f $_.kind, $_.name.Substring(0, [Math]::Min(44, $_.name.Length)), $_.version, $_.date, $_.age_days, $(if ($_.old) { "  OLD" } else { "" }) })
if ($changes) { $report += @("", "Changed since $($prevFile.BaseName):") + ($changes | ForEach-Object { "  $_" }) }
if ($old) { $report += @("", "Update by hand:") + ($old | Select-Object -ExpandProperty kind -Unique | ForEach-Object { "  $_ (limit $($limits[$_]) days): $($where[$_])" }) }
$report | Write-Output

if ($old -and -not $NoMail) {
  ($report -join "`n") | & ssh -o BatchMode=yes -o ConnectTimeout=15 server@100.64.0.10 "cat > ~/pc-drivers.alert && cd ~/learning-src && python3 nuc_alert_mail.py"
  if ($LASTEXITCODE -ne 0) { Write-Output "MAIL FAILED (ssh exit $LASTEXITCODE)"; exit 1 }
  Write-Output "mailed: $($old.Count) old item(s)"
}
