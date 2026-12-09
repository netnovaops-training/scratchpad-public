# pass_cli_update.ps1 (2026-12-08, ticket P3-OPS-automate-pass-cli-updates-nuc-pi). PC side of the pass-cli updater.
# Scheduled task "pass-cli update" runs it daily 05:45. Reads the ONE pin file from the NUC
# (~/nuc-homelab/pass-cli.pin), and if the installed version differs: downloads the Windows zip from the GitHub
# release, checks the pinned SHA-256, tests the new exe (reports the version + same vault count as the old one),
# keeps the old exe as pass-cli-<old>.exe, swaps, re-tests, rolls back on failure. Never prints a secret.
# Result line goes to the NUC (~/nuc-homelab/audit/pc-pass-cli.txt); OK/FAILED also mails via ~/pass-cli-pc.alert.
# Test without changing anything: -PinFile <local file> -DryRun
# 2026-12-08 (Jason: "running the update on PC updates all computers"): after the PC step (OK, NOOP or FAILED) it
# runs the NUC's ~/bin/pass_cli_nightly.sh, which updates the NUC and the Pi from the same pin, so ONE command
# updates all three. -PcOnly skips that. -DryRun only shows the NUC/Pi versions. The NUC cron 05:15 stays as a
# fallback for days the PC is off (NOOP when nothing changed).
param([string]$PinFile = "", [switch]$DryRun, [switch]$PcOnly)
$ErrorActionPreference = "Stop"
$env:PROTON_PASS_KEY_PROVIDER = "fs"
$Dir = Join-Path $env:LOCALAPPDATA "Programs\ProtonPass"
$Exe = Join-Path $Dir "pass-cli.exe"
$Log = Join-Path $env:LOCALAPPDATA "pass-cli-update.log"
$Nuc = "server@100.64.0.10"

function Report([string]$line) {
    Add-Content -Path $Log -Value ("{0} {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $line)
    Write-Output $line
    if ($DryRun) { return }
    try {
        $line | ssh -o BatchMode=yes -o ConnectTimeout=15 $Nuc "mkdir -p ~/nuc-homelab/audit && cat > ~/nuc-homelab/audit/pc-pass-cli.txt"
        if ($line -match '^(OK|FAILED)') {
            "pass-cli update on the PC`n`n$line`n`nPin: ~/nuc-homelab/pass-cli.pin. PC log: $Log" |
                ssh -o BatchMode=yes -o ConnectTimeout=15 $Nuc "cat > ~/pass-cli-pc.alert"
        }
    } catch { Add-Content -Path $Log -Value "  (could not reach the NUC to report)" }
}
function VaultCount([string]$exe) {
    try {
        $j = & $exe vault list --output json 2>$null | ConvertFrom-Json
        return @($(if ($j.vaults) { $j.vaults } else { $j })).Count
    } catch { return -1 }
}
function ExeVersion([string]$exe) { ((& $exe --version 2>$null) -split ' ')[3] }

try {
    $pinText = if ($PinFile) { Get-Content $PinFile -Raw } else { (ssh -o BatchMode=yes -o ConnectTimeout=15 $Nuc "cat ~/nuc-homelab/pass-cli.pin") -join "`n" }
    $want = ([regex]::Match($pinText, '(?m)^version=(\S+)')).Groups[1].Value
    $sha = ([regex]::Match($pinText, '(?m)^pass-cli-windows-x86_64\.zip=([0-9a-f]{64})')).Groups[1].Value
    if (-not $want -or -not $sha) { Report "FAILED pc: pin file incomplete or NUC not reached"; exit 1 }
    $old = ExeVersion $Exe
    if ($old -eq $want) { Report "NOOP pc: $want"; exit 0 }
    if ($DryRun) { Report "DRYRUN pc: would update $old -> $want"; exit 0 }

    $work = Join-Path $env:TEMP "pass-cli-$want"
    if (Test-Path $work) { Remove-Item -LiteralPath $work -Recurse -Force }
    New-Item -ItemType Directory -Path $work | Out-Null
    $zip = Join-Path $work "pass-cli-windows-x86_64.zip"
    Invoke-WebRequest -UseBasicParsing -Uri "https://github.com/protonpass/pass-cli/releases/download/$want/pass-cli-windows-x86_64.zip" -OutFile $zip
    if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $sha) { Report "FAILED pc: sha256 mismatch (kept $old)"; exit 1 }
    Expand-Archive -LiteralPath $zip -DestinationPath $work
    $new = Get-ChildItem -LiteralPath $work -Recurse -Filter "pass-cli.exe" | Select-Object -First 1 -ExpandProperty FullName
    if (-not $new -or (ExeVersion $new) -ne $want) { Report "FAILED pc: new exe does not report $want (kept $old)"; exit 1 }
    $oldN = VaultCount $Exe; $newN = VaultCount $new
    if ($oldN -lt 1 -or $oldN -ne $newN) { Report "FAILED pc: vault count old=$oldN new=$newN (kept $old)"; exit 1 }
    $backup = Join-Path $Dir "pass-cli-$old.exe"
    # 2026-12-08: first real run FAILED with IOException: a long-running `pass-cli run ... docker mcp gateway`
    # holds pass-cli.exe open, and Windows cannot overwrite a running exe. It CAN rename one, so move the old
    # exe aside (the running process keeps working from the renamed file) and copy the new one into the name.
    if (Test-Path -LiteralPath $backup) { Remove-Item -LiteralPath $backup -Force }
    Move-Item -LiteralPath $Exe -Destination $backup
    Copy-Item -LiteralPath $new -Destination $Exe
    $afterN = VaultCount $Exe
    if ($afterN -ne $oldN -or (ExeVersion $Exe) -ne $want) {
        Remove-Item -LiteralPath $Exe -Force
        Move-Item -LiteralPath $backup -Destination $Exe
        Report "FAILED pc: installed exe saw $afterN vaults, rolled back to $old"; exit 1
    }
    Report "OK pc: $old -> $want ($oldN vaults OK, old kept as pass-cli-$old.exe)"
} catch {
    Report ("FAILED pc: " + $_.Exception.GetType().Name + " at line " + $_.InvocationInfo.ScriptLineNumber)
    exit 1
} finally {
    # Runs on every exit path above (PowerShell runs finally even after `exit`). The NUC script mails OK/FAILED itself.
    if (-not $PcOnly) {
        try {
            if ($DryRun) {
                $v = ssh -o BatchMode=yes -o ConnectTimeout=15 $Nuc "echo nuc: `$(~/.local/bin/pass-cli --version) '|' pi: `$(ssh -o BatchMode=yes -o ConnectTimeout=15 -p 1143 jason@100.64.0.11 .local/bin/pass-cli --version)"
                Write-Output "DRYRUN others (no change): $v"
            } else {
                $r = ssh -o BatchMode=yes -o ConnectTimeout=15 $Nuc "~/bin/pass_cli_nightly.sh"
                Add-Content -Path $Log -Value ("{0} others: {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $r)
                Write-Output "others: $r"
            }
        } catch { Write-Output "others: FAILED (NUC not reached)"; Add-Content -Path $Log -Value "  others: NUC not reached" }
    }
}
