"""Socrata API client with offset pagination, retry/backoff and bounded queries."""
from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any

import httpx

logger = logging.getLogger(__name__)
BASE_URL = "https://www.datos.gov.co/resource"


class SocrataClient:
    """Small async client for public Socrata datasets."""

    def __init__(
        self, app_token: str | None = None, page_size: int = 50_000, retries: int = 5
    ) -> None:
        self.page_size = page_size
        self.retries = retries
        self.headers = {"X-App-Token": app_token} if app_token else {}

    async def pages(
        self,
        dataset_id: str,
        where: str,
        select: str = "*",
        order_by: str = ":id",
    ) -> AsyncIterator[list[dict[str, Any]]]:
        """Yield ordered pages for a query, retrying transient failures."""
        offset = 0
        async with httpx.AsyncClient(timeout=90) as client:
            while True:
                params = {
                    "$where": where,
                    "$select": select,
                    "$limit": str(self.page_size),
                    "$offset": str(offset),
                    "$order": order_by,
                }
                for attempt in range(self.retries):
                    try:
                        response = await client.get(f"{BASE_URL}/{dataset_id}.json", params=params,
                                                    headers=self.headers)
                        if response.status_code in {429, 500, 502, 503, 504}:
                            response.raise_for_status()
                        response.raise_for_status()
                        rows = response.json()
                        break
                    except (httpx.HTTPError, ValueError):
                        if attempt + 1 == self.retries:
                            raise
                        await asyncio.sleep(min(2 ** attempt, 30))
                if not rows:
                    return
                yield rows
                offset += len(rows)
                if len(rows) < self.page_size:
                    return
