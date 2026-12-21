"""Polite HTTP client: spacing between requests, retries with backoff, JSON only."""
from __future__ import annotations

import json
import random
import socket
import time
import urllib.error
import urllib.request
from typing import Callable

RETRY_STATUS = {408, 429, 500, 502, 503, 504}


class HttpError(Exception):
    """Failure with a short, safe `kind` such as http_503, timeout, network, bad_json."""

    def __init__(self, kind: str):
        super().__init__(kind)
        self.kind = kind


Transport = Callable[[str, dict, float], "tuple[int, dict, bytes]"]


def urllib_transport(url: str, headers: dict, timeout: float):
    """Default transport. Returns (status, headers, body); raises OSError on network trouble."""
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:   # https only (checked in Client)
            return r.status, dict(r.headers.items()), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read()
    except urllib.error.URLError as e:
        raise OSError(str(e.reason)) from None


class Client:
    def __init__(self, user_agent: str, *, timeout: float = 30, max_retries: int = 4,
                 backoff_base: float = 2.0, backoff_max: float = 120.0, min_interval: float = 2.0,
                 transport: Transport = urllib_transport, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic, rand: Callable[[], float] = random.random):
        self.user_agent = user_agent
        self.timeout, self.max_retries = timeout, max_retries
        self.backoff_base, self.backoff_max = backoff_base, backoff_max
        self.min_interval = min_interval
        self._transport, self._sleep, self._clock, self._rand = transport, sleep, clock, rand
        self._last: float | None = None
        self.requests = 0

    def _space(self) -> None:
        if self._last is not None:
            wait = self.min_interval - (self._clock() - self._last)
            if wait > 0:
                self._sleep(wait)

    def _backoff(self, attempt: int, retry_after: str | None) -> float:
        delay = min(self.backoff_max, self.backoff_base * (2 ** attempt)) * (0.5 + self._rand())
        if retry_after and retry_after.strip().isdigit():
            delay = max(delay, float(retry_after))
        return min(delay, self.backoff_max)

    def get_text(self, url: str, accept: str = "text/plain") -> str:
        """Body as text (CSV). Same spacing, retries and error kinds as get_json."""
        return self._fetch(url, accept, lambda b: b.decode("utf-8", "replace"), True, "")

    def get_json(self, url: str, accept: str = "application/json", allow_empty: bool = False):
        return self._fetch(url, accept, json.loads, allow_empty, [])

    def _fetch(self, url: str, accept: str, parse, allow_empty: bool, empty):
        if not url.startswith("https://"):
            raise HttpError("not_https")
        headers = {"User-Agent": self.user_agent, "Accept": accept}
        last_kind = "network"
        for attempt in range(self.max_retries + 1):
            self._space()
            self._last = self._clock()
            self.requests += 1
            retry_after = None
            try:
                status, hdrs, body = self._transport(url, headers, self.timeout)
            except (OSError, socket.timeout, TimeoutError) as e:
                last_kind = "timeout" if isinstance(e, (socket.timeout, TimeoutError)) else "network"
            else:
                self._last = self._clock()
                if status == 200:
                    if not body.strip():
                        if allow_empty:
                            return empty
                        last_kind = "bad_json"
                    else:
                        try:
                            return parse(body)
                        except ValueError:
                            last_kind = "bad_json"          # truncated body: worth one more try
                else:
                    last_kind = f"http_{status}"
                    if status not in RETRY_STATUS:
                        raise HttpError(last_kind)          # 404, 400, 403 ... retrying will not help
                    retry_after = {k.lower(): v for k, v in hdrs.items()}.get("retry-after")
            if attempt < self.max_retries:
                self._sleep(self._backoff(attempt, retry_after))
        raise HttpError(last_kind)
