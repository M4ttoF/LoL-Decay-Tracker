"""Thin client for the Riot Games API endpoints this tool needs."""

import time

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:152.0) "
    "Gecko/20100101 Firefox/152.0"
)

# Riot ranked queue IDs.
QUEUE_SOLO = 420
QUEUE_FLEX = 440

QUEUE_TYPE_BY_ID = {
    QUEUE_SOLO: "RANKED_SOLO_5x5",
    QUEUE_FLEX: "RANKED_FLEX_SR",
}


class RiotAPIError(RuntimeError):
    pass


class RiotClient:
    def __init__(self, api_key: str, region: str, platform: str, timeout: float = 10.0):
        self.api_key = api_key
        self.region = region
        self.platform = platform
        self.timeout = timeout
        self.session = requests.Session()

    def _headers(self) -> dict:
        return {
            "User-Agent": USER_AGENT,
            "Accept-Language": "en-CA,en-US;q=0.9,en;q=0.8",
            "Accept-Charset": "application/x-www-form-urlencoded; charset=UTF-8",
            "X-Riot-Token": self.api_key,
        }

    def _get(self, url: str, params: dict | None = None) -> dict | list:
        for attempt in range(3):
            response = self.session.get(
                url, headers=self._headers(), params=params, timeout=self.timeout
            )
            if response.status_code == 429:
                retry_after = int(response.headers.get("Retry-After", "1"))
                time.sleep(retry_after)
                continue
            if response.status_code == 401:
                raise RiotAPIError(
                    "Riot API key was rejected (401). Check RIOT_API_KEY is set "
                    "and not expired."
                )
            if response.status_code == 403:
                raise RiotAPIError(
                    "Riot API key forbidden (403). Dev keys expire every 24h - "
                    "generate a new one at developer.riotgames.com."
                )
            if response.status_code == 404:
                raise RiotAPIError(f"Not found: {url}")
            response.raise_for_status()
            return response.json()
        raise RiotAPIError("Rate limited repeatedly (429); giving up.")

    def get_account_by_riot_id(self, game_name: str, tag_line: str) -> dict:
        url = (
            f"https://{self.region}.api.riotgames.com/riot/account/v1"
            f"/accounts/by-riot-id/{game_name}/{tag_line}"
        )
        return self._get(url)

    def get_league_entries_by_puuid(self, puuid: str) -> list:
        url = (
            f"https://{self.platform}.api.riotgames.com/lol/league/v4"
            f"/entries/by-puuid/{puuid}"
        )
        return self._get(url)

    def count_matches_since(
        self, puuid: str, queue_id: int, start_time_epoch: int, page_size: int = 100
    ) -> int:
        """Count ranked matches in queue_id played after start_time_epoch."""
        total = 0
        start = 0
        while True:
            url = (
                f"https://{self.region}.api.riotgames.com/lol/match/v5"
                f"/matches/by-puuid/{puuid}/ids"
            )
            params = {
                "queue": queue_id,
                "startTime": start_time_epoch,
                "start": start,
                "count": page_size,
            }
            ids = self._get(url, params=params)
            total += len(ids)
            if len(ids) < page_size or total >= 1000:
                break
            start += page_size
        return total
