"""
Search backend abstraction for the SOL-logger search-app.

Selects between Google Vertex AI Discovery Engine (default) and a local
PyTerrier service via the SEARCH_BACKEND environment variable.

Expected API_keys.json structure:
    {
      "vertex_ai": {
        "project_number": "425294702501",
        "location": "global",
        "engine_id": "sol-test-2_1776796467056",
        "data_store_id": "datastore-sample_1776796569534",
        "language_code": "it",
        "autocomplete_query_model": "search-history"
      },
      "serp_api": {
        "api_key": "<your-serpapi-key>"
      }
    }

serp_api.api_key is the SerpAPI key used as the autocomplete fallback when
Vertex AI autocomplete fails (and on the pyterrier backend). It is optional;
if absent the fallback is disabled.
SerpAPI autocomplete fallback can be tuned with SERP_AUTOCOMPLETE_HL
(default "it"), SERP_AUTOCOMPLETE_GL (default "it"), and
SERP_AUTOCOMPLETE_CLIENT (default "gws-wiz"); all are wired through
docker-compose.yml and read once at startup. SERP_AUTOCOMPLETE_CLIENT
selects the SerpAPI google_autocomplete client: "gws-wiz" gives
google.com-search-box-style Italian suggestions; set "chrome"/"safari"
for browser-style, "gws-wiz-serp" for the SERP variant, or run with an
explicit empty value (e.g. docker compose run -e SERP_AUTOCOMPLETE_CLIENT=)
to omit the client param entirely.

NOTE: data_store_id and engine_id are different values.
  - engine_id     -> required by SearchService (search)
  - data_store_id -> required by CompletionService (autocomplete)
Both must be present in API_keys.json (or the env vars below).
autocomplete_query_model is optional and defaults to search-history, which
matches Vertex AI Search website data stores.
The vertex Ai or search agent has to be set up on google console.

Each class topic can have its own dataset. Set VERTEX_SPAZIO_ENGINE_ID and
VERTEX_SPAZIO_DATA_STORE_ID, and the same two for ORECCHIO, COSTELLAZIONI and MUSCOLI,
and each run searches the engine of its question set's theme. A theme without its own
engine then fails visibly on the search page: it never answers from another theme's
dataset. With none of these set, every run uses the single engine above, as before.

The practice question before the ID has an engine of its own, on a topic no class
studies: VERTEX_PROVA_ENGINE_ID and VERTEX_PROVA_DATA_STORE_ID. It is kept apart
from the theme engines, so setting it never changes which engine a run searches,
and without it the practice question is skipped rather than searching elsewhere.
"""

import os
import json
import html
import logging
import re
import threading
from functools import cache

import requests
from spellchecker import SpellChecker

from google.cloud import discoveryengine_v1 as discoveryengine
from google.api_core.client_options import ClientOptions

import result_mix

logger = logging.getLogger(__name__)

DEFAULT_AUTOCOMPLETE_QUERY_MODEL = "search-history"
DEFAULT_SERP_AUTOCOMPLETE_HL = "it"
DEFAULT_SERP_AUTOCOMPLETE_GL = "it"
DEFAULT_SERP_AUTOCOMPLETE_CLIENT = "gws-wiz"
VERTEX_AUTOCOMPLETE_TIMEOUT_SECONDS = 0.75
SERP_AUTOCOMPLETE_TIMEOUT_SECONDS = 2
SERP_AUTOCOMPLETE_HL = os.getenv("SERP_AUTOCOMPLETE_HL", DEFAULT_SERP_AUTOCOMPLETE_HL)
SERP_AUTOCOMPLETE_GL = os.getenv("SERP_AUTOCOMPLETE_GL", DEFAULT_SERP_AUTOCOMPLETE_GL)
SERP_AUTOCOMPLETE_CLIENT = os.getenv("SERP_AUTOCOMPLETE_CLIENT", DEFAULT_SERP_AUTOCOMPLETE_CLIENT).strip()
try:
    with open("API_keys.json") as f:
        SERP_API_KEY = json.load(f).get("serp_api", {}).get("api_key")
