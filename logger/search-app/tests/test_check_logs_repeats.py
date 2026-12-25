"""The read-only checker lists double taps and results pages logged again in logs already collected."""
import json

from tools.check_logs import check_path

BASE = "http://localhost"
RESULT_URL = BASE + "/webpage?url=a"


def event(kind, second, **details):
    return {"type": kind, "timestamp": f"2026-12-02T10:00:{second:06.3f}", "task_number": 1, **details}


def results(second, page="1"):
    return [event("searchResultGenerated", second, query="api", rawQuery="api", sanitizedQuery="api", docid=f"d{rank}",
                  rank=str(rank), page=page, url=f"u{rank}") for rank in (1, 2)]


def click(second, url=RESULT_URL):
    return event("clickedResult", second, query="api", rawQuery="api", sanitizedQuery="api", docid="d1", rank="1",
                 page="1", url="u1", windowLocation=BASE + "/result", navigationUrl=url)


def visit(second):
    return [event("webpageOpened", second, url="u1"),
            event("webpageClosed", second + 1, url="u1", durationMs=1000, exitReason="back-button")]


def back(second):
    return event("customBackButtonClicked", second, fromPageType="webpage", fromURL=RESULT_URL, toURL=BASE + "/result")


def next_page(second, target=BASE + "/result?page=2"):
    return event("pageNavigationClicked", second, query="api", rawQuery="api", sanitizedQuery="api", clicked="Successiva",
                 fromPage=1, toPage=2, targetURL=target)


def warnings_for(tmp_path, *events):
    path = tmp_path / "1_FULL.log"
    text = "".join(json.dumps(item) + "\n" for item in events)
    path.write_text(text, encoding="utf-8")
    found = [message.split(": ", 1)[1] for message in check_path(path)[1]]
    assert path.read_text(encoding="utf-8") == text, "the checker never changes a log"
    return found


def test_a_double_tap_and_the_results_it_logs_again_are_listed(tmp_path):
    found = warnings_for(tmp_path, *results(1), click(3), click(3.2), *visit(4), back(6), *results(7))
    assert found == ["clickedResult probably a repeated tap, 0.200 s after the first",
                     "searchResultGenerated logged again without a new search for page='1'"]


def test_repeated_back_and_page_taps_and_greyed_out_links_are_listed(tmp_path):
    found = warnings_for(tmp_path, back(1), back(1.5), next_page(3), next_page(3.1), next_page(9, target=""))
    assert found == ["customBackButtonClicked probably a repeated tap, 0.500 s after the first",
                     "pageNavigationClicked probably a repeated tap, 0.100 s after the first",
                     "pageNavigationClicked on a greyed-out link, no page change"]


def test_separate_choices_are_not_listed(tmp_path):
    other = BASE + "/webpage?url=b"
    assert warnings_for(tmp_path, *results(1), click(2), click(2.3, other), *visit(3), click(4.5, other), *visit(5),
                        next_page(7), *results(8, "2"), next_page(9, BASE + "/result?page=1"), *results(10)) == []


def test_a_later_tap_or_an_unreadable_time_is_not_called_a_double_tap(tmp_path):
    assert warnings_for(tmp_path, click(1), click(6)) == []
    broken = {**click(2), "timestamp": None}
    assert warnings_for(tmp_path, click(1), broken) == ["bad timestamp format: None"]
