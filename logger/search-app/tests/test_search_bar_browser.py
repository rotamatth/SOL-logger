"""The search row: "Cerca" right after the bar, the ✕ only while there is something to clear, all centred."""
from urllib.parse import urljoin

from .progress_helpers import through_intro
from .test_background_upload_browser import student_site  # noqa: F401 - fixture
from .test_student_fullscreen_browser import open_fullscreen
from .test_student_navigation_browser import student_browser  # noqa: F401 - fixture

ROW = """() => {
    const box = element => element.getBoundingClientRect();
    const form = document.getElementById('search-bar');
    const input = box(document.getElementById('search-box'));
    const submit = box(document.getElementById('submit-box'));
    const help = document.getElementById('task-help-btn');
    const clear = document.getElementById('clear-search-btn');
    const area = box(form.parentElement);
    return {left: help ? box(help).left : input.left, right: submit.right, inputRight: input.right,
            submitLeft: submit.left, clear: getComputedStyle(clear).display === 'none' ? null : box(clear).toJSON(),
            areaLeft: area.left, areaRight: area.right};
}"""


def centred(row):
    return abs((row["left"] - row["areaLeft"]) - (row["areaRight"] - row["right"])) <= 2


def test_cerca_sits_after_the_bar_and_the_clear_button_takes_room_only_when_needed(student_browser):
    page = student_browser
    page.fill("#search-box", "")
    empty = page.evaluate(ROW)
    assert empty["clear"] is None and centred(empty)
    assert 0 <= empty["submitLeft"] - empty["inputRight"] <= 20, "Cerca is not next to the bar"
    page.fill("#search-box", "fasi della luna")
    typed = page.evaluate(ROW)
    assert typed["clear"] is not None and centred(typed)
    assert typed["inputRight"] <= typed["clear"]["left"] and typed["clear"]["right"] <= typed["submitLeft"]
    assert abs(typed["left"] - empty["left"]) <= 1 and abs(typed["right"] - empty["right"]) <= 1
    page.click("#clear-search-btn")
    assert page.evaluate(ROW)["clear"] is None and page.input_value("#search-box") == ""


def test_search_bar_stays_above_the_tablet_keyboard(student_browser):
    page = student_browser
    page.set_viewport_size({"width": 1024, "height": 768})
    page.goto(urljoin(page.url, "/search?home=1"))
    page.evaluate("document.fonts.ready.then(() => true)")
    field = page.locator("#search-box")
    field.fill("fasi della luna")
    bar = page.locator("#search-bar")
    original_top = bar.bounding_box()["y"]
    assert original_top > 340

    # Emulate a keyboard that shrinks only the visible part of the page.
    page.evaluate("""() => {
        Object.defineProperty(visualViewport, 'height', {configurable: true, value: 340});
        visualViewport.dispatchEvent(new Event('resize'));
    }""")
    page.wait_for_function("document.querySelector('#search-bar').getBoundingClientRect().bottom <= 340", timeout=5000)
    assert field.input_value() == "fasi della luna"
    assert field.evaluate("input => document.activeElement === input")

    page.evaluate("""() => {
        delete visualViewport.height;
        visualViewport.dispatchEvent(new Event('resize'));
    }""")
    page.wait_for_function(
        "top => Math.abs(document.querySelector('#search-bar').getBoundingClientRect().top - top) < 1",
        arg=original_top,
        timeout=5000,
    )


def test_search_bar_uses_the_host_viewport_in_the_fullscreen_frame(student_site):
    page, base, _ = student_site
    page.set_viewport_size({"width": 1024, "height": 768})
    frame = open_fullscreen(page, base)
    frame.locator("#id-box").select_option("1")
    frame.locator("#continue-btn").click()
    child = page.frames[1]
    through_intro(child)
    child.fill("#first-answer-text", "Laika")
    child.get_by_role("radio", name="Abbastanza giusta", exact=True).check()
    child.get_by_role("button", name="Conferma", exact=True).click()
    child.locator("#first-answer-search").click()
    child.wait_for_url("**/search*")
    child.wait_for_load_state("load")
    child.evaluate("document.fonts.ready.then(() => true)")

    field = child.locator("#search-box")
    field.fill("fasi della luna")
    bar = child.locator("#search-bar")
    original_top = bar.bounding_box()["y"]
    child_height = child.evaluate("visualViewport.height")
    assert original_top > 340

    page.evaluate("""() => {
        Object.defineProperty(visualViewport, 'height', {configurable: true, value: 340});
        visualViewport.dispatchEvent(new Event('resize'));
    }""")
    assert child.evaluate("visualViewport.height") == child_height
    child.wait_for_function("""() => {
        const frameTop = frameElement.getBoundingClientRect().top;
        const button = document.querySelector('#submit-box').getBoundingClientRect();
        const input = document.querySelector('#search-box').getBoundingClientRect();
        return frameTop + Math.max(button.bottom, input.bottom) <= parent.visualViewport.height;
    }""", timeout=5000)
    assert field.input_value() == "fasi della luna"
    assert field.evaluate("input => document.activeElement === input")

    page.evaluate("""() => {
        delete visualViewport.height;
        visualViewport.dispatchEvent(new Event('resize'));
    }""")
    child.wait_for_function("""top => {
        const frameTop = frameElement.getBoundingClientRect().top;
        const barTop = document.querySelector('#search-bar').getBoundingClientRect().top;
        return Math.abs(frameTop + barTop - top) < 1;
    }""", arg=original_top, timeout=5000)
