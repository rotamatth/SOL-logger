"""The read-only report on source images: what it fetches, refuses and prints."""
import http.server
import io
import subprocess
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from tools import preview_source_images as tool

APP_ROOT = Path(__file__).resolve().parents[1]


def picture(width=600, height=400, kind="PNG", color="navy", **options):
    target = io.BytesIO()
    Image.new("RGB", (width, height), color).save(target, kind, **options)
    return target.getvalue()


@pytest.fixture
def site(monkeypatch):
    """A local web site, reached as if its address were public."""
    pages, asked = {}, []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append((self.path, dict(self.headers)))
            status, kind, body = pages.get(self.path, (404, "text/plain", b""))
            self.send_response(status)
            self.send_header("Location" if status == 302 else "Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setattr(tool, "is_public", lambda address: True)
    monkeypatch.setattr(tool, "web_address", lambda url: url.startswith(base))
    yield SimpleNamespace(base=base, pages=pages, asked=asked)
    server.shutdown()
    server.server_close()


def page(markup):
    return 200, "text/html; charset=utf-8", markup.encode()


@pytest.mark.parametrize("address, public", [
    ("93.184.215.14", True), ("2606:2800:21f:cb07:6820:80da:af6b:8b2c", True),
    ("127.0.0.1", False), ("10.0.0.5", False), ("172.18.0.2", False), ("192.168.1.1", False), ("100.64.0.1", False),
    ("169.254.169.254", False), ("0.0.0.0", False), ("224.0.0.1", False), ("::1", False), ("fe80::1%eth0", False),
    ("fd00::1", False), ("::ffff:127.0.0.1", False)])
def test_only_public_addresses_are_allowed(address, public):
    assert tool.is_public(address) is public


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://example.org/a", "javascript:alert(1)", "//example.org",
                                 "http://example.org:7001/", "http://[bad", ""])
def test_other_kinds_of_address_and_ports_are_refused(url):
    assert not tool.web_address(url)


def test_a_private_address_is_refused_before_anything_is_sent(site, monkeypatch):
    monkeypatch.setattr(tool, "is_public", lambda address: False)
    site.pages["/"] = page("secret")
    with pytest.raises(tool.Refused, match="private address"):
        tool.fetch(site.base + "/", 1000)
    assert site.asked == []


def test_a_redirect_is_checked_again_and_loops_end(site):
    site.pages["/out"] = 302, "http://169.254.169.254/latest", b""
    site.pages["/loop"] = 302, "/loop", b""
    with pytest.raises(tool.Refused, match="address not allowed"):
        tool.fetch(site.base + "/out", 1000)
    with pytest.raises(tool.Refused, match="too many redirects"):
        tool.fetch(site.base + "/loop", 1000)


def test_sizes_and_time_are_limited(site, monkeypatch):
    site.pages["/big"] = 200, "image/png", b"x" * 5000
    with pytest.raises(tool.Refused, match="file too large"):
        tool.fetch(site.base + "/big", 1000)
    assert len(tool.fetch(site.base + "/big", 1000, cut=True)[0]) == 1000
    monkeypatch.setattr(tool, "TOTAL_SECONDS", -1)
    with pytest.raises(tool.Refused, match="too slow"):
        tool.fetch(site.base + "/big", 10_000)


def test_the_sites_learn_only_a_plain_client_name(site):
    site.pages["/"] = page("ciao")
    tool.fetch(site.base + "/", 1000)
    headers = {name.lower(): value for name, value in site.asked[0][1].items()}
    assert headers["user-agent"] == "Mozilla/5.0 (compatible; ImagePreview/1.0)"
    assert "referer" not in headers and "cookie" not in headers


@pytest.mark.parametrize("body, reason", [
    (picture(100, 100), "too small"), (picture(1200, 200), "banner shape"), (b"<svg></svg>", "not a usable picture"),
    (picture()[:200], "not a usable picture"), (picture(kind="BMP"), "not a usable picture")])
