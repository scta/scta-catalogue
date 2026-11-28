"""scta-catalogue against a mocked scta-api that serves the contract's example responses (tests/fixtures)."""
import json
import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from scta_catalogue import config, view
from scta_catalogue.app import create_app

FIXTURES = Path(__file__).parent / "fixtures"

RESOURCES = {
    "plaoulcommentary": "expression-plaoulcommentary.json",
    "lectio1": "item-lectio1.json",
    "l1-cpspfs": "paragraph-l1-cpspfs.json",
    "lectio1/critical": "manifestation-lectio1-critical.json",
    "lectio1/critical/transcription": "transcription-lectio1-critical.json",
    "peter-plaoul": "person-peter-plaoul.json",
    "sententiae": "workgroup-sententiae.json",
    "reims": "codex-reims.json",
    "reims/1r": "surface-reims-1r.json",
}

RES = "/api/resource/v1/resources/"
INC = "/api/resource/v1/incoming/"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


READER_SITEMAP = "\n".join([
    "https://reader.lombardpress.org/text/plaoulcommentary",
    "https://reader.lombardpress.org/text/plaoulcommentary/lectio1",
])


def api_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if request.url.host == "reader.lombardpress.org":
        assert path == "/sitemap.txt"
        return httpx.Response(200, text=READER_SITEMAP)
    if path.startswith(RES):
        the_id = path[len(RES):]
        if the_id in RESOURCES:
            assert request.url.params.get("format") == "jsonld"
            name = RESOURCES[the_id]
            if request.url.params.get("view") == "concise":
                assert the_id == "lectio1"  # the one concise example
                name = "item-lectio1-concise.json"
            return httpx.Response(200, text=(FIXTURES / name).read_text(),
                                  headers={"content-type": "application/ld+json"})
        return httpx.Response(404, json={"detail": "not found"})
    if path == INC + "peter-plaoul":
        assert request.url.params["property"] == "role:AUT"
        assert request.url.params["type"] == "sctar:expression"
        return httpx.Response(200, json=fixture("incoming-peter-plaoul-AUT.json"))
    return httpx.Response(404)


def make_client(handler=api_handler) -> TestClient:
    return TestClient(create_app(transport=httpx.MockTransport(handler)))


@pytest.fixture
def client():
    with make_client() as c:
        yield c


def embedded_jsonld(html: str) -> dict:
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
    assert m, "no JSON-LD script"
    return json.loads(m.group(1))


def hrefs(html: str) -> list[str]:
    return re.findall(r'href="([^"]+)"', html)


