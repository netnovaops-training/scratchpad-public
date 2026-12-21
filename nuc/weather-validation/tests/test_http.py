import json

import pytest

from http_client import Client, HttpError


def make(responses, **kw):
    """Client whose transport replays `responses` (tuples or exceptions); returns (client, sleeps, seen)."""
    sleeps, seen, it = [], [], iter(responses)

    def transport(url, headers, timeout):
        seen.append((url, headers))
        r = next(it)
        if isinstance(r, Exception):
            raise r
        return r

    c = Client("(test, me)", transport=transport, sleep=sleeps.append, rand=lambda: 0.5,
               clock=lambda: 1000.0 + len(seen) * 0.0, **{"min_interval": 0, **kw})
    return c, sleeps, seen


def ok(obj):
    return 200, {}, json.dumps(obj).encode()


def test_success_sends_user_agent_and_accept():
    c, _, seen = make([ok({"a": 1})])
    assert c.get_json("https://x.test/a", accept="application/geo+json") == {"a": 1}
    assert seen[0][1]["User-Agent"] == "(test, me)" and seen[0][1]["Accept"] == "application/geo+json"


def test_retries_503_then_succeeds_with_growing_backoff():
    c, sleeps, seen = make([(503, {}, b""), (503, {}, b""), ok([1])], backoff_base=2)
    assert c.get_json("https://x.test/a") == [1]
    assert len(seen) == 3 and sleeps == [2.0, 4.0]          # base*2**n, jitter fixed at 1.0


def test_retry_after_is_honoured_but_capped():
    c, sleeps, _ = make([(429, {"Retry-After": "30"}, b""), ok({})], backoff_max=120)
    c.get_json("https://x.test/a")
    assert sleeps == [30.0]
    c, sleeps, _ = make([(429, {"retry-after": "9999"}, b""), ok({})], backoff_max=120)
    c.get_json("https://x.test/a")
    assert sleeps == [120.0]


def test_gives_up_after_max_retries_with_the_last_status():
    c, sleeps, seen = make([(503, {}, b"")] * 3, max_retries=2)
    with pytest.raises(HttpError) as e:
        c.get_json("https://x.test/a")
    assert e.value.kind == "http_503" and len(seen) == 3 and len(sleeps) == 2


def test_404_is_permanent_no_retry():
    c, sleeps, seen = make([(404, {}, b"")])
    with pytest.raises(HttpError) as e:
        c.get_json("https://x.test/a")
    assert e.value.kind == "http_404" and len(seen) == 1 and sleeps == []


def test_timeout_and_network_errors_are_retried():
    c, _, seen = make([TimeoutError(), OSError("down"), ok({"ok": True})])
    assert c.get_json("https://x.test/a") == {"ok": True} and len(seen) == 3
    c, _, _ = make([OSError("down")] * 2, max_retries=1)
    with pytest.raises(HttpError) as e:
        c.get_json("https://x.test/a")
    assert e.value.kind == "network"
    c, _, _ = make([TimeoutError()] * 2, max_retries=1)
    with pytest.raises(HttpError) as e:
        c.get_json("https://x.test/a")
    assert e.value.kind == "timeout"


def test_truncated_json_is_retried_then_reported():
    c, _, seen = make([(200, {}, b'{"a": '), ok({"a": 2})])
    assert c.get_json("https://x.test/a") == {"a": 2} and len(seen) == 2
    c, _, _ = make([(200, {}, b'{"a": ')] * 2, max_retries=1)
    with pytest.raises(HttpError) as e:
        c.get_json("https://x.test/a")
    assert e.value.kind == "bad_json"


def test_empty_body_only_allowed_when_asked():
    c, _, _ = make([(200, {}, b"")])
    assert c.get_json("https://x.test/a", allow_empty=True) == []
    c, _, _ = make([(200, {}, b"")] * 2, max_retries=1)
    with pytest.raises(HttpError):
        c.get_json("https://x.test/a")


def test_plain_http_is_refused():
    c, _, seen = make([])
    with pytest.raises(HttpError) as e:
        c.get_json("http://x.test/a")
    assert e.value.kind == "not_https" and seen == []


def test_requests_are_spaced():
    sleeps, t = [], [0.0]
    c = Client("(t, m)", min_interval=2.0, sleep=lambda s: (sleeps.append(s), t.__setitem__(0, t[0] + s)),
               clock=lambda: t[0], transport=lambda u, h, to: (200, {}, b"{}"))
    c.get_json("https://x.test/1")
    c.get_json("https://x.test/2")
    assert sleeps == [2.0]


def test_get_text_returns_the_body_and_retries_like_json():
    c, sleeps, seen = make([(503, {}, b""), (200, {}, b"station,valid\nALB,2026-10-24 00:51\n")])
    assert c.get_text("https://x.test/a.csv").startswith("station,valid") and len(seen) == 2 and len(sleeps) == 1
    c, _, _ = make([(200, {}, b"")])
    assert c.get_text("https://x.test/a.csv") == ""      # a station with no rows is an answer, not an error
