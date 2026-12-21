#!/bin/bash
PY=C:/Users/USER/.venvs/cardart/Scripts/python.exe; T=D:/scratchpad/tools/ticket_shot.py
shot(){ "$PY" "$T" "$@" $DRY 2>&1 | tail -1 | sed "s|^|$1: |"; }
shot 1150 "https://example.com/tickets/#t/1092" "Today: a ticket's Pictures tab with its start and close pictures" --click "#tab-s" --sel "#tp-s"
shot 985  https://example.com/home/ "Today: /home app cards in the space theme (tiles redesigned)" --sel "#apps-sec"
shot 47   https://abyss.example.com/ "Today: Abyss signed in as the owner"
