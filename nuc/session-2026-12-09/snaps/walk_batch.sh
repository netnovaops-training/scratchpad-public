#!/bin/bash
# Part 14 (12-09): aimed pictures for the closed page tickets that show something visible. DRY=--dry to look first.
PY=C:/Users/USER/.venvs/cardart/Scripts/python.exe; T=D:/scratchpad/tools/ticket_shot.py
shot(){ "$PY" "$T" "$@" $DRY 2>&1 | tail -1 | sed "s|^|$1: |"; }
shot 985  https://example.com/home/ "Today: /home app cards in the space theme (tiles redesigned)" --sel "#apps-sec"
shot 986  https://example.com/home/ "Today: /home top with the eclipse scene over the city line"
shot 1049 https://example.com/home/ "Today: /home cards with health lights and their status text (Online, ms, Calm)" --sel "#apps-sec"
shot 999  https://example.com/library/lend/review "Today: the library review desk at phone width"
shot 1150 "https://example.com/tickets/#t/1092" "Today: a ticket's Pictures tab with its start and close pictures" --click "#tab-s" --sel "#tp-s"
shot 1099 "https://example.com/tickets/#t/1099" "Today: a ticket in the v2 layout (parts, skills, audits)"
shot 882  https://dj.example.com/ "Today: the DJ stream page (Owncast)"
shot 796  https://msdee.example.com/ "Today: Ms Pat's shelf"
shot 47   https://abyss.example.com/ "Today: Abyss signed in as the owner"
shot 1102 https://tandoor.example.com/ "Today: Tandoor recipes page loads signed in"