except (FileNotFoundError, KeyError, json.JSONDecodeError):
    SERP_API_KEY = None


def serp_autocomplete_params(query):
    params = {
        "engine": "google_autocomplete",
        "q": query,
        "api_key": SERP_API_KEY,
        "hl": SERP_AUTOCOMPLETE_HL,
        "gl": SERP_AUTOCOMPLETE_GL,
    }
    if SERP_AUTOCOMPLETE_CLIENT:
        params["client"] = SERP_AUTOCOMPLETE_CLIENT
    return params


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------

def load_vertex_config():
    project = os.getenv('VERTEX_PROJECT_NUMBER')
    location = os.getenv('VERTEX_LOCATION', 'global')
    engine_id = os.getenv('VERTEX_ENGINE_ID')
    data_store_id = os.getenv('VERTEX_DATA_STORE_ID')
    language_code = os.getenv('VERTEX_LANGUAGE_CODE', 'it')
    autocomplete_query_model = os.getenv('VERTEX_AUTOCOMPLETE_QUERY_MODEL')

    config_path = os.path.join(os.path.dirname(__file__), 'API_keys.json')
    if os.path.exists(config_path):
        try:
            with open(config_path) as f:
                cfg = json.load(f).get('vertex_ai', {})
            project = project or cfg.get('project_number')
            location = cfg.get('location', location)
            engine_id = engine_id or cfg.get('engine_id')
            data_store_id = data_store_id or cfg.get('data_store_id')
            language_code = cfg.get('language_code', language_code)
            autocomplete_query_model = (
                autocomplete_query_model
                or cfg.get('autocomplete_query_model')
            )
        except (OSError, ValueError) as e:
            logger.warning("[Vertex Config WARN] Could not load API_keys.json: %s", e)

    autocomplete_query_model = (
        autocomplete_query_model or DEFAULT_AUTOCOMPLETE_QUERY_MODEL
    )

    return (
        project,
        location,
        engine_id,
        data_store_id,
        language_code,
        autocomplete_query_model,
    )


# Theme names come from the caller, which reads them from the frozen question set.
VERTEX_THEME_SETTINGS = {"space": "SPAZIO", "ear": "ORECCHIO", "constellations": "COSTELLAZIONI", "muscles": "MUSCOLI"}


def load_theme_configs(default):
    """Per-theme engines. Project, location, language and model stay shared."""
    configs = {}
    for theme, label in VERTEX_THEME_SETTINGS.items():
        engine_id = os.getenv(f"VERTEX_{label}_ENGINE_ID", "").strip()
        data_store_id = os.getenv(f"VERTEX_{label}_DATA_STORE_ID", "").strip()
        if engine_id or data_store_id:
            configs[theme] = (*default[:2], engine_id, data_store_id, *default[4:])
    return configs


# Not a theme: the practice question's topic is chosen so that no class studies it.
PRACTICE_THEME = "practice"


def load_practice_config(default):
    """The practice question's engine, or None. Both IDs are needed, as a half-set engine cannot search and suggest."""
    engine_id = os.getenv("VERTEX_PROVA_ENGINE_ID", "").strip()
    data_store_id = os.getenv("VERTEX_PROVA_DATA_STORE_ID", "").strip()
    if not (engine_id and data_store_id):
        return None
    return (*default[:2], engine_id, data_store_id, *default[4:])


# ---------------------------------------------------------------------------
# Lazy client factories
# ---------------------------------------------------------------------------

def get_search_client(location):
    client_options = None
    if location and location != "global":
        client_options = ClientOptions(
            api_endpoint=f"{location}-discoveryengine.googleapis.com"
        )
    return discoveryengine.SearchServiceClient(client_options=client_options)


@cache
def get_completion_client(location):
    client_options = None
    if location and location != "global":
        client_options = ClientOptions(
            api_endpoint=f"{location}-discoveryengine.googleapis.com"
        )
    return discoveryengine.CompletionServiceClient(client_options=client_options)


@cache
def get_rank_client():
    return discoveryengine.RankServiceClient()


