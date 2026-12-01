"""Compliance-first rate-limited async HTTP client for OSINT connectors."""

from __future__ import annotations

import asyncio
import os
import ssl
import time
from typing import Any
from urllib.parse import urlparse

import httpx


class SourceUnavailableError(RuntimeError):
    """Raised when a live OSINT source cannot be reached or returns an error."""


def _create_async_client(timeout: float) -> httpx.AsyncClient:
    """Create httpx.AsyncClient, falling back cleanly if NO_PROXY has unbracketed IPv6 literals."""
    try:
        return httpx.AsyncClient(timeout=timeout, follow_redirects=True)
    except httpx.InvalidURL:
        mounts: dict[str, httpx.AsyncBaseTransport] = {}
        http_proxy = os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy")
        https_proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        ssl_ctx = ssl.create_default_context(
            cafile=os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
        )
        if http_proxy:
            mounts["http://"] = httpx.AsyncHTTPTransport(proxy=http_proxy, verify=ssl_ctx)
        if https_proxy:
            mounts["https://"] = httpx.AsyncHTTPTransport(proxy=https_proxy, verify=ssl_ctx)
        return httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            trust_env=False,
            verify=ssl_ctx,
            mounts=mounts or None,
        )


# Conservative per-domain minimum interval between requests (seconds)
DOMAIN_MIN_INTERVALS: dict[str, float] = {
    "data.sec.gov": 0.15,                    # SEC Fair Access hard limit: 10 req/s
    "www.sec.gov": 0.15,
    "openapi.twse.com.tw": 0.50,
    "www.tpex.org.tw": 0.50,
    "opensky-network.org": 1.00,
    "stac.dataspace.copernicus.eu": 0.50,
    "earth-search.aws.element84.com": 0.50,
    "api.worldbank.org": 0.30,
    "api.stlouisfed.org": 0.30,
}


class RateLimitedHttpClient:
    """Async HTTP wrapper enforcing domain rate limits, headers, and backoff."""

    def __init__(
        self,
        user_agent: str = "SemiOSINT-Research research@example.com",
        timeout: float = 15.0,
        max_retries: int = 2,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_retries = max_retries
        self._external_client = client
        self._managed_client: httpx.AsyncClient | None = None
        self._in_context = False
        self._last_request_ts: dict[str, float] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def __aenter__(self) -> RateLimitedHttpClient:
        self._in_context = True
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self._in_context = False
        if self._managed_client is not None:
            await self._managed_client.aclose()
            self._managed_client = None

    def _get_pooled_client(self) -> httpx.AsyncClient | None:
        if self._external_client is not None:
            return self._external_client
        if self._in_context:
            if self._managed_client is None:
                self._managed_client = _create_async_client(self.timeout)
            return self._managed_client
        return None

    async def _throttle(self, url: str) -> None:
        host = urlparse(url).netloc.lower()
        min_interval = DOMAIN_MIN_INTERVALS.get(host, 0.25)
        lock = self._locks.setdefault(host, asyncio.Lock())
        async with lock:
            now = time.monotonic()
            last = self._last_request_ts.get(host, 0.0)
            wait = min_interval - (now - last)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request_ts[host] = time.monotonic()

    async def get_json(
        self,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        auth: tuple[str, str] | None = None,
    ) -> Any:
        return await self._request_json("GET", url, params=params, headers=headers, auth=auth)

    async def post_json(
        self,
        url: str,
        *,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return await self._request_json("POST", url, json_body=json_body, headers=headers)

    async def _request_json(
        self,
        method: str,
        url: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        auth: tuple[str, str] | None = None,
    ) -> Any:
        req_headers = {
            "User-Agent": self.user_agent,
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate",
        }
        if headers:
            req_headers.update(headers)

        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            await self._throttle(url)
            try:
                active_client = self._get_pooled_client()
                if active_client is not None:
                    resp = await active_client.request(
                        method,
                        url,
                        params=params,
                        json=json_body,
                        headers=req_headers,
                        auth=auth,
                        timeout=self.timeout,
                    )
                else:
                    async with _create_async_client(self.timeout) as c:
                        resp = await c.request(
                            method,
                            url,
                            params=params,
                            json=json_body,
                            headers=req_headers,
                            auth=auth,
                        )
                if resp.status_code in {429, 500, 502, 503, 504} and attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                if resp.status_code >= 400:
                    raise SourceUnavailableError(f"HTTP {resp.status_code} from {url}")
                return resp.json()
            except httpx.ProxyError as exc:
                raise SourceUnavailableError(f"Proxy restricted for {url}: {exc}") from exc
            except (httpx.HTTPError, ValueError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    await asyncio.sleep(0.3 * (2**attempt))
                    continue
                raise SourceUnavailableError(f"Request failed for {url}: {exc}") from exc

        raise SourceUnavailableError(f"Request failed for {url}: {last_exc}")