@pytest.mark.parametrize("the_id,file", RESOURCES.items())
def test_every_example_renders(client, the_id, file):
    data = fixture(file)
    r = client.get(f"/resource/{the_id}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    title = view.first_title(data) or the_id
    assert f"<h1>{title}</h1>" in r.text
    # the API's JSON-LD, unchanged
    assert embedded_jsonld(r.text) == data
    # four RDF alternates at the API
    alts = re.findall(r'<link rel="alternate" type="([^"]+)" href="([^"]+)"', r.text)
    assert [t for t, _ in alts] == ["application/ld+json", "text/turtle", "application/rdf+xml",
                                    "application/n-triples"]
    for _, href in alts:
        assert href.startswith(f"{config.API_ORIGIN}/api/resource/v1/resources/{the_id}?format=")
    # every linked SCTA resource is a link to its page
    for key, vals in data.items():
        for v in vals if isinstance(vals, list) and not key.startswith("@") else []:
            if (isinstance(v, dict) and str(v.get("@id", "")).startswith("http://scta.info/resource/")
                    and "dc:title" in v):
                sid = v["@id"].removeprefix("http://scta.info/resource/")
                if not sid:  # l1-cpspfs's sctap:previous is the bare namespace (a data error)
                    continue
                assert f'href="http://testserver/resource/{sid}"' in r.text, (key, sid)


def test_important_properties_first_and_labels(client):
    html = client.get("/resource/lectio1").text
    order = [html.index(f'id="p-{k}"') for k in
             ("dc-title", "sctap-longTitle", "role-AUT", "dcterms-isPartOf", "dcterms-hasPart",
              "sctap-hasManifestation", "sctap-structureType", "sctap-level")]
    assert order == sorted(order)
    assert html.index('id="p-sctap-level"') < html.index("All other properties") < html.index('id="p-sctap-shortId"')
    assert '<a href="http://testserver/resource/peter-plaoul">Peter Plaoul</a>' in html
    assert ">Author<code>role:AUT</code>" in html


def _row(html: str, key: str) -> str:
    section = html[html.index(f'id="p-{key}"'):]
    return section[:section.index("</tr>")]


def test_parts_in_reading_order(client):
    section = _row(client.get("/resource/plaoulcommentary").text, "dcterms-hasPart")
    assert "<ol>" in section
    data = fixture("expression-plaoulcommentary.json")
    expected = sorted(data["dcterms:hasPart"], key=lambda p: p["sctap:totalOrderNumber"][0])
    shown = re.findall(r'href="http://testserver/resource/([^"]+)"', section)
    assert shown == [p["@id"].removeprefix("http://scta.info/resource/") for p in expected]
    assert "res-part-by" not in section  # the parts' author is the page's own: not repeated


def test_surfaces_in_page_order(client):
    section = _row(client.get("/resource/reims").text, "sctap-hasSurface")
    shown = re.findall(r'href="http://testserver/resource/reims/([^"]+)"', section)
    assert shown[:3] == ["1r", "1v", "2r"]


def test_work_group_parts_by_author_then_title(client):
    section = _row(client.get("/resource/sententiae").text, "dcterms-hasPart")
    authors = re.findall(r'<span class="res-part-by">· <a href="[^"]+">([^<]+)</a>', section)
    assert len(authors) > 90 and authors == sorted(authors, key=view._sort_text)
    assert section.rfind("capreolusdefensiones") > section.rfind("res-part-by")  # no author: last
    parts = [{"@id": i, "dc:title": [t], "role:AUT": [{"@id": a, "dc:title": [n]}]} for i, t, a, n in
             [("x", "Zeta", "a1", "Ábel"), ("y", "alpha", "a1", "Ábel"), ("z", "Beta", "a2", "Aaron")]]
    assert [p["@id"] for p in view.order_by_author(parts)] == ["z", "y", "x"]
    assert view.order_by_author([{"@id": "w"}] + parts)[-1]["@id"] == "w"  # no author: last
    assert view.order_by_author([{"@id": "b"}, {"@id": "a"}]) == [{"@id": "b"}, {"@id": "a"}]  # none: unchanged


def test_work_group_parts_show_authors(client):
    section = _row(client.get("/resource/sententiae").text, "dcterms-hasPart")
    assert '<span class="res-part-by">· <a href="http://testserver/resource/peter-plaoul">Peter Plaoul</a></span>' in section


def test_data_view(client):
    r = client.get("/resource/lectio1?view=concise")
    assert r.status_code == 200 and "Data view" in r.text and '<meta name="robots" content="noindex">' in r.text
    data = fixture("item-lectio1-concise.json")
    assert embedded_jsonld(r.text) == data
    triples = sum(len(v) for k, v in data.items() if not k.startswith("@")) + len(data["@type"])
    assert r.text.count("<tr>") - 1 == triples  # minus the header row
    assert '<a href="http://purl.org/dc/elements/1.1/title" rel="noopener">dc:title</a>' in r.text
    assert '<a href="http://testserver/resource/peter-plaoul?view=concise">http://scta.info/resource/peter-plaoul</a>' in r.text
    assert "view=concise&amp;format=ttl" in r.text or "view=concise&format=ttl" in r.text
    assert 'href="http://testserver/resource/lectio1?view=concise"' in client.get("/resource/lectio1").text


def test_parts_sorted_when_order_numbers_present():
    parts = [{"@id": "b", "sctap:totalOrderNumber": ["0010"]}, {"@id": "a", "sctap:totalOrderNumber": ["0002"]}]
    assert [p["@id"] for p in view.order_parts(parts)] == ["a", "b"]
    mixed = [{"@id": "b", "sctap:totalOrderNumber": ["0010"]}, {"@id": "a"}]
    assert view.order_parts(mixed) == mixed


def test_external_links(client):
    html = client.get("/resource/peter-plaoul").text
    assert '<a class="ext" href="http://www.wikidata.org/entity/Q7176408" rel="noopener">' in html
    assert '<a class="ext" href="http://dbpedia.org/resource/Peter_Plaoul"' in html
    html = client.get("/resource/lectio1").text
    assert '<a class="ext" href="https://github.com/scta-texts/plaoulcommentary"' in html  # a literal URL


def test_untitled_link_falls_back_to_id(client):
    html = client.get("/resource/reims/1r").text  # item1 has dc:title [""]
    assert '<a href="http://testserver/resource/reims/1r/item1">reims/1r/item1</a>' in html
    assert '<a href="http://testserver/resource/reims/1v">1v</a> →' in html  # next


def test_bare_namespace_is_not_linked(client):
    html = client.get("/resource/l1-cpspfs").text
    assert "<small>Previous</small>← Liber 1</span>" in html
    assert 'href="http://scta.info/resource/"' not in html


def test_untitled_scta_iris_are_terms_not_links(client):
    html = client.get("/resource/lectio1").text
    assert "<code>structureItem</code>" in html and "<code>lectio</code>" in html
    assert 'href="http://testserver/resource/structureItem"' not in html
    html = client.get("/resource/reims").text
    assert "<code>codexTypeManuscript</code>" in html


def test_long_lists_collapse(client):
    html = client.get("/resource/reims").text
    assert "<summary>426 values</summary>" in html


def test_person_lists_works_with_paging(client):
    html = client.get("/resource/peter-plaoul").text
    assert "Expressions by this author" in html
    assert '<a href="http://testserver/resource/deIncarnatione">de Incarnatione</a>' in html
    assert f'href="http://testserver/resource/peter-plaoul?works={config.WORKS_PAGE_SIZE}#works" rel="next"' in html
    assert 'rel="prev"' not in html
    html = client.get(f"/resource/peter-plaoul?works={config.WORKS_PAGE_SIZE}").text
    assert '<ol start="51">' in html and 'href="http://testserver/resource/peter-plaoul?works=0#works" rel="prev"' in html


def test_person_page_survives_incoming_failure():
    def handler(request):
        if request.url.path.startswith(INC):
            return httpx.Response(500)
        return api_handler(request)
    with make_client(handler) as c:
        r = c.get("/resource/peter-plaoul")
    assert r.status_code == 200 and "could not be loaded" in r.text


def test_forwarded_headers(client):
    r = client.get("/resource/lectio1", headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "scta.info"})
    assert '<link rel="canonical" href="https://scta.info/resource/lectio1">' in r.text
    assert '<a href="https://scta.info/resource/peter-plaoul">' in r.text
    assert 'href="https://scta.info/api/resource/v1/resources/lectio1?format=ttl"' in r.text
    assert "http://testserver" not in r.text


