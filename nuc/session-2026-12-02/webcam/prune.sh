#!/bin/sh
# Runs after each motion event: keep 30 days of clips, drop emptied month folders.
find /clips/Webcam -type f -mtime +30 -delete
find /clips/Webcam -mindepth 1 -type d -empty -delete
