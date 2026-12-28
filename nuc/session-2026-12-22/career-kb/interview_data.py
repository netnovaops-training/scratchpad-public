"""interview_data.py (12-22, P1-OPS-interview-practice-work-timeline): what the practice set is made from.
Questions: common ones seen on the linked pages (read 2026-12-22), reworded. Each row: kind, question, what they check, good points to know, proof line ids, source.
Stories and milestones: only things a dated commit note says. No addresses, host names or people."""
S = {"coursera": "https://www.coursera.org/articles/it-support-interview-questions", "fortra": "https://www.fortra.com/blog/favorite-soc-analyst-interview-questions",
     "lf": "https://www.linuxfoundation.org/blog/blog/10-job-interview-questions-for-linux-system-administrators", "ig": "https://insightglobal.com/blog/av-technician-interview-questions/",
     "child": "https://resources.workable.com/child-care-teacher-interview-questions", "bus": "https://resources.workable.com/school-bus-driver-interview-questions/",
     "wh": "https://resources.workable.com/warehouse-supervisor-interview-questions", "cook": "https://resources.workable.com/prep-cook-interview-questions",
     "med": "https://climbtheladder.com/medical-records-clerk-interview-questions/"}
Q = {
 "jason": {
  "Any job": [
   ("soft", "Why did you choose IT, and why this job?", "Motivation, and that you read the posting", "Name one thing from the posting you already do.", "S1 T2", "coursera"),
   ("soft", "Tell me about a time you led something.", "Leadership without the title", "Say what you asked others to do and what changed.", "S6 B1 S4", "coursera"),
   ("soft", "Tell me about a problem you could not fix at first.", "Honesty, and what you learned", "Pick a real one. End with what you do differently now.", "story:backup-warning L5", "coursera"),
   ("soft", "Two or more people need you right now. What do you do?", "Calm, fair priorities", "Who is stopped from working? Tell everyone when you will get to them.", "S1 D2", "ig"),
   ("soft", "Explain a technical problem to someone who is not technical.", "Plain words, patience", "Say what it means for them first, the cause second.", "S8 S3", "ig"),
   ("soft", "How do you keep learning?", "Steady learning habits", "Name your certificates and one thing you built this month.", "L7 L6", "coursera"),
   ("soft", "How do you handle an unhappy customer?", "Listening before fixing", "Let them finish, repeat it back, say the next step and the time.", "B3 T2", "ig"),
  ],
  "Help desk": [
   ("hard", "How do you troubleshoot a problem, step by step?", "A method you can repeat", "Ask what changed. Reproduce it. Test the simplest cause first. Change one thing at a time. Confirm with the user. Write it down.", "S1 S3 D2", "coursera"),
   ("hard", "What is an IP address?", "Explaining a basic simply", "The number a device uses on a network so traffic can find it. DHCP usually hands it out. DNS turns names into it.", "S7 story:address", "coursera"),
   ("hard", "How do you move a file from the command line?", "Hands-on comfort", "Linux: mv old new. Windows: move old new, or Move-Item in PowerShell.", "L1 L10", "coursera"),
   ("hard", "Which operating systems have you supported?", "Range", "Windows, Linux, Apple and mobile. Give one real task for each.", "S3 L1", "coursera"),
  ],
  "Cybersecurity": [
   ("hard", "Many alerts come in at once. How do you decide what goes first?", "Judging risk", "What is affected, how bad, is it still happening. Then contain, then dig.", "L4 L6", "fortra"),
   ("hard", "Walk me through how you respond to an incident.", "The order of steps", "Prepare, detect and analyze, contain, remove, recover, then write the lessons learned.", "L5 L4", "fortra"),
   ("hard", "What is the difference between a vulnerability and an exploit?", "Exact words", "A vulnerability is the weakness. An exploit is the method that uses it.", "L6", "fortra"),
   ("hard", "How do you handle a false positive?", "Careful tuning", "Prove it is false, record why, then tune the rule narrowly so real ones still show.", "L7 L4", "fortra"),
   ("soft", "How do you explain an incident to a manager?", "Clear reporting", "What happened, who is affected, what is done, what you need, when the next update is.", "S9 L5", "fortra"),
   ("hard", "How do you help keep a network secure?", "Basics done well", "Updates, least access, MFA, closed ports, backups, logs, and training people about phishing.", "L3 L8 L11 S9", "coursera"),
  ],
  "Systems and servers": [
   ("hard", "A server drops off the network and comes back by itself. How do you find out why?", "Debugging in order", "Match the times in the logs. Check link and cable, address conflicts and DHCP, power saving, load and memory. Change one thing and watch.", "story:address story:monitor L4", "lf"),
   ("hard", "How does TLS work, in short?", "Depth on security", "The server proves who it is with a certificate. Both sides agree on a shared key. Then everything is encrypted with it.", "L3", "lf"),
   ("soft", "Tell me about something that went wrong and what you did about it.", "Owning a problem", "Use one story below: what broke, how you knew, what you changed, what the numbers were after.", "story:disk story:monitor", "lf"),
   ("hard", "How do you know a backup is good?", "Proof, not hope", "You restore it. A finished job only proves it ran.", "L10 story:backup-warning", "lf"),
  ],
  "AV and field work": [
   ("hard", "Which AV gear have you used, and where?", "Real hands-on time", "Name the brand, the room and the event.", "S5 D1", "ig"),
   ("hard", "The setup fails right before an event. What do you do?", "A backup plan", "Swap to the known-good spare first, find the cause after. Tell the host what to expect.", "S5 S6 D2", "ig"),
   ("hard", "How do you make sure everything works before people arrive?", "A checklist habit", "Test the full path early: picture, sound, microphone, call, recording.", "S6 S5", "ig"),
  ]},
 "mom": {
  "Any job": [
   ("soft", "What interests you about working here?", "That you looked them up", "Name one thing they do and tie it to your own work.", "M1 M18", "wh"),
   ("soft", "Tell me about an unexpected problem you solved.", "Calm problem solving", "What happened, what you did, how it ended.", "M8 M11 M13", "wh"),
   ("soft", "Do you like working alone or with a team?", "Fit", "You have done both. Give one example of each.", "M1 M8", "cook"),
   ("soft", "How do you handle an upset customer or patient?", "Kindness under pressure", "Listen, stay calm, say what you can do next.", "M13 M4", "med"),
   ("soft", "How do you make sure you are on time?", "Reliability", "Say how you plan the route and the morning.", "M5 M10", "cook"),
  ],
  "Leading a team": [
   ("hard", "How many people did you supervise, and what did they do?", "Size of the job", "Have the number ready. It is not in your papers, so only you know it.", "M1 M18", "wh"),
   ("soft", "How do you give someone feedback they may not like?", "Respect and coaching", "In private, about the work, with one clear next step.", "M2 M15", "wh"),
   ("soft", "Someone refuses a task. What do you do?", "Fair authority", "Ask why first. It may be safety or training. Then be clear about what is needed.", "M18 M2", "wh"),
   ("hard", "How do you keep inventory counts right?", "Accuracy", "Count, compare with the record, fix the difference the same day, write it down.", "M3 M6 M16", "wh"),
  ],
  "Childcare": [
   ("soft", "What do you like most about working with children?", "Real care", "One true moment says more than a list.", "", "child"),
   ("hard", "Two children start hitting. What do you do?", "Safety first", "Separate them calmly, check for injuries, comfort both, tell the lead and the parents, write it up.", "M15", "child"),
   ("hard", "How is a day with a baby different from a day with a toddler?", "Knowing the ages", "Babies: feeding, diapers, sleep on their own schedule. Toddlers: routine, play, language, potty training.", "", "child"),
   ("soft", "Tell me about a time a parent was unhappy.", "Working with families", "Listen, thank them, say what will change, follow up.", "", "child"),
  ],
  "Driving": [
   ("hard", "Are you licensed for this vehicle?", "License and endorsements", "Say your license class and endorsements exactly as printed on your card today.", "M9", "bus"),
   ("hard", "How do you keep riders safe getting on and off?", "Safety steps", "Full stop, brake set, mirrors checked, nobody moves until it is safe, wait until they are clear.", "M9", "bus"),
   ("soft", "A rider is acting out. What do you do?", "Calm control", "Keep driving safely, use a calm voice, stop somewhere safe if needed, call dispatch, report it.", "M9 M18", "bus"),
   ("hard", "What do you check before you drive?", "A real inspection habit", "Tires, lights, brakes, mirrors, doors and exits, leaks, safety gear. Write it down.", "M9 M12", "bus"),
  ],
  "Office and medical office": [
   ("hard", "What does HIPAA mean for you at work?", "Privacy", "Only look at what the job needs. Share only with people allowed to have it. Lock the screen. Report mistakes.", "M11 M12", "med"),
   ("hard", "You find a mistake in a patient's file. What do you do?", "Care with records", "Do not erase it. Tell the right person and correct it the way the office requires, with a date and your name.", "M3", "med"),
   ("hard", "Which computer programs have you used?", "Real skills", "Only name what you can sit down and use today.", "M10 M3", "med"),
  ],
  "Kitchen": [
   ("hard", "In what order do you store food in the refrigerator?", "Food safety", "Ready-to-eat on top. Then whole fish, whole beef and pork, ground meat, and poultry on the bottom.", "M14 M6", "cook"),
   ("soft", "It gets busy and nobody is helping. What do you do?", "Staying steady", "Do the most urgent order first, ask for help out loud, clean as you go.", "M14 M17", "cook"),
   ("soft", "Tell me about a mistake you made and what you learned.", "Honesty", "Pick a small real one and how you prevent it now.", "", "cook"),
  ]}}
