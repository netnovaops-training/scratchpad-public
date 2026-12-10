# pat_cleanup_20261208.ps1 -- P1-SEC-clean-up-proton-pass-access-tokens. JASON runs this on the PC (Claude may not
# delete tokens). Token IDs are management handles, not secrets; no token value is read or printed.
# In use (2026-12-08, `pass-cli info` on each machine): NUC worker-20261115, Hermes hermes-worker-20261028,
# Pi pi5-worker-20261028 (one of three with that name). Everything else below is unused; deleting all unused
# tokens also removes the burned pst_974c one from 10-28, whichever it was.
#   Part 1: delete 5 tokens nobody uses.
#   Part 2: the 3 Pi duplicates: delete one at a time and check the Pi still reads its 8 vaults after each.
#           Stops at the first failure (that one was the Pi's: make a new Pi token, new_pi5_token.py).
# SuperNova x2 and "pi5 worker" are NOT touched: Jason says whether they are his.
$ErrorActionPreference = "Stop"
$env:PROTON_PASS_KEY_PROVIDER = "fs"
function Remove-Pat([string]$id, [string]$name) {
    pass-cli personal-access-token delete "--personal-access-token-id=$id" | Out-Null
    Write-Output "deleted $name"
}
function Test-Pi {
    # Pi helper: log out, re-login from the token file, print the vault count (quoting-safe; tested 12-08 = 8).
    $n = ssh -o BatchMode=yes -o ConnectTimeout=15 -p 1143 jason@100.64.0.11 "~/bin/pass_relogin_check.sh"
    return "$n".Trim()
}

Write-Output "== Part 1: unused tokens"
Remove-Pat "fJzWkChwT_c6nliaqJN8k2QNEC-_DYFsM5CMuFF-n_VOzHIAp6XFn8wcfGYPfKTwChu4rpGuTyws4cywszGnrQ==" "worker-20261027"
Remove-Pat "GelxG0j_4ZT9WShKtbeIztSYbu38VqEGJNDAWWzG43TYDscxfU9t1anEtLQptDBqLbrmVFut_xy_Bnr-aMW0kQ==" "worker-20261028"
Remove-Pat "t_jpRyTjjbDkWlrCVNwS1dKze66FqZqGU0nMnpx1tg6M-Wd1HfChK6JZIzAYkbZaMY_He9mwavrc4fUlV1B6Rg==" "nuc-worker-rotated-20261028"
Remove-Pat "zx2yy8yS0skhYkT0AhF900IAGZHdmJXNpSUkHKd2n0EjauJNqpPYk8tSk-1qBdkf0d9ZjnHAc6dtnuNrE-AmLA==" "nuc-worker-20261029"
Remove-Pat "dgcGrjLMiX-Bmjd8Uy5LpfhQ0m2xpf0-kq4Z6X9NjYpW50lxBSyOXF4rzAeKBlJgz9U6gInxdAzlbosIYMyhoA==" "pi5-worker-rotated-20261028"

Write-Output "== Part 2: Pi duplicates (Pi before: $(Test-Pi) vaults, expect 8)"
$dups = @("QaB4KVYbIlhTn7LSxYMO-Tnc1jjXMWh62pFk4B43AVlwM37FrY3u9w9c4DGjj1_bfLeGJKHa9Q2OVoHXmAWBew==",
          "K8efuSNBqHn3_orM4sbFi6fB-1w2r1zXeVmPByandeGHV5zMJjNf5f_XY195xIqKGzgcfspXi_dJXJfQOT_SiA==",
          "ByBBf1RgpEkeA7BGjD6zgDcF9oh_QQpEsyV0egiq0a_oepixIBNvlw2nV1T9TiSmipE0ef7NdEml5AHXDJL0-g==")
$ok = 0
foreach ($id in $dups) {
    if ($ok -ge 2) { break }
    Remove-Pat $id "pi5-worker-20261028 ($($id.Substring(0,6))...)"
    $n = Test-Pi
    if ($n -eq "8") { Write-Output "  Pi still reads 8 vaults: that one was unused"; $ok++ }
    else { Write-Output "  STOP: Pi now reads '$n' vaults. That was the Pi's token. Make a new one (new_pi5_token.py), then delete the rest."; break }
}
Write-Output "== Left:"
pass-cli personal-access-token list
# 2026-12-08: first run printed "syntax error near unexpected token `('" here (python one-liner lost its quotes in
# PowerShell -> ssh). Count in PowerShell instead; nothing to quote on the far side.
$nj = (ssh -o BatchMode=yes server@100.64.0.10 "~/bin/pass vault list --output json") -join "`n" | ConvertFrom-Json
Write-Output "NUC check: $(@($(if ($nj.vaults) { $nj.vaults } else { $nj })).Count) vaults (expect 9)"
