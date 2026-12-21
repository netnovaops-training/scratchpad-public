# Ticket 193 (afk run j, 2026-12-09): PC drive health without CrystalDiskInfo (Windows storage counters).
Get-PhysicalDisk | Select-Object DeviceId,FriendlyName,MediaType,@{n='GB';e={[math]::Round($_.Size/1GB)}},HealthStatus | Format-Table -AutoSize | Out-String -Width 160
Get-PhysicalDisk | Get-StorageReliabilityCounter | Select-Object DeviceId,Temperature,Wear,ReadErrorsUncorrected,WriteErrorsUncorrected,PowerOnHours | Format-Table -AutoSize | Out-String -Width 160