STORIES = {
 "address": ("One changed address took down 17 checks", "September 13, 2026", "Every public website I run looked down at once. 17 checks were failing with the same vague connection error.",
   "One check named the real cause and the other 16 only showed the symptom. A computer had moved to a new network address, and everything still pointed at the old one.",
   "The address was corrected everywhere it was used, the relay restarted, and the sites tested again. All tested sites answered.", "ecb19d4"),
 "monitor": ("The monitoring said green while services were dead", "September 14, 2026", "After a power cut every machine answered, so the monitoring looked healthy. One service had really been down for 15 hours and another for five.",
   "Checks were added for the services themselves, not only the machines, and each check was picked by measuring it. A start-up script now waits for the network drives.",
   "The start-order problem was fixed on both machines, and a dead service now shows as down.", "e11f105"),
 "disk": ("A backup that nearly filled the disk", "September 14, 2026", "One nightly backup jumped from 5.8 GB to 428 GB. Free space fell from 534 GB to 102 GB, and the next night would have run out.",
   "The backup was copying network drives that already lived somewhere else. It now skips network drives by their type, not their name.",
   "Free space went back to 524 GB.", "41c7770"),
 "backup-warning": ("The warning everyone had stopped reading", "September 7, 2026", "The backup showed the same warning for at least nine nights, so it was ignored. Under it, one database had never been backed up at all.",
   "The tool name and the setting it used were both wrong. Both were fixed, and an empty backup no longer counts as a success.",
   "The database is now in the nightly backup, and a warning means something again.", "2317fbdd"),
}
HOME = [
 ("2026-08-28", "Put the home lab under version control and moved the first app to single sign-on.", "git 9cf88d3"),
 ("2026-09-07", "Moved central logging to the always-on server and fixed three faults in the nightly backup.", "git 2317fbdd"),
 ("2026-09-12", "Added metrics (Prometheus) to the existing Grafana dashboards.", "git 4b62f3c"),
 ("2026-09-13", "Traced a full outage of 17 checks to one changed address and fixed it.", "git ecb19d4"),
 ("2026-09-14", "Added checks for services, not only machines, and stopped a backup from filling the disk.", "git e11f105, 41c7770"),
 ("2026-10-06", "Switched the garden website to its new version, written in Rust.", "git a4543ed6"),
 ("2026-10-14", "Published Garden for All on GitHub. Moved 52 sign-in checks to one account list.", "GitHub release; git 1d8094f"),
 ("2026-10-23", "Started Sprout Pals, a phone game. The iPhone version followed the next day.", "GitHub sprout-pals"),
 ("2026-10-25", "Set automatic code and security checks to run on every change in the public projects.", "GitHub Actions"),
 ("2026-10-27", "Added passkey sign-in, with 122 tests passing.", "git ce5360a"),
 ("2026-11-28", "Moved the public websites behind a Cloudflare Tunnel on their own .com name.", "work log 2026-11-28"),
 ("2026-12-04", "Passed a backup restore drill.", "git 6b45c19f"),
 ("2026-12-17", "Released version 0.17 of Sprout Pals for iPhone, the latest of its releases.", "GitHub release"),
 ("2026-12-22", "Built an isolated mailbox reader that checks senders and scans every attachment twice.", "work log 2026-12-22"),
]
SCHOOL = {"jason": [("2011-12", "Computer Programming Specialist certificate, High Honors, Northwest Florida State College", "transcript"), ("2017-05", "Digital Forensics certificate, Northwest Florida State College", "transcript"),
   ("2023-08", "Help Desk Support, IT Support Specialist and Computer Information Data Specialist certificates, Northwest Florida State College", "transcript"), ("2023-12", "A.S. Computer Information Technology, Northwest Florida State College", "transcript"),
   ("2024-05", "B.S. Cybersecurity and Cyber Forensics certificate, The College of Saint Rose, Dean's List", "transcript")],
  "mom": [("2014", "Medical Administrative Technology training, CHOICE Technical Center", "career library"), ("2018", "Associate degree, General Science, Solano Community College", "career library"),
   ("2024", "Medical Billing and Coding certificate, SUNY Hometown County Community College", "career library")]}
