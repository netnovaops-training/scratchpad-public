#!/bin/sh
# Read-only: what updates ran on pat's SD before it stopped booting. 2026-12-10.
M=/mnt/deecard
echo "== apt history"; grep -E "^(Start-Date|Commandline|End-Date)" $M/var/log/apt/history.log 2>/dev/null | tail -12
echo "== dpkg: kernel/firmware/eeprom/flash-kernel installs"; grep -E " (install|upgrade|configure) " $M/var/log/dpkg.log 2>/dev/null | grep -iE "linux-|firmware|eeprom|flash-kernel|raspi|u-boot" | tail -15
echo "== journal: update/shutdown words"; journalctl -D $M/var/log/journal --no-pager 2>/dev/null | grep -iE "eeprom|fwupd|flash-kernel|firmware update|reboot|shutdown|poweroff|sudo.*COMMAND" | grep -viE "psk|passw" | tail -20
echo "== bash history (jason)"; tail -25 $M/home/user/.bash_history 2>/dev/null | grep -viE "passw|psk|token|key"
echo "== boot firmware dir on rootfs"; ls -la $M/boot/firmware 2>/dev/null | head -5
echo "== eeprom staging files"; ls $M/boot/firmware/ $M/var/lib/flash-kernel 2>/dev/null | grep -iE "eeprom|recovery|pieeprom|RECOVERY"
