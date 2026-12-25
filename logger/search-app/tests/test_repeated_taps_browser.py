"""A repeated tap while the next page loads is one action in the logs, inside and outside full screen.

Real browser, real student app, synthetic search; storage in a temporary directory.
"""
import re
import sys

import pytest

from tools.check_logs import check_path
from .test_background_upload_browser import saved, search, start, student_site, types_of  # noqa: F401
from .test_editor_browser import until
from .test_student_fullscreen_browser import open_fullscreen, through_fullscreen_intro

# Page loads are held with Playwright routing, which a service worker's own requests bypass.
pytestmark = pytest.mark.no_service_worker
PER_PAGE = 10


class Child:
    """The page the child sees: the tab itself, or the frame inside the full-screen host."""

    def __init__(self, tab, view, root, touch):
        self.tab, self.view, self.root, self.touch = tab, view, root, touch

    def point(self, selector):
        target = self.view.locator(selector).first
        target.scroll_into_view_if_needed()
        self.view.wait_for_timeout(100)
        box = target.bounding_box()
        return box["x"] + min(box["width"] / 2, 20), box["y"] + min(box["height"] / 2, 12)

    def tap(self, *points):
        for point in points:
            (self.tab.touchscreen.tap if self.touch else self.tab.mouse.click)(*point)

    def tap_while_loading(self, address, *points):
        """All taps land before the page they lead to is allowed to load."""
        held = []
        pattern = re.compile(address)
        self.tab.route(pattern, lambda route: held.append(route))
        self.tap(*points)
        assert until(self.view, lambda: held)
        self.view.wait_for_timeout(200)
        self.tab.unroute(pattern)
        for route in held:
            try:
                route.continue_()
            except Exception:  # The browser replaced this request with a later one.
                continue

    def open_page(self, *points):
        self.tap_while_loading(r"/webpage\?", *points)
        self.view.locator("#viewer-back-btn").wait_for()
        self.view.wait_for_load_state("load")

    def back_to_results(self, taps=1):
        self.tap_while_loading(r"/result\?", *[self.point("#viewer-back-btn")] * taps)
        self.view.locator("article.content-section").first.wait_for()
        self.view.wait_for_load_state("load")

    def events(self, kind):
        self.view.evaluate("() => window.studyLogger.sendLogs()")
        return types_of(saved(self.root, "1"), kind)


@pytest.fixture(params=["mouse", "touch", "touch in full screen"])
def child(request, student_site):
    page, base, root = student_site
    sys.modules["search_backend"].search = lambda query, page, rpp, theme=None: (
        query, [{"docid": f"doc-{n}", "title": f"Synthetic result {n}", "snippet": f"Snippet {n}.",
                 "link": f"https://synthetic.invalid/article-{n}", "displayed_link": "synthetic.invalid"}
                for n in range(1, 26)], 25, "none")
    touch = request.param != "mouse"
    if touch:
        context = page.context.browser.new_context(has_touch=True, service_workers="block")
        context.route("https://**", lambda route: route.fulfill(status=200, body="Synthetic external page"))
        page = context.new_page()
    if request.param.endswith("full screen"):
        open_fullscreen(page, base)
        view = page.frames[1]
        view.select_option("#id-box", "1")
        view.click("#continue-btn")
        through_fullscreen_intro(view, base)
        view.fill("#first-answer-text", "Laika")
        view.get_by_role("radio", name="Abbastanza giusta", exact=True).check()
        view.get_by_role("button", name="Conferma", exact=True).click()
        view.click("a#first-answer-search")
        view.wait_for_url("**/search*")
        view.wait_for_load_state("load")
    else:
        view = page
        start(page, base, "1")
    search(view, "api miele")
    return Child(page, view, root, touch)


def test_a_result_tapped_twice_is_opened_once_and_its_results_are_logged_once(child):
    child.open_page(*[child.point("#abstract-link-1")] * 3)
    child.back_to_results()
    assert len(child.events("clickedResult")) == 1
    assert len(child.events("searchResultGenerated")) == PER_PAGE
    # Coming back makes the same result a new choice.
    child.open_page(child.point("#abstract-link-1"))
    child.back_to_results()
    assert len(child.events("clickedResult")) == 2
    assert len(child.events("searchResultGenerated")) == PER_PAGE


def test_a_change_of_mind_is_two_choices_but_one_results_page(child):
    child.open_page(child.point("#abstract-link-1"), child.point("#abstract-link-2"))
    child.back_to_results()
    assert [event["rank"] for event in child.events("clickedResult")] == ["1", "2"]
    assert len(child.events("searchResultGenerated")) == PER_PAGE


def test_back_and_next_page_tapped_twice_are_logged_once(child):
    child.open_page(child.point("#abstract-link-1"))
    child.back_to_results(taps=3)
    assert len(child.events("customBackButtonClicked")) == 1
    following = child.point("li:not(.disabled) a.page-link >> text=Successiva")
    child.tap_while_loading(r"/result\?", following, following)
    child.view.wait_for_url("**page=2**")
    child.view.wait_for_load_state("load")
    assert [event["toPage"] for event in child.events("pageNavigationClicked")] == [2]
    assert len(child.events("searchResultGenerated")) == 2 * PER_PAGE
    for path in child.root.glob("1_*_FULL.log"):
        assert not [message for message in check_path(path)[1] if "tap" in message or "again" in message]


def test_a_greyed_out_page_link_is_not_a_page_change(child):
    child.tap(child.point("li.disabled a.page-link"))
    assert child.events("pageNavigationClicked") == []


def test_a_page_that_does_not_load_can_be_tapped_again(child):
    child.view.evaluate("""() => {
        const real = Date.now;
        window.waitFiveSeconds = () => { Date.now = () => real() + 5000; };
        document.addEventListener('click', event => event.preventDefault());
    }""")
    point = child.point("#abstract-link-1")
    child.tap(point, point)
    assert len(child.events("clickedResult")) == 1
    child.view.evaluate("window.waitFiveSeconds()")
    child.tap(point)
    assert len(child.events("clickedResult")) == 2


def test_only_a_mouse_has_a_cursor_in_the_logs(child):
    host = child.tab
    for _ in range(3):
        host.evaluate("document.fullscreenElement ? document.exitFullscreen() : undefined")
        child.tap(child.point("article.content-section .result-source-line"))
        child.view.wait_for_timeout(200)
    entered = child.events("cursorEnteredSnippet")
    if child.touch:
        assert entered == [] and child.events("cursorLeftSnippet") == []
    else:
        assert entered
