"""Every search logs its results once, and nothing that is not a search is logged as one.

Real browser, real student app, synthetic search; storage in a temporary directory.
"""
import re
import sys

import pytest

from .test_background_upload_browser import saved, start, student_site, types_of  # noqa: F401
from .test_editor_browser import until

# Requests are watched and held with Playwright routing, which a service worker's own requests bypass.
pytestmark = pytest.mark.no_service_worker
PER_PAGE = 10


@pytest.fixture
def child(student_site):
    page, base, root = student_site
    sys.modules["search_backend"].search = lambda query, page, rpp, theme=None: (
        query, [{"docid": f"doc-{n}", "title": f"Synthetic result {n}", "snippet": f"Snippet {n}.",
                 "link": f"https://synthetic.invalid/article-{n}", "displayed_link": "synthetic.invalid"}
                for n in range(1, 26)], 25, "none")
    start(page, base, "1")
    return page, root


def events(child, kind):
    page, root = child
    page.wait_for_load_state("load")
    page.evaluate("() => window.studyLogger.sendLogs()")
    return types_of(saved(root, "1"), kind)


def results_logged(child):
    """The results pages in the log, in order: words searched and page number."""
    first = [event for event in events(child, "searchResultGenerated") if event["rank"] == "1"]
    assert len(events(child, "searchResultGenerated")) == PER_PAGE * len(first)
    return [(event["query"], str(event["page"])) for event in first]


def search(page, query):
    page.fill("#search-box", query)
    follow(page, "#submit-box")


def follow(page, selector):
    with page.expect_navigation(wait_until="load"):
        page.click(selector)
    page.wait_for_selector("article.content-section")


def test_the_same_words_searched_again_log_their_results_again(child):
    page, _ = child
    search(page, "api")
    follow(page, "a.page-link >> text=Successiva")
    search(page, "vespe")
    search(page, "api")
    follow(page, "a.page-link >> text=Successiva")
    assert results_logged(child) == [("api", "1"), ("api", "2"), ("vespe", "1"), ("api", "1"), ("api", "2")]


def test_going_back_or_reloading_does_not_log_the_results_again(child):
    page, _ = child
    search(page, "api")
    search(page, "vespe")
    page.reload(wait_until="load")
    follow(page, "#serp-back-btn")
    assert page.input_value("#search-box") == "api"
    follow(page, "a.page-link >> text=Successiva")
    follow(page, "#serp-back-btn")
    page.reload(wait_until="load")
    assert results_logged(child) == [("api", "1"), ("vespe", "1"), ("api", "2")]


@pytest.mark.parametrize("typed", ["", "   "])
@pytest.mark.parametrize("after_a_search", [False, True])
def test_an_empty_search_shows_a_message_and_is_not_logged(child, typed, after_a_search):
    page, _ = child
    if after_a_search:
        search(page, "api")
    sent = []
    page.on("request", lambda request: sent.append(request) if request.is_navigation_request() else None)
    message = page.locator(".search-error-message")
    page.fill("#search-box", typed)
    assert message.is_hidden()
    page.click("#submit-box")
    message.wait_for()
    page.press("#search-box", "Enter")
    page.wait_for_timeout(400)
    assert sent == [] and message.inner_text().strip() == "Inserisci una domanda prima di cercare."
    assert "is-pending" in page.get_attribute("#nav-loader", "class"), "the loading screen is waiting for a page"
    assert page.locator("article.content-section").count() == (PER_PAGE if after_a_search else 0)
    page.fill("#search-box", "vespe")
    assert message.is_hidden()
    search(page, "vespe")
    searches = ["api", "vespe"] if after_a_search else ["vespe"]
    assert [event["query"] for event in events(child, "querySubmitted")] == searches
    assert results_logged(child) == [(query, "1") for query in searches]


def test_a_space_after_a_word_does_not_log_its_suggestions_twice(child):
    page, _ = child
    asked = []

    def suggest(route):
        asked.append(route.request.url.split("query=")[1])
        route.fulfill(json={"suggestions": ["api nere", "api regine"], "source": "synthetic"})

    page.route("**/autocomplete?**", suggest)
    shown = page.locator("#query-suggestions li")
    page.click("#search-box")
    page.keyboard.type("api")
    shown.first.wait_for()
    page.keyboard.press("ArrowDown")
    page.keyboard.type(" ")
    page.wait_for_timeout(500)
    assert shown.first.is_visible() and shown.first.get_attribute("aria-selected") == "false"
    assert asked == ["api"] and len(events(child, "autocompleteSuggestionsShown")) == 1
    page.keyboard.type("n")
    assert until(page, lambda: len(asked) == 2)
    # Closed and shown again is a second time on screen.
    shown.first.wait_for()
    page.keyboard.press("Escape")
    page.keyboard.type(" ")
    assert until(page, lambda: len(asked) == 3)
    shown.first.wait_for()
    assert [event["query"] for event in events(child, "autocompleteSuggestionsShown")] == ["api", "api n", "api n"]


def test_a_tap_is_logged_although_an_outside_server_does_not_answer(child):
    page, _ = child
    held = []
    page.route(re.compile("^https://"), lambda route: held.append(route) if route.request.resource_type == "script"
               else route.fulfill(body="Synthetic external page"))
    page.fill("#search-box", "api")
    page.click("#submit-box", no_wait_after=True)
    page.locator("#abstract-link-1").wait_for()
    page.wait_for_timeout(300)
    page.locator("#abstract-link-1").click(no_wait_after=True)
    page.wait_for_url("**/webpage?**", wait_until="commit")
    page.locator("#viewer-back-btn").wait_for()
    assert held == []
    assert len(events(child, "clickedResult")) == 1 and results_logged(child) == [("api", "1")]