def test_unsuitable_files_are_refused(body, reason):
    with pytest.raises(tool.Refused, match=reason):
        tool.clean_image(body)


def test_a_huge_picture_is_refused_before_it_is_unpacked(monkeypatch):
    monkeypatch.setattr(tool, "MAX_PIXELS", 1000)
    with pytest.raises(tool.Refused, match="picture too large"):
        tool.clean_image(picture())


def test_an_image_is_drawn_again_without_its_hidden_data():
    exif = Image.Exif()
    exif[0x010E] = "hidden words"
    source = picture(1600, 1200, "JPEG", exif=exif)
    assert b"hidden words" in source
    cleaned = tool.clean_image(source)
    assert b"hidden words" not in cleaned
    with Image.open(io.BytesIO(cleaned)) as result:
        assert result.format == "JPEG" and result.size == (640, 480) and not result.getexif()


def test_the_image_is_looked_for_in_the_agreed_order(site):
    for name, color in (("vertex", "red"), ("preview", "green"), ("inside", "blue"), ("thumb", "gray")):
        site.pages[f"/{name}.png"] = 200, "image/png", picture(color=color)
    site.pages["/article"] = page(
        '<meta property="og:image" content="/preview.png"><meta name="description" content="Perché sì">'
        '<img src="/outside.png"><article><img src="/dot.png" width="1"><img src="data:," data-src="/inside.png">'
        '</article><img src="/footer.png">')
    link, named, thumbnail = site.base + "/article", [site.base + "/vertex.png"], [site.base + "/thumb.png"]
    first = tool.look_up(link, named, thumbnail)
    assert (first.origin, first.description) == ("Vertex AI image", "Perché sì")
    del site.pages["/vertex.png"]
    assert tool.look_up(link, named, thumbnail).origin == "page preview image"
    del site.pages["/preview.png"]
    assert tool.look_up(link, named, thumbnail).origin == "picture in the article"
    del site.pages["/inside.png"]
    last = tool.look_up(link, named, thumbnail)
    assert last.origin == "Vertex AI thumbnail"
    assert "page preview image: the site answered 404" in last.refused
    assert not {"/outside.png", "/footer.png", "/dot.png"} & {path for path, _ in site.asked}


def test_logos_and_unreachable_pages_leave_the_result_without_an_image(site):
    site.pages["/page"] = page('<meta property="og:image" content="/img/site-logo.png">')
    site.pages["/img/site-logo.png"] = 200, "image/png", picture()
    finding = tool.look_up(site.base + "/page", [], [])
    assert finding.image is None and finding.refused == ["page preview image: logo, icon or banner"]
    assert tool.look_up(site.base + "/gone", [], []).refused == ["page: the site answered 404"]
    site.pages["/file"] = 200, "application/pdf", b"%PDF"
    assert tool.look_up(site.base + "/file", [], []).refused == ["page: not a web page"]


@pytest.mark.parametrize("name, refused", [("/logo.png", True), ("/logos/a.png", True), ("/my_icon-2.png", True),
                                           ("/biologo.jpg", False), ("/iconografia.jpg", False), ("/silicon.jpg", False)])
def test_logo_names_do_not_catch_ordinary_words(name, refused):
    assert bool(tool.NOT_CONTENT.search(name)) is refused


def test_accents_survive_older_encodings():
    assert "perché" in tool.decode("<p>perché".encode("latin-1"), "text/html; charset=ISO-8859-1")
    assert "perché" in tool.decode('<meta charset="iso-8859-1">perché'.encode("latin-1"), "text/html")
    assert "perché" in tool.decode("perché".encode(), "text/html; charset=nonsense")


