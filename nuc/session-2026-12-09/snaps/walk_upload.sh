#!/bin/bash
# Part 14 (12-09): the 7 aimed pictures checked dry first (sheet.png, sheet2.png), now uploaded to their tickets.
PY=C:/Users/USER/.venvs/cardart/Scripts/python.exe; T=D:/scratchpad/tools/ticket_shot.py
shot(){ "$PY" "$T" "$@" 2>&1 | tail -1 | sed "s|^|$1: |"; }
shot 985  https://example.com/home/ "Today, signed in: /home app cards in the space theme (the tile redesign)" --sel "#apps-sec"
shot 986  https://example.com/home/ "Today, signed in: /home top with the eclipse scene over the city line"
shot 1049 https://example.com/home/ "Today, signed in: each /home card's health light with its status text (Online, ms, Calm)" --sel "#apps-sec"
shot 999  https://example.com/library/lend/review "Today, signed in: the library review desk at phone width"
shot 1150 "https://example.com/tickets/#t/1092" "Today, signed in: a ticket's Pictures tab with its start and close pictures (No. 1092)" --click "#tab-s" --sel "#tp-s"
shot 1099 "https://example.com/tickets/#t/1099" "Today, signed in: this ticket in the v2 layout (trophy, parts done, Ask Hermes, Resolved)"
shot 47   https://abyss.example.com/ "Today, signed in as the owner: Abyss albums with the owner PIN option"
