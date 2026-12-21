"""make_tickets.py - run on the NUC: tickets for the afk-i site sweep (2026-12-09), each with its questions for Jason.
Jason: "Give me numbers and tickets of anything that needs to be changed ... so I can answer them in my tickets and do a
big afk session to fix them". Evidence for every ticket: ~/nuc-homelab/.afk/2026-12-09-i.md.
"""
import sys
sys.path.insert(0, "/home/user/nuc-homelab/bin")
import tickets_lib as tl

EV = "Evidence: ~/nuc-homelab/.afk/2026-12-09-i.md (afk run i, 2026-12-09)."
T = [
 dict(pri="P1", cat="SEC", effort="3h", env="NUC", title="SSO: 8 app addresses still ask their own login or fail after the household sign-in",
      issue="Signed in once as Jason, then opened every app (2026-12-09 22:20). Works: cloud (Login with household), tandoor, media, "
            "n8n, grab, abyss, git, dashboard, drop. Asks again: music (Navidrome login), homebox (email+password form), watch "
            "(Uptime Kuma login), torrent (qBittorrent login). Fails: sandbox 401 Authorization Required, msdee 502 Bad gateway, "
            "studio 503 'Studio is offline for now', collage /manage says 'Sign in and add the first photograph' while signed in. "
            "Related: P1-SEC-app-logins-com-audiobookshelf-check-synology (OIDC per app). " + EV,
      plan="Per app, after the answers: Navidrome ReverseProxyUserHeader=X-Auth-Email + ReverseProxyWhitelist; Homebox OIDC button "
           "check (OIDC set 11-28); Kuma and qBittorrent: no OIDC, so keep forward_auth in front and turn the app login off "
           "(Kuma 'No Auth', qBittorrent bypass for the proxy address); sandbox/msdee/studio/collage: find why, fix or retire. "
           "Re-run C:/tmp/h8/sso_e2e.py (copy in scratchpad afk-i) until every row lands signed in.",
      accept="One household sign-in opens every app address with no second login and no error page.",
      qs=["Navidrome (music.): use the household sign-in header so it never asks? (a) yes, recommended; (b) keep its own login.",
          "Uptime Kuma (watch.) and qBittorrent (torrent.) cannot do OIDC. Turn their own login off behind the household gate? "
          "(a) yes, the gate is the only lock, recommended; (b) keep both logins.",
          "sandbox. answers 401 Authorization Required: what is it for now? (a) retire it; (b) it should open after sign-in, fix it.",
          "msdee. is 502 (app down) and studio. says offline: (a) bring both back; (b) retire msdee; (c) retire studio; (d) leave studio offline.",
          "collage /manage does not see your sign-in and the wall is empty: (a) fix the sign-in; (b) retire collage."]),
 dict(pri="P2", cat="UI", effort="15m", env="NUC", title="Merge afk-i: a real 'Page not found' page and /t/N short ticket links",
      issue="Any wrong address on example.com showed a blank white page (empty 404). /t/1173 gave 404 (only /tickets/t/N "
            "existed). Built on NUC branch afk/2026-12-09-i: 015a487 (web/public/404.html in the landing look + Caddy "
            "handle_errors 404) and 62df26f (/t/N -> /tickets/t/N). Both validated and tested in a throwaway Caddy. " + EV,
      plan="git merge afk/2026-12-09-i on master; edit-in-place rule: copy Caddyfile.nuc content over the live file (same inode), "
           "caddy validate, reload; curl /nope (404 with page), /t/1173 (302), /wall/x (empty 404).",
      accept="Unknown addresses show the page with a 404 status; /t/N opens that ticket after sign-in.",
      qs=["Merge and go live? (a) both, recommended; (b) only the 404 page; (c) only /t/N; (d) neither."]),
 dict(pri="P2", cat="UI", effort="15m", env="PC", title="Documents pages: 'To Do' link goes to the removed /todo (63 pages)",
      issue="All 63 /documents/ pages link 'To Do' -> /todo/, removed 12-07 (404). Fixed on ai-stack branch afk/2026-12-09-i, "
            "5d21f19: scripts/publish_documents.py links /tickets/ 'Tickets'. A --no-upload build had 0 /todo links. " + EV,
      plan="Merge the branch, run scripts/publish_documents.py (uploads to the NUC). It also writes the retired Proton 'Documents' "
           "note: answer the question first.",
      accept="No Documents page links /todo; the crawl finds 0 dead links there.",
      qs=["The publish script also rewrites the Proton Pass note 'Documents' (Proton notes were retired 11-17). (a) remove that step "
          "from the script, then publish, recommended; (b) publish as is."]),
 dict(pri="P2", cat="UI", effort="20m", env="PC", title="Portfolio: dead DJ buttons and a DJ sentence that is no longer true",
      issue="Public /portfolio linked dj. and nights.home.example.net (removed 12-08, DJ project dropped): a recruiter got a "
            "DNS error. Buttons removed on ai-stack branch afk/2026-12-09-i, f2a90e4 (rust/landing/templates/index.html); needs "
            "a landing rebuild to go live. The sentence 'I also stream my own sets from a server I run ...' is now untrue. " + EV,
      plan="Merge, rebuild and redeploy the landing app, screenshot /portfolio at 390 and 1366, crawl its links.",
      accept="/portfolio has 0 dead links and says nothing untrue.",
      qs=["The streaming sentence: (a) delete it; (b) past tense: 'I streamed my own sets ...'; (c) you rewrite it; (d) keep.",
          "Rebuild and redeploy the landing app in the afk session? (a) yes; (b) you do it."]),
 dict(pri="P2", cat="UI", effort="30m", env="NUC", title="/projects/ frozen since 2026-11-17 but says 'Refreshed every 15 minutes'",
      issue="The generator (render_projects_page.py) was turned off 11-17 by design (tickets replaced the Proton notes). The page "
            "still shows the old Current Project note to anyone with the projects grant, with a false refresh line. " + EV,
      plan="Per the answer: Caddy redirect /projects* to /tickets/ (owner) or 404, and drop the projects grant; or a new page from tickets.",
      accept="No page claims a refresh that does not happen.",
      qs=["(a) retire /projects: redirect to /tickets/, recommended; (b) retire to 404; (c) rebuild it from the tickets (what you are working on)."]),
 dict(pri="P3", cat="UI", effort="10m", env="NUC", title="/help/ index says 'Pick a city.' with nothing to pick",
      issue="example.com/help/ is one line, no links. Cities: las-vegas, phoenix, tucson (letters link the city pages directly). " + EV,
      plan="Per the answer: list the three city pages in the help-page style, or leave unlisted.",
      accept="/help/ either lists the cities or is intentionally blank and documented.",
      qs=["(a) list the three cities, recommended; (b) leave it unlisted on purpose (nobody can browse to other cities)."]),
 dict(pri="P2", cat="NET", effort="15m", env="All machines", title="Cloudflare rewrites my pages: analytics beacon fails everywhere, email hiding garbles /code/",
      issue="Cloudflare injects its Web Analytics beacon: blocked on 16/16 pages (CSP or DNS filter), a console error each load. "
            "Email Address Obfuscation shows '[email protected]' in 18 spots of the public code viewer (/code/...people_rs.html). "
            "tour. already sends Cache-Control no-transform to stop this (2026-11-29). " + EV,
      plan="Per the answer: Cloudflare dashboard (Web Analytics auto-install off; Scrape Shield email obfuscation off), or "
           "no-transform on the main site's HTML. Re-run the console sweep (scratchpad afk-i/console_sweep.py).",
      accept="0 Cloudflare beacon errors and 0 '[email protected]' on the site.",
      qs=["(a) you turn both off in the Cloudflare dashboard, recommended (needs your login); (b) Claude adds no-transform to "
          "every HTML page in Caddy; (c) keep the analytics (then allow it in the CSP)."]),
 dict(pri="P2", cat="UI", effort="15m", env="NUC", title="/library: dead 'Robin's Garden' card asks for /garden/photos.json (404) on every visit",
      issue="web/public/library/index.html and index-family.html (round 12 script) fetch /garden/photos.json; /garden/ is not served "
            "on this host, so the card never shows and each visit logs a 404. Old name too (Garden for All). Files are untracked. "
            "Related: P2-BAK-garden-naming-part-2-rename-live (also: rust/landing/templates/garden.html has 6 garden.example.org links). " + EV,
      plan="Back up both files, delete the script block and its .jgarden/.gtab CSS, or point the card at Garden for All; check /library at 390.",
      accept="/library makes no 404 request and shows no retired name.",
      qs=["(a) remove the card, recommended; (b) link Garden for All on GitHub instead."]),
 dict(pri="P3", cat="OPS", effort="10m", env="Pi", title="Uptime Kuma: Tandoor check gets 403 (74 times in 3 days), so it watches nothing",
      issue="Caddy log: Uptime-Kuma/1.23.17 GET tandoor.example.com/api/recipe/ -> 403, 74 hits/72 h. " + EV,
      plan="Point the monitor at a page that answers without sign-in (or check for the sign-in redirect), confirm green, test one outage.",
      accept="The Tandoor monitor is green and goes red when Tandoor is down.",
      qs=["(a) Claude changes the monitor URL in Kuma, recommended; (b) delete the monitor; (c) you do it."]),
 dict(pri="P3", cat="OPS", effort="10m", env="NUC", title="Dead folders in web/public: /todo, /tour, /portfolio-completed answer 404",
      issue="Folders exist in web/public but have no route (404). web/public is served to anyone by the catch-all, so leftovers "
            "there are a risk if a route is added later. " + EV,
      plan="Check each for anything still used, move to ~/archive/<date>/ (no rm), re-run the link crawl.",
      accept="No orphan folders in web/public.",
      qs=["(a) move all three to the archive, recommended; (b) keep some (say which)."]),
 dict(pri="P2", cat="UI", effort="3h", env="NUC", title="Caveman pass on the pages I made: shorter, plainer page text",
      issue="Jason 2026-12-09: 'I wanted to do caveman on the pages I made.' Page copy is long (e.g. /home, /tickets, landing, "
            "/help, /portfolio, /library, notes). Caveman = answer first, short words, no filler, every fact kept.",
      plan="Per page: list every visible sentence, propose the short version beside it (before/after table in a report with "
           "screenshots), Jason approves per page, then edit. Recruiter and Mom pages only with his OK per page.",
      accept="Each chosen page has shorter text with no fact lost; before/after report at /reports.",
      qs=["Which pages? (a) all my pages; (b) only my own tools (/home, /tickets, /reports, notes); (c) list them.",
          "Portfolio (recruiters) and Mom's pages (tour, help): (a) leave as they are, recommended; (b) caveman them too.",
          "How short? (a) plain and short but full sentences, recommended; (b) full caveman fragments."]),
 dict(pri="P2", cat="OPS", effort="2h", env="NUC", title="Stale ticket sweep: 965 open, 421 blocked, 92 still mention zapto/duckdns",
      issue="2026-12-09 count: 965 open tickets (532 Open, 421 Blocked, 11 In Progress); 92 mention the dead zapto/duckdns names, "
            "so many describe a world that no longer exists (e.g. P1-SEC-example-com-step-2-sign-com says the passkey rp id "
            "is zapto 'today'; P1-NET-pis-uptime-kuma-has-shown-website checks zapto).",
      plan="List each candidate with why it looks stale (done by later work, superseded, name gone, no activity 14+ days); "
           "Jason answers per batch: close (with evidence), rewrite for the .com, or keep. Never close without evidence.",
      accept="Every open ticket is still true; closed ones carry the evidence line.",
      qs=["How should stale ones be handled? (a) Claude closes only those proven done by later work and lists the rest for you, "
          "recommended; (b) list all for you first; (c) close anything with no activity for 30 days."]),
]

for t in T:
    qs = t.pop("qs")
    name = tl.new(t["pri"], t["cat"], t["title"], env=t["env"], issue=t["issue"], acceptance=t["accept"], plan=t["plan"],
                  effort=t["effort"])
    with tl.locked():
        r = tl.read(name)
        lines = r["text"].split("\n")
        i = next(k for k, l in enumerate(lines) if l.startswith("- **Verification Checklist:**"))
        block = ["- **Questions for Jason:**"] + [x for q in qs for x in (f"  - Q: {q}", "    A: (not answered)")]
        lines[i:i] = block
        tl.write(r["path"], "\n".join(lines))
    tl.build_index()
    print(tl.read(name)["fields"].get("ID"), name, f"({len(qs)} questions)")
