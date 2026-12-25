"""Show which image and text each source would give, before images are added to the results page.

Read-only: it searches the real engines, opens the pages found and writes one HTML report to
standard output. It saves nothing on the server and prints no IDs or keys. Run it outside class
time, from the logger folder on the server. The file need not be part of the deployed version:

    docker compose exec -T search_app python - < preview_source_images.py > source-images.html

Other searches, as topic=words (topics: space, ear, constellations, muscles, practice):

    ... python - --query "space=anelli di Saturno" --query "ear=timpano" < preview_source_images.py > ...
"""
import argparse
import base64
import collections
import concurrent.futures
import dataclasses
import html
import io
import ipaddress
import os
import re
import sys
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from PIL import Image, ImageOps
from requests.adapters import HTTPAdapter
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool

# Read from standard input there is no file path: the container's working folder is the app.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]) if "__file__" in globals() else os.getcwd())

QUERIES = {
    "space": ("Giove satelliti", "Laika cane nello spazio", "che cosa sono le galassie"),
    "ear": ("come funziona l'orecchio", "timpano", "perché abbiamo due orecchie"),
    "constellations": ("costellazione Orsa Maggiore", "stella polare", "come si chiamano le costellazioni"),
    "muscles": ("muscoli del corpo", "come funzionano i muscoli", "muscolo cuore"),
    "practice": ("vulcano eruzione", "tipi di eruzione vulcanica"),
}
# A plain client name: the sites learn nothing about the study.
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; ImagePreview/1.0)", "Accept-Language": "it"}
TIMEOUT = (4, 5)
TOTAL_SECONDS = 12
MAX_REDIRECTS = 4
PAGE_BYTES = 1_500_000
IMAGE_BYTES = 8_000_000
MAX_PIXELS = 40_000_000
MIN_SHORT_SIDE, MIN_LONG_SIDE, MAX_RATIO = 120, 200, 3
ARTICLE_IMAGES = 4
IMAGE_FORMATS = ("JPEG", "PNG", "WEBP", "GIF")
NOT_CONTENT = re.compile(r"(?<![a-z])(logo|favicon|icon|placeholder|avatar|sprite|banner)s?(?![a-z])", re.IGNORECASE)


class Refused(Exception):
    """A page or image that is not used. The text is a fixed reason, safe to show."""


# -- Fetching: public web addresses only, checked on the open connection ---------------------

