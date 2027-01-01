"""Which of the engine's results a child sees, and in which order.

Off unless SEARCH_RESULT_MIX is set. Without it the engine's own list is shown unchanged.

    balanced   A question is searched twice: as the child wrote it, and with only its important words.
               The two lists are joined. A site listed in full in the engines (SEARCH_LIMITED_SITES)
               keeps its first 2 pages, and the other sites take turns, with at most 3 pages each
               while other sites still have some.
    ranked     As balanced, but first Google's ranking service scores how well each page fits the child's
               question, from 0 to 1, and pages with a low score are left out.

Why: a site listed in full has hundreds of pages, and the engine pads a short list with the ones that
do not match. The other sources are single pages chosen by hand, which long questions often miss.
"""
import collections
import os
import re
from urllib.parse import urlsplit

MODES = ("off", "balanced", "ranked")
LIMITED_PAGES = 2     # pages kept from a site that is listed in full
SITE_PAGES = 3        # pages of any other site, while another site still has one
EXTRA_PAGE_COST = 4   # places that each further page of the same site loses
ENOUGH_RESULTS = 5    # below this, pages that were held back are let in
# Lowest scores shown (ranked). Measured on 24 searches: pages chosen by hand are nearly always about the topic, and
# the service sometimes scores a good one very low, so they only need a little. Those of a limited site need more.
CHOSEN_MIN_SCORE = 0.05
LIMITED_MIN_SCORE = 0.3

# Words that say nothing about the topic of an Italian question.
EMPTY_WORDS = frozenset("""a ad al allo alla ai agli alle all da dal dallo dalla dai dagli dalle dall di del dello della
dei degli delle dell d in nel nello nella nei negli nelle nell con su sul sulla sui sulle per tra fra e ed o il lo la i
gli le l un uno una che chi cosa cos come dove quando quanto quanta quanti quante quale quali qual perché perche perchè
c ci si mi ti è sono era erano ha hanno ho stato stata stati state chiama chiamano trova trovano fa fanno mette dentro
oltre noi nostra nostro nostri""".split())

# Endings under which every name is a site of its own.
SHARED_ENDINGS = frozenset(("altervista.org", "blogspot.com", "blogspot.it", "wordpress.com", "github.io", "google.com",
                            "weebly.com", "wixsite.com", "jimdofree.com", "edu.it", "gov.it", "co.uk"))


def read_mode(value):
    """The setting as written in the env file. An unknown value stops the app rather than silently changing a study."""
    mode = (value or "off").strip().lower()
    if mode not in MODES:
        raise ValueError(f"SEARCH_RESULT_MIX must be one of: {', '.join(MODES)}")
    return mode


def read_sites(value):
    return frozenset(name.strip().lower().removeprefix("www.") for name in value.split(",") if name.strip())


MODE = read_mode(os.getenv("SEARCH_RESULT_MIX"))
LIMITED_SITES = read_sites(os.getenv("SEARCH_LIMITED_SITES") or "focusjunior.it")


def site(link):
    """it.wikipedia.org and wikipedia.org are one source; two altervista.org sites are two."""
    try:
        host = (urlsplit(link).hostname or "").lower().removeprefix("www.")
    except ValueError:
        return ""
    parts = host.split(".")
    return ".".join(parts[-3 if ".".join(parts[-2:]) in SHARED_ENDINGS else -2:])


def shorten(query):
    """'quali sono i 3 ossicini dentro l'orecchio' becomes '3 ossicini orecchio'. None when nothing can be left out."""
    words = re.findall(r"\w+", query)
    kept = [word for word in words if word.lower() not in EMPTY_WORDS]
    return " ".join(kept) if kept and len(kept) < len(words) else None


def join(original, short, short_query):
    """Both lists by turns, each page once. Every page remembers where each wording had put it."""
    joined = {}
    for place in range(max(len(original), len(short))):
        for found, name in ((original, "originalPlace"), (short, "shortPlace")):
            if place < len(found):
                page = found[place]
                result = joined.setdefault(page["link"] or page["docid"], dict(page))
                mix = result.setdefault("mix", {"mode": "balanced", "originalPlace": None, "shortPlace": None,
                                                "shortQuery": short_query})
                if mix[name] is None:
                    mix[name] = place + 1
    return list(joined.values())


def take_turns(results, limited):
    """Each place goes to the best page left, where every page already shown from its site costs some places."""
    shown, left, order = collections.Counter(), list(enumerate(results)), []

    def cost(item):
        place, result = item
        name = site(result["link"])
        waits = name not in limited and shown[name] >= SITE_PAGES
        return waits, place + EXTRA_PAGE_COST * shown[name], place

    while left:
        best = min(left, key=cost)
        left.remove(best)
        order.append(best[1])
        shown[site(best[1]["link"])] += 1
    return order


def add_scores(results, scores):
    """Keep each page's score with it, for the study logs. `scores` follows the order of `results`."""
    for result, score in zip(results, scores, strict=True):
        result["mix"].update(mode="ranked", score=round(score, 3))
    return results


def rank(results, limited=None):
    """As balance, without the pages that score too low. A short page is filled with the best of those left out."""
    limited = LIMITED_SITES if limited is None else limited
    count, kept = collections.Counter(), []
    for result in results:
        name = site(result["link"])
        if result["mix"]["score"] < (LIMITED_MIN_SCORE if name in limited else CHOSEN_MIN_SCORE):
            continue
        count[name] += 1
        if name not in limited or count[name] <= LIMITED_PAGES:
            kept.append(result)
    mixed = take_turns(kept, limited)
    shown = {id(result) for result in mixed}
    left_out = sorted((result for result in results if id(result) not in shown), key=lambda result: -result["mix"]["score"])
    return mixed + left_out[:max(0, ENOUGH_RESULTS - len(mixed))]


def balance(results, limited=None):
    """Hold back the limited sites, mix the others, and never leave a child with a nearly empty page."""
    limited = LIMITED_SITES if limited is None else limited
    count, kept, held_back = collections.Counter(), [], []
    for result in results:
        name = site(result["link"])
        count[name] += 1
        (held_back if name in limited and count[name] > LIMITED_PAGES else kept).append(result)
    mixed = take_turns(kept, limited)
    return mixed + held_back[:max(0, ENOUGH_RESULTS - len(mixed))]