@pytest.fixture
def backend(monkeypatch, site):
    """The app's search with a synthetic engine: two pages that share one image, and one hostile title."""
    site.pages["/same.png"] = 200, "image/png", picture()
    for name in ("/a", "/b"):
        site.pages[name] = page("<title>x</title>")
    documents = [{"link": site.base + name, "pagemap": {"cse_image": [{"src": site.base + "/same.png"}]}}
                 for name in ("/a", "/b")]
    module = SimpleNamespace(SEARCH_BACKEND="vertex", asked=[])
    answer = SimpleNamespace(results=[SimpleNamespace(document=SimpleNamespace(derived_struct_data=item))
                                      for item in documents])
    module.get_search_client = lambda location: SimpleNamespace(search=lambda request: answer)

    def search(query, page, rpp, theme=None):
        module.asked.append((theme, query))
        if theme == "ear":
            raise RuntimeError("secret-key")
        found = module.get_search_client("global").search(None).results
        return query, [{"title": "<script>alert(1)</script>Titolo", "snippet": "" if index else "Un <b>testo</b>",
                        "link": item.document.derived_struct_data["link"], "displayed_link": "example.org"}
                       for index, item in enumerate(found)], 2, "none"

    module.search = search
    monkeypatch.setitem(sys.modules, "search_backend", module)
    return module


def test_the_report_counts_images_flags_generic_ones_and_escapes_everything(backend, capsys):
    original = backend.get_search_client
    assert tool.main(["--query", "space=Giove", "--query", "ear=timpano"]) == 0
    output = capsys.readouterr()
    assert backend.asked == [("space", "Giove"), ("ear", "timpano")]
    assert "<td>space: Giove</td><td>2</td><td>2</td><td>2</td><td>1</td>" in output.out
    assert output.out.count("probably generic") == 2 and output.out.count("data:image/jpeg;base64,") == 2
    assert "<script" not in output.out and "Un testo" in output.out
    assert "ear: timpano</td><td colspan=4>Search failed" in output.out
    assert "secret-key" not in output.out + output.err
    assert "2 of 2 pages gave an image" in output.err
    assert backend.get_search_client is original


def test_the_standard_list_covers_every_topic_the_app_can_search(backend, monkeypatch):
    monkeypatch.setattr(tool, "look_up", lambda *args: tool.Finding())
    assert tool.main([]) == 0
    assert {theme for theme, _ in backend.asked} == {"space", "ear", "constellations", "muscles", "practice"}


def test_nothing_to_check_is_reported(backend, capsys):
    assert tool.main(["--query", "ear=timpano"]) == 1
    backend.SEARCH_BACKEND = "pyterrier"
    assert tool.main([]) == 1
    assert capsys.readouterr().out == ""
    with pytest.raises(SystemExit):
        tool.main(["--query", "vulcani"])


def test_it_runs_from_standard_input_as_on_the_server():
    source = (APP_ROOT / "tools" / "preview_source_images.py").read_bytes()
    done = subprocess.run([sys.executable, "-", "--help"], input=source, cwd=APP_ROOT, capture_output=True, timeout=60)
    assert done.returncode == 0 and b"--query" in done.stdout, done.stderr


def test_secure_connections_are_checked_too(site, monkeypatch):
    secure = site.base.replace("http:", "https:")
    monkeypatch.setattr(tool, "web_address", lambda url: True)
    with pytest.raises(tool.Refused, match="SSLError"):  # Reached, but not a trusted site.
        tool.fetch(secure + "/", 1000)
    monkeypatch.setattr(tool, "is_public", lambda address: False)
    with pytest.raises(tool.Refused, match="private address"):
        tool.fetch(secure + "/", 1000)


def test_the_engines_own_answer_type_is_understood():
    from google.cloud import discoveryengine_v1 as discoveryengine

    document = discoveryengine.Document(derived_struct_data={"link": "https://example.org", "pagemap": {
        "cse_image": [{"src": "https://example.org/a.jpg"}], "cse_thumbnail": [{"src": "https://example.org/t.jpg"}]}})
    assert tool.engine_images(dict(document.derived_struct_data)) == (
        ["https://example.org/a.jpg"], ["https://example.org/t.jpg"])
    assert tool.engine_images({}) == ([], [])