def test_public_origin_override(client, monkeypatch):
    monkeypatch.setattr(config, "PUBLIC_ORIGIN", "https://example.org")
    r = client.get("/resource/lectio1", headers={"X-Forwarded-Host": "other"})
    assert all(h.startswith("https://example.org/") or "testserver" not in h for h in hrefs(r.text))
    assert '<a href="https://example.org/resource/peter-plaoul">' in r.text
    assert 'href="https://example.org/api/resource/v1/resources/lectio1?format=nt"' in r.text


def test_not_found(client):
    r = client.get("/resource/no-such-thing")
    assert r.status_code == 404
    assert "Not found" in r.text and "no-such-thing" in r.text


def test_api_unreachable():
    def handler(request):
        raise httpx.ConnectError("refused", request=request)
    with make_client(handler) as c:
        r = c.get("/resource/lectio1")
    assert r.status_code == 503
    assert "unreachable" in r.text


def test_api_error():
    with make_client(lambda request: httpx.Response(500, text="boom")) as c:
        r = c.get("/resource/lectio1")
    assert r.status_code == 502


def test_script_breakout_is_escaped():
    data = {"@id": "http://scta.info/resource/x", "@type": ["sctar:expression"],
            "dc:title": ["</script><script>alert(1)</script>"]}
    with make_client(lambda request: httpx.Response(200, json=data)) as c:
        html = c.get("/resource/x").text
    assert "<script>alert(1)" not in html
    assert embedded_jsonld(html) == data


