#!/usr/bin/env python3
"""make_dashboard.py - write the "PC noise: fans and drives" Grafana dashboard (T0759, 2026-11-22).

    python3 make_dashboard.py OUT.json

Provisioned from ~/nuc-homelab/logging/dashboards/ (read-only in the browser; Grafana re-reads the folder every
30 s). Panels use a data-source variable, because the provisioned Prometheus data source has no fixed uid.
Metrics: pc_health_value (pc_health_log.ps1: GPU + fan RPM once LibreHardwareMonitor's web server is on),
pc_drive_value (pc_drive_health.ps1: SMART counters once pc_drive_admin_setup.ps1 has run), windows_physical_disk_*
(windows_exporter). Instance: the PC's exporter 192.168.1.100:9182.
Variables: PC (the instance label), DS (the data-source reference), panels (the panel list).
"""
import json
import sys

PC = "192.168.1.100:9182"
DS = {"type": "prometheus", "uid": "${ds}"}


def ts(pid, title, desc, exprs, unit, y, x=0, w=24, h=8, draw="line"):
    """One time-series panel."""
    return {"id": pid, "type": "timeseries", "title": title, "description": desc, "datasource": DS,
            "gridPos": {"x": x, "y": y, "w": w, "h": h},
            "fieldConfig": {"defaults": {"unit": unit, "custom": {"drawStyle": draw, "lineWidth": 1,
                                                                   "fillOpacity": 30 if draw == "bars" else 0}},
                            "overrides": []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
            "targets": [{"refId": chr(65 + i), "expr": e, "legendFormat": lf, "datasource": DS}
                        for i, (e, lf) in enumerate(exprs)]}


panels = [
    ts(1, "Head parks per 15 min, per drive",
       "Each time a hard drive parks its heads, its Load/Unload counter goes up by 1. Steady small bars every "
       "10-15 minutes on the Seagate drives = the click. Empty until pc_drive_admin_setup.ps1 has run (as admin).",
       [(f'increase(pc_drive_value{{instance="{PC}",counter="load_unload_cycles"}}[15m])', "{{model}} (disk {{disk}})")],
       "short", 0, draw="bars"),
    ts(2, "Drive temperature",
       "From each drive's SMART data (pc_drive_health.ps1, every 5 minutes).",
       [(f'pc_drive_value{{instance="{PC}",counter="temp_c"}}', "{{model}} (disk {{disk}})")], "celsius", 8, w=12),
    ts(3, "Fan speeds",
       "Every fan LibreHardwareMonitor sees (pc_health_log.ps1, every minute). Empty until LibreHardwareMonitor > "
       "Options > Remote Web Server > Run.",
       [(f'pc_health_value{{instance="{PC}",sensor=~"fan_.*"}}', "{{sensor}}")], "rpm", 8, x=12, w=12),
    ts(4, "GPU fan, temperature, power",
       "nvidia-smi through pc_health_log.ps1 (works today).",
       [(f'pc_health_value{{instance="{PC}",sensor="gpu_fan_pct"}}', "GPU fan %"),
        (f'pc_health_value{{instance="{PC}",sensor="gpu_temp_c"}}', "GPU temp C"),
        (f'pc_health_value{{instance="{PC}",sensor="gpu_power_w"}}', "GPU power W")], "short", 16, w=12),
    ts(5, "Disk activity (reads + writes per second)",
       "windows_exporter. Lines up a click with reading or writing: a click with no activity points at head "
       "parking or a fan, not the data.",
       [(f'rate(windows_physical_disk_reads_total{{instance="{PC}"}}[2m]) + '
         f'rate(windows_physical_disk_writes_total{{instance="{PC}"}}[2m])', "disk {{disk}}")], "iops", 16, x=12, w=12),
    # 2026-11-23 evening (Jason: "the noise is really bad when something spins up"): pc_noise_logger.ps1 samples every
    # 5 s as SYSTEM, so motherboard fans show too. Found the same evening: Ollama swapped phi4 <-> gemma4 ~64 times an
    # hour (two plant jobs at once), each swap taking the GPU from idle to full load = a fan ramp every minute.
    ts(6, "Every fan (5 s, noise logger)",
       "pc_noise_logger.ps1 through LibreHardwareMonitorLib. Empty until pc_noise_logger_setup.ps1 has run as admin "
       "(the GPU fans show without it). A fan line jumping together with GPU or CPU load below = the spin-up noise.",
       [(f'pc_noise_fan_rpm{{instance="{PC}"}}', "{{fan}}")], "rpm", 24),
    ts(7, "CPU and GPU load (5 s)",
       "Load in percent. Square waves here, about a minute apart, were the model swaps on 11-23.",
       [(f'pc_noise_load_pct{{instance="{PC}"}}', "{{part}} load %")], "percent", 32, w=12),
    ts(8, "CPU and GPU temperature (5 s)",
       "Fans follow temperature: a fast rise here comes just before a fan ramps up.",
       [(f'pc_noise_temp_c{{instance="{PC}"}}', "{{part}}")], "celsius", 32, x=12, w=12),
    ts(9, "Hard drive transfers, G: and M: (5 s)",
       "Any bar here while you hear a click names the drive; the noise CSV (D:\\pc-health\\noise-*.csv) has the "
       "processes doing I/O at that moment (io_top column).",
       [(f'pc_noise_disk_tps{{instance="{PC}"}}', "{{disk}}:")], "iops", 40, draw="bars"),
]
dash = {
    "uid": "pc-noise", "title": "PC noise: fans and drives", "tags": ["pc", "T0759"], "timezone": "browser",
    "schemaVersion": 39, "version": 1, "editable": False, "refresh": "1m",
    "time": {"from": "now-24h", "to": "now"},
    "templating": {"list": [{"name": "ds", "label": "Prometheus", "type": "datasource", "query": "prometheus",
                             "current": {"text": "Prometheus", "value": "Prometheus"}, "hide": 0}]},
    "panels": panels,
}
with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as fh:
    json.dump(dash, fh, indent=1)
print("wrote", sys.argv[1], "with", len(panels), "panels")
