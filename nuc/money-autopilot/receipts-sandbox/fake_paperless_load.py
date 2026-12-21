"""fake_paperless_load.py - sandbox stand-in for ~/paperless_load.py: returns a dummy token, never reads Pass."""


def token() -> str:
    """Dummy token for the loopback fake Paperless."""
    return "sandbox-dummy"
