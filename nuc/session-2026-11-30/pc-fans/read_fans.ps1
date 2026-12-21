# read_fans.ps1 - print every fan RPM, fan control % and temperature the PC's sensors expose (2026-12-01).
# Jason: "see which fan on the PC is spinning so bad: GPU, case or CPU". Uses the installed LibreHardwareMonitor
# library (read-only; changes no fan setting). Run in Windows PowerShell 5.1 as admin (the library is .NET Framework
# and needs admin for the motherboard Super I/O chip). Samples 3 times, 2 s apart, so a fan that ramps shows up.
# OUTCOME: see the session README, "PC fans".
$d = 'C:\Users\USER\AppData\Local\Microsoft\WinGet\Packages\LibreHardwareMonitor.LibreHardwareMonitor_Microsoft.Winget.Source_8wekyb3d8bbwe'
Add-Type -Path (Join-Path $d 'LibreHardwareMonitorLib.dll')
$c = New-Object LibreHardwareMonitor.Hardware.Computer
$c.IsMotherboardEnabled = $true; $c.IsCpuEnabled = $true; $c.IsGpuEnabled = $true; $c.IsControllerEnabled = $true
$c.Open()
function Get-All($h) { $h; foreach ($s in $h.SubHardware) { Get-All $s } }
for ($i = 1; $i -le 3; $i++) {
  "--- sample $i"
  foreach ($top in $c.Hardware) {
    foreach ($h in (Get-All $top)) {
      $h.Update()
      foreach ($s in $h.Sensors) {
        if ($s.SensorType -in 'Fan', 'Control' -or ($s.SensorType -eq 'Temperature' -and $s.Name -match 'Tctl|Package|Core \(|GPU Core|GPU Hot|System|VRM|Chipset|PCH')) {
          '{0,-28} {1,-8} {2,-26} {3}' -f $h.Name, $s.SensorType, $s.Name, ([math]::Round([double]$s.Value, 1))
        }
      }
    }
  }
  Start-Sleep 2
}
$c.Close()
