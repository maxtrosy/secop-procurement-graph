"""Mocked Socrata transport tests; CI does not call the live open-data API."""
import asyncio

import httpx
import respx

from secopgraph.socrata import SocrataClient


def test_pages_uses_soql_pagination_and_stops_on_short_page() -> None:
    with respx.mock(base_url="https://www.datos.gov.co/resource") as router:
        first = router.get("/test.json", params={"$offset": "0"}).mock(
            return_value=httpx.Response(200, json=[{"id": 1}, {"id": 2}])
        )
        second = router.get("/test.json", params={"$offset": "2"}).mock(
            return_value=httpx.Response(200, json=[{"id": 3}])
        )
        client = SocrataClient(page_size=2)

        async def collect() -> list[list[dict[str, int]]]:
            return [page async for page in client.pages("test", "year >= 2019", "id")]

        pages = asyncio.run(collect())
        assert pages == [[{"id": 1}, {"id": 2}], [{"id": 3}]]
        assert first.calls[0].request.url.params["$offset"] == "0"
        assert second.calls[0].request.url.params["$offset"] == "2"
        assert second.calls[0].request.url.params["$where"] == "year >= 2019"


def test_pages_retries_transient_http_failure() -> None:
    with respx.mock(base_url="https://www.datos.gov.co/resource") as router:
        route = router.get("/test.json").mock(side_effect=[
            httpx.Response(503), httpx.Response(200, json=[{"id": 1}])
        ])
        client = SocrataClient(page_size=10, retries=2)

        async def collect() -> list[list[dict[str, int]]]:
            return [page async for page in client.pages("test", "true")]

        assert asyncio.run(collect()) == [[{"id": 1}]]
        assert route.call_count == 2