def test_home(client):
    r = client.get("/")
    assert r.status_code == 200 and 'href="http://testserver/resource/sententiae"' in r.text


# ---- viewers ----

def viewer_hrefs(html: str) -> dict[str, str]:
    return dict((k, v) for v, k in re.findall(r'class="res-viewer" href="([^"]+)" rel="noopener" data-viewer="([^"]+)"', html))


def test_viewers_for_an_item(client):
    links = viewer_hrefs(client.get("/resource/lectio1").text)
    assert links == {
        "reader": "https://reader.lombardpress.org/text/plaoulcommentary/lectio1",
        "reading-room": "https://scta.lombardpress.org/res?resourceid=http://scta.info/resource/lectio1",
        "mirador": "https://mirador.scta.info/?resourceid=lectio1",
    }


def test_viewers_for_top_level_and_paragraph(client):
    top = viewer_hrefs(client.get("/resource/plaoulcommentary").text)
    assert top["reader"] == "https://reader.lombardpress.org/text/plaoulcommentary"
    para = viewer_hrefs(client.get("/resource/l1-cpspfs").text)
    assert para["reader"] == "https://reader.lombardpress.org/text/plaoulcommentary/lectio1#l1-cpspfs"


def test_viewers_by_type(client):
    assert set(viewer_hrefs(client.get("/resource/peter-plaoul").text)) == {"reading-room"}
    assert set(viewer_hrefs(client.get("/resource/sententiae").text)) == {"reading-room", "mirador"}
    assert set(viewer_hrefs(client.get("/resource/reims/1r").text)) == {"reading-room"}
    # Mirador takes only the last segment of an id, so manifestations don't get it
    assert set(viewer_hrefs(client.get("/resource/lectio1/critical").text)) == {"reading-room"}


def test_reader_link_hidden_when_not_in_its_sitemap():
    def handler(request):
        if request.url.host == "reader.lombardpress.org":
            return httpx.Response(200, text="https://reader.lombardpress.org/text/other")
        return api_handler(request)
    with make_client(handler) as c:
        assert "reader" not in viewer_hrefs(c.get("/resource/lectio1").text)


def test_reader_link_shown_when_sitemap_unavailable():
    def handler(request):
        if request.url.host == "reader.lombardpress.org":
            raise httpx.ConnectError("down", request=request)
        return api_handler(request)
    with make_client(handler) as c:
        assert "reader" in viewer_hrefs(c.get("/resource/lectio1").text)


# ---- theme, landing ----

def test_masthead(client):
    html = client.get("/resource/lectio1").text
    assert '<p class="scta-eyebrow">Expression · Item</p>' in html
    assert 'by <a href="http://testserver/resource/peter-plaoul">Peter Plaoul</a>' in html
    trail = html[html.index('class="scta-trail"'):html.index("</ol>", html.index('class="scta-trail"'))]
    assert re.findall(r">([^<]+)</a>", trail) == ["Sentences Commentary", "de Fide"]
    top = client.get("/resource/plaoulcommentary").text
    assert '<p class="scta-eyebrow">Expression · Top level</p>' in top
    assert "No Description Available" not in top.split("<main")[1].split("All other properties")[0]


def test_theme_is_inline_and_header_shared(client):
    html = client.get("/resource/lectio1").text
    assert "--scta-rubric" in html  # the theme, inlined
    assert "/assets/" not in html  # a proxied resource page must not need this app's assets
    assert 'href="http://testserver/resource/scta"' in html  # nav from site.json, on the public origin
    assert 'href="http://testserver/docs/"' in html  # Docs, on the same site


def test_landing_page(client):
    html = client.get("/").text
    assert 'id="viewers"' in html and 'id="data"' in html
    for asset in re.findall(r'http://testserver(/assets/[^"\)]+)', html):
        assert client.get(asset).status_code == 200, asset


def test_health_does_not_call_the_api():
    def no_api(request):
        raise AssertionError("health must not call scta-api")
    with make_client(no_api) as c:
        r = c.get("/health")
    assert r.status_code == 200 and r.json()["ok"] is True
