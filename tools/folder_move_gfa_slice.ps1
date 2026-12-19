<#
folder_move_gfa_slice.ps1 - step 4, first slice of P1-DOC-unified-folder-structure-code-documents-data.
Moves the idle Garden for All work folders from D:\ into D:\Code\garden-for-all\<name> and leaves a
junction at every old path, so any script or habit that still uses D:\<name> keeps working.

  pwsh -File folder_move_gfa_slice.ps1           -> dry run: prints what would happen, changes nothing
  pwsh -File folder_move_gfa_slice.ps1 -Apply    -> does it; log D:\archive\2026-12-08\gfa-slice\move-log.csv

Why two methods (finding 2026-12-08 autopilot, before this script existed):
  The 12-08 12:20 dry run called these "9 git clones". Wrong: 7 of them are git WORKTREES of
  D:\_parked\Robin-Garden-for-all (their .git is a file "gitdir: D:/_parked/.../worktrees/<name>"), each with
  ~60 uncommitted deletions (START-HERE/*). A plain copy + junction would leave git pointing at the old
  path; `git worktree move` is the git-supported way and keeps the uncommitted state as it is.
  gfa-photo-check is its own repo with NO commits (rust/ and site/ untracked, 42 MB): nothing protects it
  but the files, so it is copied, every file hash-checked, and the old folder kept in D:\archive.
  gfa-scan-queue-out (5 files, no git) is handled the same way.
Safety: every folder is zipped to D:\archive\2026-12-08\gfa-slice\ first. Nothing is deleted.
Undo: remove the junction (Remove-Item D:\<name>, junction only), then
  worktrees: git -C D:\_parked\Robin-Garden-for-all worktree move D:\Code\garden-for-all\<name> D:\<name>
  copies:    move D:\archive\2026-12-08\gfa-slice\old\<name> back to D:\<name>.
Checked before writing: no Windows scheduled task names these paths (d-drive-dryrun-2026-12-08.csv, 0 refs);
pc_fill.py excludes D:\gfa- but also has an INCLUDE allowlist, so D:\Code is never copied into Photos.
#>
param([switch]$Apply)
$ErrorActionPreference = 'Stop'

$Repo = 'D:\_parked\Robin-Garden-for-all'
$Dest = 'D:\Code\garden-for-all'
$Arch = 'D:\archive\2026-12-08\gfa-slice'
$Worktrees = 'gfa-gallery', 'gfa-source-link', 'gfa-image-index', 'gfa-plant-ai', 'gfa-manual-v2',
             'gfa-scan-queue', 'garden-page-builder'
$Copies = 'gfa-photo-check', 'gfa-scan-queue-out'
$Log = [System.Collections.Generic.List[object]]::new()

function Write-Step($name, $what, $result) {
    $Log.Add([pscustomobject]@{ time = (Get-Date -Format s); name = $name; what = $what; result = $result })
    Write-Output "$name | $what | $result"
}

function Get-TreeHashes($root) {
    # Relative path -> SHA256 for every file; used to prove the copy is byte-identical.
    $h = @{}
    Get-ChildItem -LiteralPath $root -Recurse -File -Force | ForEach-Object {
        $h[$_.FullName.Substring($root.Length)] = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
    }
    $h
}

function Test-Ready($name) {
    # Refuse a folder that is already a junction (a re-run) or whose target exists.
    $old = Get-Item -LiteralPath "D:\$name" -Force -ErrorAction SilentlyContinue
    if (-not $old) { Write-Step $name 'check' 'SKIP: D:\ folder missing'; return $false }
    if ($old.LinkType) { Write-Step $name 'check' "SKIP: already a $($old.LinkType)"; return $false }
    if (Test-Path -LiteralPath "$Dest\$name") { Write-Step $name 'check' 'SKIP: target exists'; return $false }
    $true
}

if ($Apply) { New-Item -ItemType Directory -Force -Path $Dest, "$Arch\old" | Out-Null }

foreach ($name in $Worktrees + $Copies) {
    if (-not (Test-Ready $name)) { continue }
    $old = "D:\$name"; $new = "$Dest\$name"
    if (-not $Apply) { Write-Step $name 'plan' "zip, then $(if ($name -in $Worktrees) {'git worktree move'} else {'copy+hash'}) to $new, junction at $old"; continue }

    # Compress-Archive failed here 2026-12-08 ("Could not find file ...\gfa-gallery.zip" from its FileStream,
    # folder existed and pwsh could write a .txt there), so Windows' own bsdtar writes the zip instead.
    & "$env:SystemRoot\System32\tar.exe" -a -cf "$Arch\$name.zip" -C 'D:\' $name
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath "$Arch\$name.zip")) {
        Write-Step $name 'zip' "FAILED tar exit $LASTEXITCODE; nothing moved"; continue
    }
    Write-Step $name 'zip' "$Arch\$name.zip $((Get-Item "$Arch\$name.zip").Length) bytes"

    if ($name -in $Worktrees) {
        $before = (git -C $old status --porcelain | Measure-Object).Count
        git -C $Repo worktree move $old $new
        if ($LASTEXITCODE -ne 0) { Write-Step $name 'move' "FAILED exit $LASTEXITCODE"; continue }
        $after = (git -C $new status --porcelain | Measure-Object).Count
        Write-Step $name 'move' "git worktree move ok; changes before $before after $after"
        if ($before -ne $after) { Write-Step $name 'check' 'WARN: change count differs, junction not made'; continue }
    } else {
        $src = Get-TreeHashes $old
        robocopy $old $new /E /COPY:DAT /DCOPY:DAT /R:1 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { Write-Step $name 'copy' "FAILED robocopy $LASTEXITCODE"; continue }
        $dst = Get-TreeHashes $new
        $bad = @($src.Keys | Where-Object { $dst[$_] -ne $src[$_] })
        if ($bad.Count -or $dst.Count -ne $src.Count) {
            Write-Step $name 'hash' "FAILED: $($bad.Count) differ, files $($src.Count) vs $($dst.Count); old left in place"
            continue
        }
        Write-Step $name 'hash' "$($src.Count) files identical"
        Move-Item -LiteralPath $old -Destination "$Arch\old\$name"   # same volume: a rename, kept 30+ days
        Write-Step $name 'keep' "old copy -> $Arch\old\$name"
    }
    New-Item -ItemType Junction -Path $old -Target $new | Out-Null
    Write-Step $name 'junction' "$old -> $new"
}

if ($Apply) { $Log | Export-Csv -NoTypeInformation -Append -Path "$Arch\move-log.csv" }
