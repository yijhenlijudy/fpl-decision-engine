from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import httpx

from app.config import get_settings


logger = logging.getLogger(__name__)
settings = get_settings()


class FplClientError(Exception):
    def __init__(self, message: str, status_code: int | None = None, payload: dict[str, Any] | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload or {}


class FplClient:
    def __init__(self) -> None:
        self.base_url = settings.fpl_base_url.rstrip("/")
        self.timeout = settings.http_timeout_seconds
        self.retries = settings.http_retry_attempts
        self._limits = httpx.Limits(max_connections=20, max_keepalive_connections=10)

    async def _request(self, path: str) -> dict[str, Any] | list[Any]:
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self.timeout, limits=self._limits) as client:
            for attempt in range(1, self.retries + 1):
                try:
                    response = await client.get(url)
                    response.raise_for_status()
                    return response.json()
                except (httpx.TimeoutException, httpx.NetworkError) as exc:
                    if attempt == self.retries:
                        raise FplClientError(f"Request failed for {path}: {exc}") from exc
                    await asyncio.sleep(0.5 * attempt)
                except httpx.HTTPStatusError as exc:
                    status_code = exc.response.status_code
                    body_text = exc.response.text
                    if status_code >= 500 and attempt < self.retries:
                        await asyncio.sleep(0.5 * attempt)
                        continue
                    raise FplClientError(
                        message=f"FPL API returned {status_code} for {path}",
                        status_code=status_code,
                        payload={"body": body_text[:500]},
                    ) from exc
                except json.JSONDecodeError as exc:
                    raise FplClientError(f"Invalid JSON returned by FPL for {path}") from exc
        raise FplClientError(f"Request failed for {path}")

    async def get_bootstrap_static(self) -> dict[str, Any]:
        payload = await self._request("/bootstrap-static/")
        return payload if isinstance(payload, dict) else {}

    async def get_fixtures(self) -> list[dict[str, Any]]:
        payload = await self._request("/fixtures/")
        return payload if isinstance(payload, list) else []

    async def get_element_summary(self, player_id: int) -> dict[str, Any]:
        payload = await self._request(f"/element-summary/{player_id}/")
        return payload if isinstance(payload, dict) else {}

    async def get_entry_history(self, entry_id: int) -> dict[str, Any]:
        payload = await self._request(f"/entry/{entry_id}/history/")
        return payload if isinstance(payload, dict) else {}

    async def get_entry_picks(self, entry_id: int, event_id: int) -> dict[str, Any]:
        payload = await self._request(f"/entry/{entry_id}/event/{event_id}/picks/")
        return payload if isinstance(payload, dict) else {}

    async def get_all_player_summaries(self, player_ids: list[int]) -> dict[int, dict[str, Any]]:
        semaphore = asyncio.Semaphore(settings.player_summary_concurrency)
        results: dict[int, dict[str, Any]] = {}

        async def fetch_one(player_id: int) -> None:
            async with semaphore:
                results[player_id] = await self.get_element_summary(player_id)

        await asyncio.gather(*(fetch_one(player_id) for player_id in player_ids))
        logger.info("Fetched %s player summaries", len(results))
        return results
