<#
.SYNOPSIS
  Read-only: which installed apps winget does NOT manage, and which of them have a winget id (part 7/9 of ticket
  P1-SEC-patch-cve-watch-every-machine-container, 2026-12-07).

.DESCRIPTION
  For every installed package with no winget source (Microsoft.WinGet.Client Get-WinGetPackage), sort it into:
    skip   - drivers, runtimes, SDK/update parts and Windows pieces that should stay as installed
    match  - the winget catalog has a package with exactly the same name (case ignored): can be adopted
    near   - the catalog has a package whose name starts with the app's name: check by hand
    none   - no winget package found: stays manual (listed for Jason)
  Changes nothing. Writes a CSV next to this script and prints counts.
#>
$ErrorActionPreference = "Stop"
Import-Module Microsoft.WinGet.Client
$out = Join-Path $env:TEMP ("winget-adopt-{0}.csv" -f (Get-Date -Format "yyyy-MM-dd"))
$skip = '(?i)^(Windows Driver Package|Microsoft Visual C\+\+|Microsoft \.NET|Microsoft ASP\.NET|Windows SDK|Windows Software Development|Windows App Certification|Universal CRT|vs_|Microsoft Windows Desktop Runtime|Update for|Security Update|Microsoft Update Health|Microsoft Edge WebView2|Microsoft Edge Update|Intel\(R\)|Realtek|AMD Chipset|NVIDIA (Graphics Driver|HD Audio|PhysX|FrameView|USBC)|Microsoft GameInput|Microsoft Web Deploy|IIS |Python \d\.\d+\.\d+ \(|Python Launcher|Teams Machine-Wide|Microsoft Office|Office 16 Click-to-Run|MSI Development|Entity Framework|SQL Server|Microsoft System CLR|Microsoft ODBC|Microsoft OLE DB)'
$rows = foreach ($p in (Get-WinGetPackage | Where-Object { -not $_.Source })) {
  $kind = "none"; $id = ""; $cand = ""
  if ($p.Name -match $skip) { $kind = "skip" }
  else {
    try { $hits = @(Find-WinGetPackage -Query $p.Name -Source winget -ErrorAction Stop | Select-Object -First 8) } catch { $hits = @() }
    $exact = $hits | Where-Object { $_.Name -ieq $p.Name } | Select-Object -First 1
    if ($exact) { $kind = "match"; $id = $exact.Id }
    else {
      $near = $hits | Where-Object { $_.Name -like ($p.Name.Split(' ')[0] + "*") } | Select-Object -First 1
      if ($near) { $kind = "near"; $cand = "$($near.Id) ($($near.Name))" }
    }
  }
  [pscustomobject]@{ kind = $kind; name = $p.Name; installed = $p.InstalledVersion; winget_id = $id; check_by_hand = $cand; local_id = $p.Id }
}
$rows | Sort-Object kind, name | Export-Csv -NoTypeInformation -Encoding utf8 $out
$rows | Group-Object kind | ForEach-Object { "{0,-6} {1}" -f $_.Name, $_.Count }
"CSV: $out"
