"""claims_test.py (12-22): the truth check must refuse every made-up claim and pass every true one."""
import json, sys
sys.argv = ["x"]
import packs
L = json.load(open("data/library.json", encoding="utf-8")); L["all"] = {b["id"]: b for x in L["jobs"] + L["projects"] for b in x["bullets"]}
have = {k for b in L["all"].values() for k in b["k"]} | {"Security+", "A+"}; J = "SOC job using Splunk, SentinelOne and FortiGate"
BAD = ["I deploy servers on AWS EC2 every day.", "I used Azure in a lab.", "I manage cloud systems.", "I have 7 years of experience.", "I have five years of support work.", "With 3+ years in IT, I", "several years of help desk", "I am skilled in Splunk.", "I hold a CCNA.", "I used SentinelOne daily.", "I have an active clearance.",
       "The team closed 1,000+ requests, 40% faster.", "Cut costs by 25%.", "Managed 500 users.", "I manage FortiGate firewalls.", "He is a veteran.", "Master's degree in Cybersecurity", "I administer Azure and AWS.", "Kubernetes clusters", "My disability", "I hold CySA+.", "over a decade of years in tech"]
OK = ["I launched Ubuntu Linux servers on AWS EC2 in a college cloud lab.", "I hold Security+ and ran a help desk for 5,000+ users.", "The team closed 1,000+ requests a year, 15% ahead of service targets.", "I built same-day guest Wi-Fi with QR codes and NFC tags.", "I run logs through Loki and Grafana and trace outages to root cause.",
      "He ran Crestron and Extron for 80+ events a year.", "B.S. in Cybersecurity, May 2024, and a 4.0 GPA in graduate courses.", "I check SPF, DKIM and DMARC.", "I can start a conversation any time."]
f = 0
for t in BAD:
    r = packs.claims_ok(t, L, J, have); f += not r; print("PASS" if r else "FAIL (let through)", "|", t, "->", r)
for t in OK:
    r = packs.claims_ok(t, L, J, have); f += bool(r); print("PASS" if not r else "FAIL (true claim refused)", "|", t, "->", r)
print("failures", f); sys.exit(bool(f))
