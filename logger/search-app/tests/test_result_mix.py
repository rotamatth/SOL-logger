"""SEARCH_RESULT_MIX: one source must not fill the page, and off must change nothing."""
import logging
import threading
from types import SimpleNamespace

import pytest

import result_mix

from .test_backend_privacy import CONFIG, backend  # noqa: F401

QUESTION = "quali sono i 3 ossicini dentro l'orecchio"
SHORT = "3 ossicini orecchio"


def page(link):
    return {"link": link, "docid": link, "title": link, "snippet": ""}


def junior(*numbers):
    return [page(f"https://www.focusjunior.it/{number}") for number in numbers]


def links(results):
    return [result["link"] for result in results]


@pytest.mark.parametrize(("query", "expected"), [
    (QUESTION, SHORT), ("Come si chiamano i satelliti di Giove?", "satelliti Giove"),
    ("perché il cielo è blu", "cielo blu"), ("ossicini orecchio", None), ("come si fa", None), ("?!", None)])
def test_a_question_is_reduced_to_its_important_words(query, expected):
    assert result_mix.shorten(query) == expected


def test_sites_are_told_apart():
    assert result_mix.site("https://it.wikipedia.org/wiki/Braccio") == "wikipedia.org"
    assert result_mix.site("https://uno.altervista.org/a") != result_mix.site("https://due.altervista.org/a")
    assert result_mix.site("http://[broken") == result_mix.site("") == ""


def test_joined_pages_appear_once_and_remember_both_places():
    a, b, c = (page(f"https://{name}.it/") for name in "abc")
    joined = result_mix.join([a, b], [b, c], "short")
    assert links(joined) == links([a, b, c])
    assert joined[1]["mix"] == {"mode": "balanced", "originalPlace": 2, "shortPlace": 1, "shortQuery": "short"}
    assert joined[2]["mix"]["originalPlace"] is None
    assert "mix" not in a


def test_a_limited_site_keeps_two_pages_in_their_places():
    others = [page(f"https://site{number}.it/") for number in range(6)]
    mixed = result_mix.balance([*junior(1), *others, *junior(2, 3, 4)])
    assert links(mixed)[0] == "https://www.focusjunior.it/1"
    assert sum("focusjunior" in link for link in links(mixed)) == 2 and len(mixed) == 8


def test_a_limited_site_fills_a_nearly_empty_page_up_to_five():
    assert links(result_mix.balance([*junior(1, 2, 3, 4, 5, 6), page("https://a.it/")])) == [
        "https://www.focusjunior.it/1", "https://a.it/", *links(junior(2, 3, 4))]
    assert len(result_mix.balance(junior(1, 2, 3))) == 3
    assert result_mix.balance([]) == []


def test_another_site_gets_three_pages_while_others_wait_and_nothing_is_lost():
    wiki = [page(f"https://it.wikipedia.org/{number}") for number in range(6)]
    others = [page(f"https://site{number}.it/") for number in range(3)]
    mixed = links(result_mix.balance([*wiki, *others]))
    assert sum("wikipedia" in link for link in mixed[:6]) == 3
    assert sorted(mixed) == sorted(links([*wiki, *others]))


def test_settings_are_read_strictly():
    assert result_mix.read_mode(None) == result_mix.read_mode(" OFF ") == "off"
    assert result_mix.read_sites("www.Focusjunior.it, a.it,") == {"focusjunior.it", "a.it"}
    with pytest.raises(ValueError, match="SEARCH_RESULT_MIX"):
        result_mix.read_mode("balancd")


def engine(monkeypatch, backend, answers):
    """An engine that answers each query from `answers`: a list of links, or an error to raise."""
    calls = []

    def search(request):
        calls.append(request.query)
        answer = answers[request.query]
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(corrected_query="", total_size=len(answer), results=[SimpleNamespace(
            document=SimpleNamespace(id="", derived_struct_data={"link": link, "title": link})) for link in answer])

    monkeypatch.setattr(backend, "get_search_client", lambda location: SimpleNamespace(search=search))
    return calls


def test_off_shows_the_engine_list_unchanged(backend, monkeypatch):
    answer = [f"https://www.focusjunior.it/{number}" for number in range(12)]
    calls = engine(monkeypatch, backend, {QUESTION: answer})
    assert backend.result_mix.MODE == "off"
    _, results, total, _ = backend.search(QUESTION, 1, 10)
    assert links(results) == answer and total == 12 and calls == [QUESTION]
    assert not any("mix" in result for result in results)


def test_balanced_adds_the_pages_that_the_long_question_missed(backend, monkeypatch):
    monkeypatch.setattr(backend.result_mix, "MODE", "balanced")
    calls = engine(monkeypatch, backend, {QUESTION: ["https://a.it/", *links(junior(1, 2, 3))],
                                          SHORT: [f"https://site{number}.it/" for number in range(5)]})
    corrected, results, total, source = backend.search(QUESTION, 1, 10)
    assert sorted(calls) == sorted([QUESTION, SHORT])
    assert corrected == QUESTION and source == "none" and total == len(results) == 8
    assert results[0]["link"] == "https://a.it/"


def test_keywords_are_searched_once(backend, monkeypatch):
    monkeypatch.setattr(backend.result_mix, "MODE", "balanced")
    calls = engine(monkeypatch, backend, {"ossicini orecchio": ["https://a.it/"]})
    assert backend.search("ossicini orecchio", 1, 10)[2] == 1 and calls == ["ossicini orecchio"]


def test_a_failed_second_search_keeps_the_first_and_logs_no_query(backend, monkeypatch, caplog):
    monkeypatch.setattr(backend.result_mix, "MODE", "balanced")
    engine(monkeypatch, backend, {QUESTION: ["https://a.it/"], SHORT: RuntimeError(f"refused {SHORT}")})
    with caplog.at_level(logging.DEBUG, logger=backend.__name__):
        assert links(backend.search(QUESTION, 1, 10)[1]) == ["https://a.it/"]
    assert "shortened search failed" in caplog.text and "ossicini" not in caplog.text


def test_a_failed_first_search_still_shows_the_connection_error(backend, monkeypatch):
    monkeypatch.setattr(backend.result_mix, "MODE", "balanced")
    engine(monkeypatch, backend, {QUESTION: RuntimeError("down"), SHORT: ["https://a.it/"]})
    with pytest.raises(RuntimeError, match="down"):
        backend.search(QUESTION, 1, 10)


def test_a_late_second_search_is_not_waited_for(backend, monkeypatch):
    monkeypatch.setattr(backend.result_mix, "MODE", "balanced")
    monkeypatch.setattr(backend, "SHORT_SEARCH_EXTRA_SECONDS", 0.05)
    release = threading.Event()

    def find(query, page_number, rpp, config):
        if query == SHORT:
            release.wait(10)
        return query, [page(f"https://{'late' if query == SHORT else 'a'}.it/")], 1, "none"

    monkeypatch.setattr(backend, "vertex_search", find)
    try:
        assert links(backend.search(QUESTION, 1, 10)[1]) == ["https://a.it/"]
    finally:
        release.set()


def test_a_suggestion_with_a_search_operator_is_never_offered(backend, monkeypatch):
    suggestions = [SimpleNamespace(suggestion=text) for text in ("luna -site:focusjunior.it", "luna piena")]
    monkeypatch.setattr(backend, "get_completion_client", lambda location: SimpleNamespace(
        complete_query=lambda request, **options: SimpleNamespace(query_suggestions=suggestions)))
    assert backend.vertex_autocomplete("luna", CONFIG) == ["luna piena"]
