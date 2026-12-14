import time
from urllib import robotparser
from urllib.parse import urlparse

import httpx

UA = "price-monitor-demo/0.1 (+portfolio project)"


class Fetcher:
    """Вежливый загрузчик: пауза между запросами, повторы при сбоях, учёт robots.txt."""

    def __init__(self, delay: float = 0.5, retries: int = 4, client: httpx.Client | None = None):
        self.delay, self.retries = delay, retries
        self.client = client or httpx.Client(headers={"User-Agent": UA}, timeout=20, follow_redirects=True)
        self._robots: dict[str, robotparser.RobotFileParser] = {}
        self._last = 0.0

    def allowed(self, url: str) -> bool:
        host = "{0.scheme}://{0.netloc}".format(urlparse(url))
        if host not in self._robots:
            rp = robotparser.RobotFileParser()
            try:
                resp = self.client.get(host + "/robots.txt")
                rp.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            except httpx.HTTPError:
                rp.parse([])
            self._robots[host] = rp
        return self._robots[host].can_fetch(UA, url)

    def get(self, url: str) -> str:
        if not self.allowed(url):
            raise PermissionError(f"robots.txt запрещает {url}")
        last_error = None
        for attempt in range(self.retries):
            wait = self.delay - (time.time() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.time()
            try:
                resp = self.client.get(url)
                if resp.status_code in (429, 500, 502, 503, 504):
                    raise httpx.HTTPStatusError("retry", request=resp.request, response=resp)
                resp.raise_for_status()
                return resp.text
            except httpx.HTTPError as exc:
                last_error = exc
                time.sleep(min(2 ** attempt, 30))
        raise RuntimeError(f"не удалось загрузить {url}: {last_error}")
