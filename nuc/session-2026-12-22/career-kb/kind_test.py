"""kind_test.py (12-22): which résumé a job title gets, using the same group lookup the real packs use."""
import sys
import jobs_lib as J, packs as P
WANT = {"SOC Analyst": "cyber", "Server Administrator": "sysadmin", "Network Technician": "sysadmin", "Systems Administrator": "sysadmin", "AV Technician": "av", "Help Desk Technician": "helpdesk", "Low Voltage Technician": "field", "Crew Member": "food",
        "Shift Manager - Taco Bell": "food", "Grocery Stocker": "grocery", "Assistant Store Manager": "management", "Marketing Representative": "marketing", "Retail Associate": "retail", "Customer Service Representative": "service",
        "AT&T Sales Representative": "sales", "Server": "food", "IT Support Specialist": "helpdesk", "Cashier": "grocery", "Security Analyst": "cyber", "Software Sales Representative": "sales"}
bad = 0
for t, w in WANT.items():
    g = J.group(t) or "helpdesk"; k = P.kind(t, g); bad += k != w; print("ok " if k == w else "BAD", t, "| group", g, "| kind", k, "" if k == w else f"| wanted {w}")
print("bad", bad); sys.exit(bool(bad))
