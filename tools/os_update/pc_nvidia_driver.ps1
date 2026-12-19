<#
.SYNOPSIS
  Silent NVIDIA GeForce driver update for the PC's RTX 4070, only when NVIDIA has a newer one (2026-12-07).

.DESCRIPTION
  Jason 2026-12-07 chose option 2: "build the silent auto-install". Runs as SYSTEM inside the Tuesday maintenance
  (before the 21:00 Windows Update), never on its own. Steps:
   1. installed version from nvidia-smi
   2. newest WHQL DCH driver for RTX 4070 / Windows 11 from NVIDIA's driver lookup
      (psid 127 = GeForce RTX 40 Series, pfid 1015 = RTX 4070, osID 135 = Windows 11; checked 12-07: 621.47)
   3. not newer -> done. GPU busy (over 20% use in 3 samples a minute apart: Ollama, image jobs) -> skipped this
      week, so a driver reset never kills a running job
   4. download over https from us.download.nvidia.com only; the file must be Authenticode-valid and signed by
      NVIDIA Corporation, and its size must match NVIDIA's answer, else it is deleted and nothing runs
   5. unpack with 7-Zip and install ONLY Display.Driver, HDAudio.Driver and PhysX (no NVIDIA App reinstall,
      no telemetry) with -s -noreboot -noeula -nofinish
   6. nvidia-smi must report the new version; the result goes to the log and the return code
  The display goes black for a few seconds during the install. No reboot here: the 21:00 Windows Update task
  restarts only if Windows says so. Undo: Device Manager > Display adapters > RTX 4070 > Driver > Roll Back Driver.
  Log: C:\ProgramData\pc-update\pc-update.log. Exit 0 = up to date or updated; 2 = skipped (GPU busy); 1 = failed.

.EXAMPLE
  pc_nvidia_driver.ps1 -DryRun      # steps 1-3 only: says what it would do
#>
param([switch]$DryRun)
$ErrorActionPreference = "Stop"
$dir = Join-Path $env:ProgramData "pc-update"
$work = Join-Path $dir "nvidia"
New-Item -ItemType Directory -Force -Path $work | Out-Null
$log = Join-Path $dir "pc-update.log"
function Write-Step([string]$m) {
  $line = "{0}  nvidia {1}{2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $(if ($DryRun) { "[dry] " } else { "" }), $m
  Add-Content -Path $log -Value $line
  Write-Output $line
}
$smi = "C:\Windows\System32\nvidia-smi.exe"
$sevenZip = "C:\Program Files\7-Zip\7z.exe"
$lookup = "https://gfwsl.geforce.com/services_toolkit/services/com/nvidia/services/AjaxDriverService.php?" +
          "func=DriverManualLookup&psid=127&pfid=1015&osID=135&languageCode=1033&isWHQL=1&dch=1&sort1=0&numberOfResults=1"

try {
  $installed = [version]((& $smi --query-gpu=driver_version --format=csv,noheader).Trim())
  $info = (Invoke-RestMethod $lookup -TimeoutSec 60).IDS[0].downloadInfo
  $latest = [version]$info.Version
  $url = [uri]$info.DownloadURL
  Write-Step "installed $installed, newest $latest ($($info.ReleaseDateTime))"
  if ($latest -le $installed) { Write-Step "up to date"; exit 0 }
  if ($url.Scheme -ne "https" -or $url.Host -ne "us.download.nvidia.com") { throw "unexpected download host $($url.Host)" }

  $busy = 0
  foreach ($i in 1..3) {
    $use = [int]((& $smi --query-gpu=utilization.gpu --format=csv,noheader,nounits).Trim())
    if ($use -gt 20) { $busy++ }
    if ($i -lt 3) { Start-Sleep -Seconds 60 }
  }
  if ($busy -ge 2) { Write-Step "GPU busy ($busy of 3 samples over 20%): skipped this week"; exit 2 }
  if ($DryRun) { Write-Step "would download $($url.AbsoluteUri) and install $latest"; exit 0 }

  $exe = Join-Path $work ("{0}.exe" -f $latest)
  Invoke-WebRequest $url.AbsoluteUri -OutFile $exe -UseBasicParsing -TimeoutSec 3600
  $sig = Get-AuthenticodeSignature $exe
  if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "O=NVIDIA Corporation") {
    Remove-Item $exe -Force
    throw "download not signed by NVIDIA (status $($sig.Status)); deleted, nothing installed"
  }
  $gb = (Get-Item $exe).Length / 1GB
  if ($info.DownloadURLFileSize -match '([0-9.]+)\s*GB' -and [math]::Abs($gb - [double]$Matches[1]) -gt 0.05) {
    Remove-Item $exe -Force
    throw ("download size {0:N2} GB does not match NVIDIA's {1}; deleted" -f $gb, $info.DownloadURLFileSize)
  }
  Write-Step ("downloaded {0:N2} GB, signature valid (NVIDIA Corporation)" -f $gb)

  $x = Join-Path $work "extract"
  if (Test-Path $x) { Remove-Item $x -Recurse -Force }
  & $sevenZip x $exe "-o$x" -y Display.Driver HDAudio PhysX NVI2 EULA.txt ListDevices.txt setup.cfg setup.exe | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "7-Zip could not unpack the driver (exit $LASTEXITCODE)" }
  $p = Start-Process -FilePath (Join-Path $x "setup.exe") -ArgumentList "Display.Driver HDAudio.Driver PhysX -s -noreboot -noeula -nofinish -passive" -Wait -PassThru
  Write-Step "setup exit code $($p.ExitCode)"
  Start-Sleep -Seconds 20
  $now = [version]((& $smi --query-gpu=driver_version --format=csv,noheader).Trim())
  Remove-Item $x -Recurse -Force
  Get-ChildItem $work -Filter "*.exe" | Where-Object Name -ne ("{0}.exe" -f $latest) | Remove-Item -Force
  if ($now -ne $latest) { throw "nvidia-smi still reports $now after the install (wanted $latest)" }
  Write-Step "updated $installed -> $now"
  exit 0
} catch {
  Write-Step "ERROR $($_.Exception.Message)"
  exit 1
}
