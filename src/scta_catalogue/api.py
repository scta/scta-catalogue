"""The client for the scta-api resource API (docs/resource-api.md in scta-api). The only data access."""
import json
from dataclasses import dataclass
from urllib.parse import quote

import httpx

RESOURCE_PATH = "/api/resource/v1/resources/"
INCOMING_PATH = "/api/resource/v1/incoming/"


class NotFound(Exception):
    """The API says there is no such resource (404, or 400 for an id that can't be an IRI)."""


class Unreachable(Exception):
    """scta-api could not be reached, or timed out."""


class ApiError(Exception):
    """scta-api answered, but with an unexpected status or body."""

    def __init__(self, status: int, detail: str = ""):
        super().__init__(f"scta-api answered {status}: {detail}")
        self.status = status


@dataclass
class Description:
    data: dict  # the parsed JSON-LD
    raw: str  # the response body exactly as the API sent it (embedded in the page)


def id_path(the_id: str) -> str:
    """An SCTA id as a URL path segment: slashes stay slashes."""
    return quote(the_id, safe="/:@-._~!$&'()*+,;=")


async def _get(client: httpx.AsyncClient, path: str, params: dict | None = None) -> httpx.Response:
    try:
        r = await client.get(path, params=params, headers={"Accept": "application/ld+json"})
    except (httpx.TransportError, httpx.TimeoutException) as e:
        raise Unreachable(str(e) or type(e).__name__) from e
    if r.status_code in (404, 400):
        raise NotFound(r.text[:200])
    if r.status_code != 200:
        raise ApiError(r.status_code, r.text[:200])
    return r


async def resource(client: httpx.AsyncClient, the_id: str, concise: bool = False) -> Description:
    """The description; concise: only the resource's own triples (`view=concise`), for the data view."""
    params = {"format": "jsonld", **({"view": "concise"} if concise else {})}
    r = await _get(client, RESOURCE_PATH + id_path(the_id), params)
    try:
        return Description(r.json(), r.text)
    except json.JSONDecodeError as e:
        raise ApiError(r.status_code, "not JSON") from e


async def incoming(client: httpx.AsyncClient, the_id: str, *, prop: str, type_: str | None = None,
                   limit: int = 100, offset: int = 0) -> dict:
    params = {"property": prop, "limit": limit, "offset": offset}
    if type_:
        params["type"] = type_
    return (await _get(client, INCOMING_PATH + id_path(the_id), params)).json()
