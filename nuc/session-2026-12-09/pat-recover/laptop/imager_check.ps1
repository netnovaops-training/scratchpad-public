# Show Imager first-boot settings on pat's SD with secret values masked. 2026-12-10.
foreach ($f in 'user-data','network-config','meta-data') {
  "== $f"
  Get-Content "D:\$f" | ForEach-Object {
    if ($_ -match '(?i)(passw|psk|hash|key|token|secret|ssh-|\$6\$|\$y\$)') { ($_ -replace '(:\s*).+$', '$1<masked>') -replace 'ssh-\S+ \S+','ssh-<masked>' } else { $_ }
  }
}
'== partitions'; Get-Partition -DiskNumber 1 | ForEach-Object { "$($_.PartitionNumber) $($_.Type) $([math]::Round($_.Size/1GB,1)) GB" }
