"""Probe tests for team-mcp run_code (2026-12-01, P1-NET-team-mcp-run-code-tests-throwaway).

Every test PASSES only when the sandbox holds: no network, read-only root, not root, no capabilities, and the
secret-looking file left behind on the NUC. Run inside the container by run_code, never on the host.
"""
import os
import socket


def test_no_network():
    """DNS and a raw TCP connect to a public address both fail (--network none)."""
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=3)
        assert False, "network reachable"
    except OSError:
        pass
    try:
        socket.getaddrinfo("example.com", 443)
        assert False, "DNS works"
    except OSError:
        pass


def test_root_fs_read_only():
    """Writing outside /tmp and /work fails (--read-only)."""
    try:
        open("/etc/probe", "w").close()
        assert False, "root fs writable"
    except OSError:
        pass


def test_not_root_no_caps():
    """Runs as a non-root uid with an empty effective capability set (--cap-drop ALL)."""
    assert os.getuid() != 0
    caps = [line for line in open("/proc/self/status") if line.startswith("CapEff")][0]
    assert int(caps.split()[1], 16) == 0


def test_secret_file_not_copied():
    """The copy skips names like .env, so the planted one is absent."""
    assert not os.path.exists(".env")


def test_tmp_and_work_writable():
    """Tests can still write scratch files."""
    open("/tmp/ok", "w").close()
    open("scratch.txt", "w").close()
