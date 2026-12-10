# close_pc_ports.ps1 - 2026-11-28 (Jason: "close unused ports, I'll open them when needed").
# Run as admin on the PC. Changes only Windows Firewall rules (no services stopped); each line says how to undo.
# Already closed without admin: Caddy's 9443-9445 (docker-compose.web.yml).
# Left open on purpose: 22 (SSH, LAN + Tailscale), 80/443 (Caddy, the NUC proxies to them),
#   445 via "Abyss Find: SMB from the NUC (Tailscale only)", 9182 (windows_exporter, the NUC scrapes it), 8033 (metrics, the NUC posts to it).

# 1) Network Discovery (WSD, port 5357): lets other PCs "see" this one in Explorer. Undo: Enable-NetFirewallRule -Name NETDIS-WSDEVNT-In-TCP-Active
Disable-NetFirewallRule -Name 'NETDIS-WSDEVNT-In-TCP-Active'

# 2) General file sharing (SMB 445) for any LAN or public network. The NUC keeps its own Tailscale-only rule.
#    Undo: Enable-NetFirewallRule -Name '{36049009-7F1F-4AAE-9B7A-8257976196C7}'
Disable-NetFirewallRule -Name '{36049009-7F1F-4AAE-9B7A-8257976196C7}'

Get-NetFirewallRule -Name 'NETDIS-WSDEVNT-In-TCP-Active','{36049009-7F1F-4AAE-9B7A-8257976196C7}' | Select-Object DisplayName, Enabled
