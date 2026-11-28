"""scta-catalogue: the server-rendered HTML catalogue of SCTA resources.

Every page is built from the scta-api resource API over HTTP (config.API_ORIGIN); no SPARQL here.
"""
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import scta_theme
from markupsafe import Markup

from . import api, config, view, viewers

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=HERE / "templates")
# The shared scta.info look (the scta-theme package): layout, header, footer, inlined CSS, so proxied
# pages need no assets.
scta_theme.install(templates.env)
templates.env.globals["viewers"] = viewers.ALL


def public_origin(request: Request) -> str:
    """The origin of the site as the reader sees it. SCTA_PUBLIC_ORIGIN wins if set; otherwise the
    request's, honouring X-Forwarded-Proto/Host (scta-api sets them when it proxies a page here)."""
    if config.PUBLIC_ORIGIN:
        return config.PUBLIC_ORIGIN
    h = request.headers
    scheme = h.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = h.get("x-forwarded-host", h.get("host", request.url.netloc)).split(",")[0].strip()
    return f"{scheme}://{host}"


def api_public_origin(request: Request) -> str:
    """Where readers find the API. Behind scta-api (or with SCTA_PUBLIC_ORIGIN) that is the public origin;
    when this app is visited directly, the API runs elsewhere, at SCTA_API_ORIGIN."""
    if config.PUBLIC_ORIGIN or "x-forwarded-host" in request.headers:
        return public_origin(request)
    return config.API_ORIGIN


def json_for_script(raw: str) -> Markup:
    """The API's JSON-LD, unchanged as data, made safe inside <script>: '<' is written as \\u003c,
    which only occurs inside JSON strings, so the parsed JSON is identical."""
    return Markup(raw.replace("<", "\\u003c"))


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    """transport: for tests (httpx.MockTransport); None talks to SCTA_API_ORIGIN."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(base_url=config.API_ORIGIN, timeout=config.API_TIMEOUT,
                                     transport=transport) as client:
            app.state.client = client
            app.state.reader_index = viewers.reader_index()
            yield

    app = FastAPI(title="scta-catalogue", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    # Images for the landing page. Resource pages use none.
    app.mount("/assets", StaticFiles(directory=HERE / "assets"), name="assets")

    def render(request: Request, name: str, status: int = 200, **ctx) -> HTMLResponse:
        origin = public_origin(request)
        return templates.TemplateResponse(request, name, {"origin": origin, **ctx}, status_code=status)

    def error(request: Request, status: int, heading: str, message: str, the_id: str | None = None):
        return render(request, "error.html", status, error_status=status, heading=heading, message=message,
                      the_id=the_id)

    @app.get("/health")
    async def health(request: Request):
        """For the Nomad health check: the app is up. Doesn't call scta-api (its own check covers it)."""
        return {"ok": True, "api": config.API_ORIGIN}

    @app.get("/", response_class=HTMLResponse)
    async def home(request: Request):
        return render(request, "home.html", api_origin=api_public_origin(request))

    @app.get("/resource/{the_id:path}", response_class=HTMLResponse)
    async def resource_page(request: Request, the_id: str, works: int = 0, view_: str | None = Query(None, alias="view")):
        client: httpx.AsyncClient = request.app.state.client
        origin = public_origin(request)
        api_origin = api_public_origin(request)

        def href(sid: str) -> str:
            return f"{origin}/resource/{api.id_path(sid)}"

        concise = view_ == "concise"
        try:
            desc = await api.resource(client, the_id, concise)
        except api.NotFound:
            return error(request, 404, "Not found", f"There is no SCTA resource “{the_id}”.", the_id)
        except api.Unreachable:
            return error(request, 503, "The SCTA API is unreachable",
                         "This page is built from the SCTA resource API, which could not be reached. "
                         "Please try again later.", the_id)
        except api.ApiError as e:
            return error(request, 502, "The SCTA API failed",
                         f"The SCTA resource API answered with an error ({e.status}).", the_id)

        if concise:  # the data view: the resource's own predicates and objects, one row per triple
            return render(request, "data.html", page=view.build(desc.data, href), canonical=href(the_id),
                          rows=view.data_rows(desc.data, lambda sid: href(sid) + "?view=concise"),
                          jsonld=json_for_script(desc.raw),
                          alternates=view.alternate_formats(the_id, api_origin, concise=True))

        page = view.build(desc.data, href)

        index: viewers.ReaderIndex = request.app.state.reader_index
        await index.refresh(client)
        viewer_links = viewers.links(desc.data, page.id, index.has)

        # A person page lists the expressions with this person as author, a page at a time.
        works_list = None
        if page.has_type("sctar:person"):
            works_list = await _works(client, page.id, max(works, 0), href, origin)

        return render(request, "resource.html", page=page, works=works_list, viewer_links=viewer_links,
                      canonical=href(page.id), jsonld=json_for_script(desc.raw),
                      alternates=view.alternate_formats(page.id, api_origin), data_view=href(page.id) + "?view=concise",
                      collapse_after=view.COLLAPSE_AFTER,
                      nav_current="Browse" if page.id == "scta" else None)

    return app


async def _works(client, person_id: str, offset: int, href, origin: str) -> dict:
    size = config.WORKS_PAGE_SIZE
    try:
        data = await api.incoming(client, person_id, prop="role:AUT", type_="sctar:expression",
                                  limit=size, offset=offset)
    except (api.Unreachable, api.ApiError, api.NotFound):
        return {"error": True, "entries": []}
    page_url = href(person_id)
    return {
        "error": False,
        "entries": view.incoming_items(data, href),
        "offset": offset,
        "prev": f"{page_url}?works={max(offset - size, 0)}#works" if offset > 0 else None,
        "next": f"{page_url}?works={offset + size}#works" if data.get("next") else None,
    }


app = create_app()