def is_public(address):
    ip = ipaddress.ip_address(address.split("%", 1)[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_global and not ip.is_multicast


class _PublicOnly:
    """Checks the address actually connected to, before anything is sent: a name that resolves
    differently a moment later, or a redirect, cannot reach the server's own network."""

    def _new_conn(self):
        sock = super()._new_conn()
        if not is_public(sock.getpeername()[0]):
            sock.close()
            raise Refused("private address")
        return sock


class _HTTP(_PublicOnly, HTTPConnection):
    pass


class _HTTPS(_PublicOnly, HTTPSConnection):
    pass


class _HTTPPool(HTTPConnectionPool):
    ConnectionCls = _HTTP


class _HTTPSPool(HTTPSConnectionPool):
    ConnectionCls = _HTTPS


class PublicAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {"http": _HTTPPool, "https": _HTTPSPool}


def web_address(url):
    try:
        parts = urlsplit(url)
        return parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port in (None, 80, 443)
    except ValueError:
        return False


def fetch(url, limit, *, cut=False):
    """(body, content type, final address). `cut` keeps the start of a longer body instead of refusing it."""
    deadline = time.monotonic() + TOTAL_SECONDS
    with requests.Session() as client:
        client.trust_env = False
        client.headers.update(HEADERS)
        client.mount("http://", PublicAdapter())
        client.mount("https://", PublicAdapter())
        try:
            for _ in range(MAX_REDIRECTS + 1):
                if not web_address(url):
                    raise Refused("address not allowed")
                with client.get(url, stream=True, allow_redirects=False, timeout=TIMEOUT) as response:
                    if response.is_redirect:
                        url = urljoin(url, response.headers["location"])
                        continue
                    if response.status_code != 200:
                        raise Refused(f"the site answered {response.status_code}")
                    body = bytearray()
                    for chunk in response.iter_content(32_768):
                        body += chunk
                        if time.monotonic() > deadline:
                            raise Refused("too slow")
                        if len(body) > limit:
                            if cut:
                                break
                            raise Refused("file too large")
                    return bytes(body[:limit]), response.headers.get("content-type", ""), url
        except (requests.RequestException, ValueError) as error:
            raise Refused(f"no connection ({type(error).__name__})") from None
    raise Refused("too many redirects")


# -- Reading a page --------------------------------------------------------------------------

class PageReader(HTMLParser):
    """The image and description a site chose for its page, and the pictures inside the article."""

    def __init__(self):
        super().__init__()
        self.meta, self.images, self.depth = {}, [], 0

    def handle_starttag(self, tag, attrs):
        attrs = {name: value or "" for name, value in attrs}
        if tag in ("article", "main"):
            self.depth += 1
        elif tag == "meta":
            name = (attrs.get("property") or attrs.get("name") or "").lower()
            if attrs.get("content"):
                self.meta.setdefault(name, attrs["content"].strip())
        elif tag == "img" and self.depth and len(self.images) < ARTICLE_IMAGES:
            source = attrs.get("src", "")
            if not source or source.startswith("data:"):
                source = attrs.get("data-src", "")
            sizes = [int(attrs[side]) for side in ("width", "height") if attrs.get(side, "").isdecimal()]
            if source and not any(size < MIN_SHORT_SIDE for size in sizes):
                self.images.append(source)

    def handle_endtag(self, tag):
        if tag in ("article", "main") and self.depth:
            self.depth -= 1


def decode(body, content_type):
    declared = (re.search(r"charset=[\"']?([\w-]+)", content_type, re.IGNORECASE)
                or re.search(r"<meta[^>]+charset=[\"']?([\w-]+)", body[:4096].decode("ascii", "ignore"), re.IGNORECASE))
    try:
        return body.decode(declared.group(1) if declared else "utf-8", "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


def read_page(url):
    body, content_type, final = fetch(url, PAGE_BYTES, cut=True)
    if "html" not in content_type.lower():
        raise Refused("not a web page")
    reader = PageReader()
    reader.feed(decode(body, content_type))
    meta = reader.meta
    chosen = [meta[name] for name in ("og:image:secure_url", "og:image", "twitter:image") if meta.get(name)]
    description = meta.get("og:description") or meta.get("description") or ""
    try:
        return ([urljoin(final, address) for address in chosen],
                [urljoin(final, address) for address in reader.images], description)
    except ValueError:
        raise Refused("malformed image address") from None


# -- Checking an image -----------------------------------------------------------------------

def clean_image(body):
    """A small JPEG drawn again from the pixels, so nothing else in the file is kept."""
    try:
        with Image.open(io.BytesIO(body), formats=IMAGE_FORMATS) as source:
            width, height = source.size
            if width * height > MAX_PIXELS:
                raise Refused("picture too large")
            if min(width, height) < MIN_SHORT_SIDE or max(width, height) < MIN_LONG_SIDE:
                raise Refused("picture too small")
            if max(width, height) > MAX_RATIO * min(width, height):
                raise Refused("banner shape")
            picture = ImageOps.exif_transpose(source).convert("RGBA")
    except Refused:
        raise
    except Exception:  # Pillow raises many kinds of error on damaged or hostile files.
        raise Refused("not a usable picture") from None
    picture.thumbnail((640, 480))
    flat = Image.new("RGB", picture.size, "white")
    flat.paste(picture, mask=picture)
    target = io.BytesIO()
    flat.save(target, "JPEG", quality=80)
    return target.getvalue()


def usable_image(url):
    if NOT_CONTENT.search(urlsplit(url).path):
        raise Refused("logo, icon or banner")
    return clean_image(fetch(url, IMAGE_BYTES)[0])


@dataclasses.dataclass
class Finding:
    image: bytes | None = None
    origin: str = ""
    description: str = ""
    refused: list = dataclasses.field(default_factory=list)


def look_up(link, named, thumbnail):
    """Try the engine's image, the page's own preview image, the article's pictures, then the engine's thumbnail."""
    finding = Finding()
    chosen, inside = [], []
    try:
        chosen, inside, finding.description = read_page(link)
    except Refused as reason:
        finding.refused.append(f"page: {reason}")
    tried = set()
    for origin, addresses in (("Vertex AI image", named), ("page preview image", chosen),
                              ("picture in the article", inside), ("Vertex AI thumbnail", thumbnail)):
        for address in addresses:
            if address in tried:
                continue
            tried.add(address)
            try:
                finding.image, finding.origin = usable_image(address), origin
                return finding
            except (Refused, ValueError) as reason:
                finding.refused.append(f"{origin}: {reason if isinstance(reason, Refused) else 'malformed address'}")
    return finding


# -- Searching -------------------------------------------------------------------------------

def engine_images(document):
    """The image addresses Vertex AI returned with a result: (full images, thumbnails)."""
    pagemap = dict(document.get("pagemap") or {})

    def addresses(kind):
        return [str(dict(entry).get("src", "")) for entry in list(pagemap.get(kind) or []) if dict(entry).get("src")]
    return addresses("cse_image"), addresses("cse_thumbnail")


def search(backend, theme, query, count):
    """The app's own search, also keeping the image addresses that its results page does not use."""
    answers = []
    make_client = backend.get_search_client

    def recording_client(location):
        client = make_client(location)

        class Recorder:
            @staticmethod
            def search(request):
                answers.append(client.search(request))
                return answers[-1]
        return Recorder

    backend.get_search_client = recording_client
    try:
        _, results, _, _ = backend.search(query, 1, count, theme=theme)
    finally:
        backend.get_search_client = make_client
    images = {}
    for item in answers[0].results if answers else ():
        document = dict(item.document.derived_struct_data)
        images[str(document.get("link", ""))] = engine_images(document)
    return [(result, *images.get(result["link"], ([], []))) for result in results[:count]]


# -- The report ------------------------------------------------------------------------------

STYLE = """body{font:16px/1.5 system-ui,sans-serif;margin:24px auto;max-width:1100px;padding:0 16px;color:#111827}
article{display:grid;grid-template-columns:260px 1fr;gap:20px;padding:16px 0;border-top:1px solid #d7dce5}
img{width:260px;border-radius:10px}.none{background:#f3f4f6;border-radius:10px;padding:40px 12px;text-align:center}
h3{margin:0}p{margin:6px 0}small{color:#4b5563}.warn{color:#9a3412;font-weight:600}
table{border-collapse:collapse}td,th{border:1px solid #d7dce5;padding:6px 12px;text-align:left}"""


def plain(text):
    return html.unescape(re.sub(r"<[^>]+>", "", str(text or ""))).strip()


def card(result, finding, repeated):
    link = result["link"]
    title = html.escape(plain(result["title"]) or link)
    if web_address(link):
        title = f'<a href="{html.escape(link)}" rel="noreferrer noopener" target="_blank">{title}</a>'
    if finding.image:
        data = base64.b64encode(finding.image).decode()
        picture = f'<img alt="" src="data:image/jpeg;base64,{data}">'
    else:
        picture = '<div class="none">No image</div>'
    lines = [f"<h3>{title}</h3>", f"<small>{html.escape(str(result.get('displayed_link', '')))}</small>",
             f"<p><b>Text shown:</b> {html.escape(plain(result['snippet'])) or '<i>none</i>'}</p>"]
    if finding.description:
        lines.append(f"<p><b>Site's description:</b> {html.escape(plain(finding.description)[:400])}</p>")
    if finding.image:
        lines.append(f"<p><small>From: {html.escape(finding.origin)}</small></p>")
    if repeated:
        lines.append('<p class="warn">The same image is used by other pages: probably generic.</p>')
    if finding.refused:
        lines.append(f"<p><small>Not used: {html.escape('; '.join(finding.refused))}</small></p>")
    return f"<article><div>{picture}</div><div>{''.join(lines)}</div></article>"


def report(searches, findings):
    """`searches`: (theme, query, results or None when the search failed)."""
    pages_by_image = collections.Counter(finding.image for finding in findings.values() if finding.image)
    rows, sections = [], []
    for theme, query, results in searches:
        name = f"{html.escape(theme)}: {html.escape(query)}"
        if results is None:
            rows.append(f"<tr><td>{name}</td><td colspan=4>Search failed</td></tr>")
            continue
        found = [findings[result["link"]] for result, *_ in results]
        repeated = [bool(item.image) and pages_by_image[item.image] > 1 for item in found]
        rows.append(f"<tr><td>{name}</td><td>{len(found)}</td><td>{sum(bool(item.image) for item in found)}</td>"
                    f"<td>{sum(repeated)}</td><td>{sum(not plain(result['snippet']) for result, *_ in results)}</td></tr>")
        cards = [card(result, item, again) for (result, *_), item, again in zip(results, found, repeated, strict=True)]
        sections.append(f"<h2>{name}</h2>{''.join(cards)}")
    return ("<!DOCTYPE html><html lang=en><meta charset=utf-8>"
            "<meta http-equiv=Content-Security-Policy content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'\">"
            f"<title>Source images</title><style>{STYLE}</style><h1>Source images</h1>"
            "<table><tr><th>Search<th>Results<th>With an image<th>Image shared with other pages<th>Without text</tr>"
            f"{''.join(rows)}</table>{''.join(sections)}</html>")


def wanted_query(value):
    theme, separator, query = value.partition("=")
    if theme not in QUERIES or not separator or not query.strip():
        raise argparse.ArgumentTypeError(f"write it as topic=words, with a topic from {', '.join(QUERIES)}")
    return theme, query.strip()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Report the image and text each source would give.")
    parser.add_argument("--query", action="append", type=wanted_query, metavar="TOPIC=WORDS",
                        help="search this instead of the standard list; can be repeated")
    parser.add_argument("--results", type=int, default=10, choices=range(1, 31), metavar="1-30")
    options = parser.parse_args(argv)
    import search_backend  # After the options, so that --help works without the app's settings.

    if search_backend.SEARCH_BACKEND != "vertex":
        print("The search backend is not Vertex AI: nothing to check.", file=sys.stderr)
        return 1
    searches = []
    for theme, query in options.query or [(theme, query) for theme, queries in QUERIES.items() for query in queries]:
        try:
            results = search(search_backend, theme, query, options.results)
        except Exception as error:  # Provider messages can contain credentials: name the type only.
            print(f"{theme}: search failed ({type(error).__name__})", file=sys.stderr)
            results = None
        searches.append((theme, query, results))
    pages = {result["link"]: (named, thumbnail)
             for _, _, results in searches for result, named, thumbnail in results or ()}
    if not pages:
        print("No results to check.", file=sys.stderr)
        return 1
    print(f"Opening {len(pages)} pages...", file=sys.stderr)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        findings = dict(zip(pages, pool.map(lambda link: look_up(link, *pages[link]), pages), strict=True))
    sys.stdout.write(report(searches, findings))
    print(f"Done: {sum(bool(item.image) for item in findings.values())} of {len(pages)} pages gave an image.",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
