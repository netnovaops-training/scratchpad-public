#!/usr/bin/env python3
"""lockproxy.py - one-at-a-time gate in front of the memory MCP server so Claude Code and Hermes can share one file.

T1150 (2026-11-30). Problem: @modelcontextprotocol/server-memory reads the whole memory.jsonl, changes it in memory
and writes the whole file back on every call. Two clients (Claude Code, Hermes) each run their own server process,
so two writes in the same moment lose one of them (last write wins).
Fix: this proxy sits between the client (stdin/stdout) and its own node server. For every request with an id it
takes an exclusive flock on memory.lock, forwards the request, waits for that id's reply, then releases. All clients
on the NUC use the same lock file, so every read-change-write runs alone. Each call takes milliseconds, so nobody
waits long, and Hermes can work any time Claude is idle (or even at the same time).
Notifications (no id) pass straight through. If a reply never comes in 60 s the lock is released anyway.
Usage: lockproxy.py LOCKFILE -- node /path/to/server-memory/dist/index.js
OUTCOME 2026-11-30: NOT USED. server-memory 2.1.1 already locks each write itself (withFileLock) and the raw
server kept 100/100 parallel writes in race_test.py. Removed from the NUC; kept here only as a record.
"""
import fcntl
import json
import subprocess
import sys
import threading

WAIT = 60


def main():
    sep = sys.argv.index("--")
    lock_path, cmd = sys.argv[1], sys.argv[sep + 1:]
    child = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)
    waiting = {"id": None}
    done = threading.Event()
    out_lock = threading.Lock()

    def pump():
        """Copy every line the server prints to our stdout; signal when the awaited reply arrives."""
        for line in child.stdout:
            with out_lock:
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
            try:
                msg = json.loads(line)
            except ValueError:
                continue
            if isinstance(msg, dict) and "id" in msg and msg.get("id") == waiting["id"] and "method" not in msg:
                done.set()
        done.set()  # server exited: never leave a caller waiting

    threading.Thread(target=pump, daemon=True).start()
    with open(lock_path, "a") as lf:
        for line in sys.stdin.buffer:
            try:
                msg = json.loads(line)
            except ValueError:
                msg = None
            is_request = isinstance(msg, dict) and "id" in msg and "method" in msg
            if not is_request:
                child.stdin.write(line)
                child.stdin.flush()
                continue
            fcntl.flock(lf, fcntl.LOCK_EX)
            try:
                done.clear()
                waiting["id"] = msg["id"]
                child.stdin.write(line)
                child.stdin.flush()
                done.wait(WAIT)
            finally:
                waiting["id"] = None
                fcntl.flock(lf, fcntl.LOCK_UN)
    child.stdin.close()
    child.wait(timeout=10)


if __name__ == "__main__":
    main()