# ---------------------------------------------------------------------------
# Vertex AI backend
# ---------------------------------------------------------------------------

# Always fetch up to this many results in a single Vertex call. The Flask
# route caches the full list in session and slices client-side, mirroring
# the existing PyTerrier behavior (maxres=100).
VERTEX_MAX_RESULTS = 100


def vertex_search(query, page, rpp, config):
    project, location, engine_id, _data_store_id, language_code = config[:5]

    if not project or not engine_id:
        logger.error("[Vertex Search ERROR] Missing project_number or engine_id in config")
        raise RuntimeError("Vertex search is not configured")

    client = get_search_client(location)

    serving_config = (
        f"projects/{project}/locations/{location}"
        f"/collections/default_collection/engines/{engine_id}"
        f"/servingConfigs/default_search"
    )

    try:
        request = discoveryengine.SearchRequest(
            serving_config=serving_config,
            query=query,
            page_size=VERTEX_MAX_RESULTS,
            offset=0,
            query_expansion_spec=discoveryengine.SearchRequest.QueryExpansionSpec(
                condition=discoveryengine.SearchRequest.QueryExpansionSpec.Condition.AUTO,
            ),
            spell_correction_spec=discoveryengine.SearchRequest.SpellCorrectionSpec(
                mode=discoveryengine.SearchRequest.SpellCorrectionSpec.Mode.SUGGESTION_ONLY,
            ),
            language_code=language_code,
        )
        response = client.search(request)
    except Exception as e:
        # Provider messages may include participant text or credential-bearing URLs.
        logger.error("[Vertex Search ERROR] %s", type(e).__name__)
        raise  # The search page shows its connection error.

    results = []
    total = response.total_size if hasattr(response, "total_size") else 0

    if response.corrected_query:
        logger.debug("Vertex AI returned a corrected query")  # Never log participant text.
        corrected_query = response.corrected_query
        query_correction_source = "vertex"
    else:
        # Empty corrected_query from Vertex = query needs no correction (Vertex
        # failures return early above). Trust it; do NOT run the naive
        # pyspellchecker, which mangles correct-but-rare Italian forms
        # (e.g. "vulcaniche" -> "vulcanica").
        logger.debug("No correction needed from Vertex AI")
        query_correction_source = "none"
        corrected_query = query



    for item in response.results:
        doc_data = dict(item.document.derived_struct_data)
        title = str(doc_data.get("title", ""))
        link = str(doc_data.get("link", ""))

        snippet = ""
        snippets = doc_data.get("snippets")
        if snippets:
            snippet_list = list(snippets)
            if snippet_list:
                snippet_data = dict(snippet_list[0])
                snippet = str(
                    snippet_data.get("htmlSnippet", snippet_data.get("snippet", ""))
                )
        if not snippet:
            snippet = str(doc_data.get("snippet", ""))

        displayed_link = link
        if "://" in link:
            displayed_link = link.split("://", 1)[1].split("/", 1)[0]

        thumbnail = None
        pagemap = doc_data.get("pagemap")
        if pagemap:
            pagemap_dict = dict(pagemap)
            cse_thumb = pagemap_dict.get("cse_thumbnail")
            if cse_thumb:
                thumb_list = list(cse_thumb)
                if thumb_list:
                    thumbnail = str(dict(thumb_list[0]).get("src", ""))

        results.append({
            "title": title,
            "snippet": snippet,
            "link": link,
            "displayed_link": displayed_link,
            "docid": str(item.document.id) if item.document.id else link,
            "thumbnail": thumbnail,
        })

    return corrected_query, results, total, query_correction_source


RANKING_TIMEOUT_SECONDS = 1.5
# A fixed version: Google's default moves to newer models, which could change the scores in the middle of a study.
RANKING_MODEL = "semantic-ranker-default-005"


