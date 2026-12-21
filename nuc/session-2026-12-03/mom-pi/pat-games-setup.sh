#!/usr/bin/env bash
# gpiod on Ubuntu 24.04 is v1.6: gpiomon syntax is "gpiomon -B pull-up [-f] [-n N] gpiochip0 PINS".
# pat-games-setup.sh (2026-12-03, Jason: "Setup RetroArch" on pat, the PS4-look Pi 4 case with a power button;
# "all that button should do is start and stop" the games). Retro only: NES, SNES, Game Boy/Color, arcade.
#
# Runs RetroArch full screen on the TV with NO desktop (KMS), next to the print server; printing never stops.
#   sudo bash pat-games-setup.sh            install + game menu on the TV + asks you to press the case button
#   sudo bash pat-games-setup.sh button     only the button step again
#   sudo bash pat-games-setup.sh button N   make the button on GPIO N start/stop the games (not power off)
# Status: written 2026-12-03, NOT yet run on the real Pi. Re-runnable.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo bash $0 $*"; exit 1; }
ADMIN="${SUDO_USER:?run with sudo from your own user}"
HOMED="/home/$ADMIN"
export DEBIAN_FRONTEND=noninteractive

# --- case button: find its pin, then make it start/stop the games (Jason 12-03: "roll that in") ---
find_button() {   # prints the GPIO number of the first press seen in 30 s, or nothing
  apt-get -y install gpiod >/dev/null
  # Header GPIOs watched with pull-up; GPIO3 skipped (busy as I2C on this Pi). gpiod v1.6 output:
  # "event: FALLING EDGE offset: 17 timestamp: [...]"
  timeout 30 gpiomon -B pull-up -n 1 gpiochip0 4 5 6 12 13 16 17 22 23 24 25 26 27 2>/dev/null \
    | sed -nE 's/.*offset: *([0-9]+).*/\1/p' | head -1 || true
}
setup_button() {
  PIN="$1"
  cat > /usr/local/bin/pat-game-button <<EOF
#!/bin/sh
# Case button on GPIO $PIN: each press toggles the RetroArch service (games on/off). Printing is not touched.
while gpiomon -B pull-up -f -n 1 gpiochip0 $PIN >/dev/null; do
  if systemctl is-active --quiet retroarch; then systemctl stop retroarch; else systemctl start retroarch; fi
  sleep 1   # ignore button bounce
done
EOF
  chmod 755 /usr/local/bin/pat-game-button
  cat > /etc/systemd/system/pat-game-button.service <<'EOF'
[Unit]
Description=Case power button starts/stops the games (RetroArch)
[Service]
ExecStart=/usr/local/bin/pat-game-button
Restart=always
[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload; systemctl enable --now pat-game-button
  echo "Button on GPIO $PIN now starts/stops the games."
}
button_step() {
  if systemctl is-enabled --quiet pat-game-button 2>/dev/null; then echo "button already set up"; return; fi
  echo; echo ">>> Press the case's power button ONCE now (watching 30 seconds)..."
  PIN="$(find_button)"
  if [ -n "$PIN" ]; then setup_button "$PIN"
  else
    echo "No button press seen. Either it is a hardware power switch (cannot be changed) or it uses GPIO3."
    echo "Tell Claude; re-run later with: sudo bash $0 button"
  fi
}
if [ "${1:-}" = "button" ]; then
  if [ -n "${2:-}" ]; then setup_button "$2"; else button_step; fi
  exit 0
fi

echo "== 1/5 RetroArch + controller support"
apt-get -y install retroarch unzip curl joystick bluez
usermod -aG video,render,input,audio "$ADMIN"

echo "== 2/5 Emulator cores (NES, SNES, Game Boy/Color, arcade) from the libretro build server"
CORES="$HOMED/.config/retroarch/cores"; install -d -o "$ADMIN" -g "$ADMIN" "$CORES"
for c in nestopia snes9x gambatte fbneo mame2003_plus; do
  if [ ! -f "$CORES/${c}_libretro.so" ]; then
    curl -fsSL "https://buildbot.libretro.com/nightly/linux/aarch64/latest/${c}_libretro.so.zip" -o "/tmp/$c.zip" \
      && unzip -oq "/tmp/$c.zip" -d "$CORES" && rm -f "/tmp/$c.zip" && echo "core $c ok" || echo "core $c FAILED"
  fi
done
chown -R "$ADMIN:$ADMIN" "$HOMED/.config/retroarch"

echo "== 3/5 Game folders (copy your own game files in over Tailscale)"
for d in nes snes gb gbc arcade; do install -d -o "$ADMIN" -g "$ADMIN" "$HOMED/games/$d"; done
CFG="$HOMED/.config/retroarch/retroarch.cfg"
touch "$CFG"; chown "$ADMIN:$ADMIN" "$CFG"
setcfg() { grep -q "^$1 =" "$CFG" && sed -i "s#^$1 = .*#$1 = \"$2\"#" "$CFG" || echo "$1 = \"$2\"" >> "$CFG"; }
setcfg video_driver gl
setcfg video_context_driver kms
setcfg video_fullscreen true
setcfg input_joypad_driver udev
setcfg input_driver udev
setcfg rgui_browser_directory "$HOMED/games"
setcfg libretro_directory "$CORES"
setcfg menu_driver ozone
setcfg input_autodetect_enable true
setcfg pause_nonactive false

echo "== 4/5 Always on the TV: HDMI forced to 1080p (works even if the TV was off at boot)"
CMD=/boot/firmware/cmdline.txt
grep -q 'video=HDMI-A-1' "$CMD" || sed -i '1 s/$/ video=HDMI-A-1:1920x1080@60D/' "$CMD"

echo "== 5/5 Game menu starts at boot on the TV (tty1), restarts if a game crashes"
cat > /etc/systemd/system/retroarch.service <<EOF
[Unit]
Description=RetroArch on the TV (games)
After=systemd-user-sessions.service sound.target
Conflicts=getty@tty1.service
[Service]
User=$ADMIN
PAMName=login
TTYPath=/dev/tty1
StandardInput=tty
SupplementaryGroups=video render input audio
Environment=HOME=$HOMED
ExecStart=/usr/bin/retroarch --fullscreen
Restart=on-failure
RestartSec=3
Nice=5
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable retroarch
echo
echo "DONE. Reboot once (sudo reboot): the game menu then shows on the TV's HDMI input."
echo "Controller: USB just works. Bluetooth: bluetoothctl -> scan on -> pair <MAC> -> trust <MAC> -> connect <MAC>."
button_step
