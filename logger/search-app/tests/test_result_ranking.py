"""SEARCH_RESULT_MIX=ranked: pages that do not fit the question are left out, and a failure only loses the filter."""
import logging
from types import SimpleNamespace

import pytest

import result_mix

from .test_backend_privacy import backend  # noqa: F401
from .test_result_mix import QUESTION, SHORT, engine, junior, links, page


def scored(*pairs):
    results = result_mix.join([found for found, _ in pairs], [], None)
    return result_mix.add_scores(results, [score for _, score in pairs])


def chosen(number):
    return page(f"https://site{number}.it/")


def test_a_limited_site_needs_a_better_score_than_the_chosen_pages():
    results = scored(*((chosen(number), 0.1) for number in range(5)), (junior(1)[0], 0.29), (junior(2)[0], 0.3),
                     (chosen(9), 0.04))
    assert sorted(links(result_mix.rank(results))) == sorted(links([*map(chosen, range(5)), *junior(2)]))


def test_low_pages_do_not_use_up_the_two_places_of_a_limited_site():
    results = scored(*((found, score) for found, score in zip(junior(1, 2, 3, 4, 5), (0.1, 0.1, 0.9, 0.8, 0.7), strict=True)),
                     *((chosen(number), 0.5) for number in range(4)))
    assert [link for link in links(result_mix.rank(results)) if "focusjunior" in link] == links(junior(3, 4))


def test_a_short_page_is_filled_up_to_five_with_the_best_left_out():
    results = scored((chosen(1), 0.9), (chosen(2), 0.01), (junior(1)[0], 0.02), (junior(2)[0], 0.2), (chosen(3), 0.03),
                     (chosen(4), 0.001))
    assert links(result_mix.rank(results)) == links([chosen(1), *junior(2), chosen(3), *junior(1), chosen(2)])


@pytest.fixture
def ranked(backend, monkeypatch):
    monkeypatch.setattr(backend.result_mix, "MODE", "ranked")
    engine(monkeypatch, backend, {QUESTION: ["https://a.it/", *links(junior(1))], SHORT: [chosen(n)["link"] for n in range(5)]})
    return backend


def test_the_question_as_written_is_scored_and_the_score_is_logged(ranked, monkeypatch):
    requests = []

    def rank(request, retry, timeout):
        requests.append(request)
        assert retry is None and timeout <= 2
        # The service answers best first, not in the order asked.
        return SimpleNamespace(records=[SimpleNamespace(id=record.id, score=0.01 if "focusjunior" in record.title else 0.5)
                                        for record in reversed(request.records)])

    monkeypatch.setattr(ranked, "get_rank_client", lambda: SimpleNamespace(rank=rank))
    _, results, total, _ = ranked.search(QUESTION, 1, 10)
    assert requests[0].model == ranked.RANKING_MODEL and not ranked.RANKING_MODEL.endswith("latest")
    assert requests[0].query == QUESTION and "/locations/global/" in requests[0].ranking_config
    assert total == len(results) == 6 and not any("focusjunior" in link for link in links(results))
    assert results[0]["mix"] == {"mode": "ranked", "originalPlace": 1, "shortPlace": None, "shortQuery": SHORT, "score": 0.5}


def test_snippets_are_sent_as_plain_text(ranked, monkeypatch):
    sent = []
    monkeypatch.setattr(ranked, "get_rank_client", lambda: SimpleNamespace(rank=lambda request, **options: sent.extend(
        request.records) or SimpleNamespace(records=[SimpleNamespace(id="0", score=0.5)])))
    assert ranked.vertex_scores("q", [{"title": "t", "snippet": "l&#39;<b>orecchio</b>"}], ("p",)) == [0.5]
    assert sent[0].content == "l'orecchio"


@pytest.mark.parametrize("answer", [RuntimeError(f"refused {QUESTION}"), SimpleNamespace(records=[])])
def test_without_scores_the_results_are_only_balanced(ranked, monkeypatch, caplog, answer):
    def rank(request, **options):
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(ranked, "get_rank_client", lambda: SimpleNamespace(rank=rank))
    with caplog.at_level(logging.DEBUG, logger=ranked.__name__):
        _, results, _, _ = ranked.search(QUESTION, 1, 10)
    assert len(results) == 7 and {result["mix"]["mode"] for result in results} == {"balanced"}
    assert "Vertex Ranking ERROR" in caplog.text and "ossicini" not in caplog.text


def test_balanced_never_calls_the_ranking_service(ranked, monkeypatch):
    monkeypatch.setattr(ranked.result_mix, "MODE", "balanced")
    monkeypatch.setattr(ranked, "get_rank_client", lambda: pytest.fail("Unexpected ranking call"))
    assert len(ranked.search(QUESTION, 1, 10)[1]) == 7


def test_the_ranking_client_is_built_once(backend, monkeypatch):
    monkeypatch.setattr(backend.discoveryengine, "RankServiceClient", object)
    assert backend.get_rank_client() is backend.get_rank_client()