def vertex_scores(query, results, config):
    """How well each result fits the query, 0 to 1, in the order of `results`; None when the service does not answer.

    Google offers this service only at the location "global". It reads the title and the snippet, not the page."""
    records = [discoveryengine.RankingRecord(id=str(number), title=result["title"],
                                             content=html.unescape(re.sub(r"<[^>]+>", "", result["snippet"])))
               for number, result in enumerate(results)]
    try:
        answer = get_rank_client().rank(discoveryengine.RankRequest(
            ranking_config=f"projects/{config[0]}/locations/global/rankingConfigs/default_ranking_config",
            model=RANKING_MODEL, query=query, records=records, ignore_record_details_in_response=True),
            retry=None, timeout=RANKING_TIMEOUT_SECONDS)
        scores = {int(record.id): record.score for record in answer.records}
        return [scores[number] for number in range(len(results))]
    except Exception as error:
        # Provider messages can include the participant's query or credentials.
        logger.error("[Vertex Ranking ERROR] %s", type(error).__name__)
        return None


def vertex_autocomplete(query, config, max_suggestions=5):
    project, location, _engine_id, data_store_id, _language_code = config[:5]
    autocomplete_query_model = (
        config[5] if len(config) > 5 else DEFAULT_AUTOCOMPLETE_QUERY_MODEL
    )

    if not project or not data_store_id:
        logger.error("[Vertex Autocomplete ERROR] Missing project_number or data_store_id in config")
        return []

    data_store_path = (
        f"projects/{project}/locations/{location}"
        f"/collections/default_collection/dataStores/{data_store_id}"
    )

    try:
        client = get_completion_client(location)
        request = discoveryengine.CompleteQueryRequest(
            data_store=data_store_path,
            query=query,
            query_model=autocomplete_query_model,
            include_tail_suggestions=True,
        )
        response = client.complete_query(request, retry=None, timeout=VERTEX_AUTOCOMPLETE_TIMEOUT_SECONDS)
        # Suggestions are learned from past searches, tests with search operators included: never offer those to a child.
        return [s.suggestion for s in response.query_suggestions
                if s.suggestion.strip() and "site:" not in s.suggestion.lower()][:max_suggestions]
    except Exception as error:
        # SDK failures can include the participant's query or credentials.
        logger.error("[Vertex Autocomplete ERROR] %s", type(error).__name__)
        return []


# ---------------------------------------------------------------------------
# PyTerrier fallback
# ---------------------------------------------------------------------------

PYTERRIER_TIMEOUT_SECONDS = 10


def pyterrier_search(query, page, rpp, db_url="http://search_engine:7002"):
    """Rank with the local PyTerrier service.

    Returns (corrected_query, results, count, correction_source) like vertex_search.
    Raises when the service is unreachable or answers badly, so the participant
    sees the same "could not connect" page as with Vertex instead of a crash.
    """
    corrected_query = spellcheck_query(query)
    response = requests.get(f"{db_url}/ranking", params={"query": query, "rpp": VERTEX_MAX_RESULTS},
                            timeout=PYTERRIER_TIMEOUT_SECONDS)
    response.raise_for_status()
    data = response.json()
    if isinstance(data, dict):
        itemlist = data.get("itemlist", [])
    elif isinstance(data, list):
        itemlist = data
    else:
        itemlist = []
    return corrected_query, itemlist, len(itemlist), "pyspellchecker"


def serp_autocomplete(query, max_suggestions=5):
    if not SERP_API_KEY:
        return []

    try:
        response = requests.get(
            "https://serpapi.com/search.json",
            params=serp_autocomplete_params(query),
            timeout=SERP_AUTOCOMPLETE_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as error:
        # HTTPError can include a URL with the query and API key.
        logger.warning("[SerpAPI Autocomplete ERROR] %s", type(error).__name__)
        return []

    entries = data.get("suggestions") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return []
    values = [entry.get("value") for entry in entries if isinstance(entry, dict)]
    return [value for value in values if isinstance(value, str) and value.strip()][:max_suggestions]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

SEARCH_BACKEND = os.getenv("SEARCH_BACKEND", "vertex").lower()
_vertex_config = load_vertex_config()
_theme_configs = load_theme_configs(_vertex_config)
_practice_config = load_practice_config(_vertex_config)


def practice_engine_status():
    """For the dashboard: is the practice engine set, and is it one a class also searches? No IDs are returned."""
    if SEARCH_BACKEND != "vertex" or _practice_config is None:
        return {"configured": False, "shared_with_theme": False}
    shared = any(config[2] == _practice_config[2] or config[3] == _practice_config[3]
                 for config in (*_theme_configs.values(), _vertex_config))
    return {"configured": True, "shared_with_theme": shared}


def practice_engine_configured():
    return practice_engine_status()["configured"]


def vertex_config_for(theme):
    """Once any theme has its own engine, a run may only search the engine of its theme."""
    if theme == PRACTICE_THEME:
        if _practice_config is None:
            logger.error("[Vertex Config ERROR] No search engine is set for the practice question")
            raise RuntimeError("No search engine is set for the practice question")
        return _practice_config
    if not _theme_configs:
        return _vertex_config
    config = _theme_configs.get(theme)
    if config is None:
        logger.error("[Vertex Config ERROR] No search engine is set for this run's theme")
        raise RuntimeError("No search engine is set for this run's theme")
    return config


def theme_engine_ready(theme):
    """Whether a run of this theme can search: always on a single engine, else only with an engine of its own."""
    return SEARCH_BACKEND != "vertex" or not _theme_configs or theme in _theme_configs


# The child's own search already has its answer by then: wait this much longer for the shortened one.
SHORT_SEARCH_EXTRA_SECONDS = 1.5


def mixed_search(query, page, rpp, config):
    """The child's search and its shortened form, joined (see result_mix). The second one can only add results:
    when it fails or is late, the first one is used alone."""
    short_query = result_mix.shorten(query)
    short_results = []

    def search_short():
        try:
            short_results.append(vertex_search(short_query, page, rpp, config)[1])
        except Exception:  # Already logged by vertex_search, without the participant's text.
            logger.warning("[Vertex Search WARN] The shortened search failed; using the child's own search alone")

    second = threading.Thread(target=search_short, daemon=True) if short_query else None
    if second:
        second.start()
    corrected_query, results, _total, correction_source = vertex_search(query, page, rpp, config)
    if second:
        second.join(SHORT_SEARCH_EXTRA_SECONDS)
    found = short_results[0] if short_results else []
    joined = result_mix.join(results, found, short_query)
    scores = vertex_scores(query, joined, config) if result_mix.MODE == "ranked" and joined else None
    # Without scores the results are only balanced, and the logs say so.
    mixed = result_mix.balance(joined) if scores is None else result_mix.rank(result_mix.add_scores(joined, scores))
    return corrected_query, mixed, len(mixed), correction_source


def search(query, page, rpp, theme=None):
    if SEARCH_BACKEND == "vertex":
        find = vertex_search if result_mix.MODE == "off" else mixed_search
        return find(query, page, rpp, vertex_config_for(theme))
    return pyterrier_search(query, page, rpp)


def autocomplete(query, theme=None):
    """Return (suggestions, source), preserving the source labels in study logs."""
    if SEARCH_BACKEND == "vertex":
        suggestions = vertex_autocomplete(query, vertex_config_for(theme))
        if suggestions:
            return suggestions, "vertex"
        source = "SERP_API"
    else:
        source = "pyterrier"
    suggestions = serp_autocomplete(query)
    return suggestions, source if suggestions else "none"

spell = SpellChecker(language='it')
def spellcheck_query(cleaned_query):

    words = spell.split_words(cleaned_query)
    misspelled = spell.unknown(words)
    corrected_query = ''

    for word in words:
        if word in misspelled:
            corrected_word = spell.correction(word)
            if corrected_word is not None:
                word = corrected_word
        corrected_query += word
        corrected_query += ' '
        
    return corrected_query.strip()


def autocomplete_query_model():
    if SEARCH_BACKEND == "vertex":
        return (
            _vertex_config[5]
            if len(_vertex_config) > 5
            else DEFAULT_AUTOCOMPLETE_QUERY_MODEL
        )
    return None
