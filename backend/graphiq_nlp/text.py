"""
Token normalisation shared by the vocabulary and the queries.

The same function is applied to both sides, so a phrase in the vocabulary
and the words a user types are compared on equal terms:

  * Unicode NFKC, lower case
  * "&" -> "and"; every other non-alphanumeric character splits tokens
    ("CI/CD" -> ci cd, "e-commerce" -> e commerce, "k8s" stays k8s)
  * light plural folding: "-ies" -> "-y" (len > 4); a trailing "s" is
    dropped when len > 3 and the word does not end in ss/us/is
    ("payments" -> payment, "analytics" -> analytic, "saas" -> saa;
    the folded forms only ever meet other folded forms)
  * stop words removed

No stemming library, no language model: the behaviour is fully visible here.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable, List, Tuple

_TOKEN = re.compile(r"[a-z0-9]+")


def fold(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
        return token[:-1]
    return token


def raw_tokens(text: str) -> List[str]:
    t = unicodedata.normalize("NFKC", text or "").lower().replace("&", " and ")
    return _TOKEN.findall(t)


def tokens(text: str, stopwords: Iterable[str] = ()) -> List[str]:
    stop = set(stopwords)
    return [fold(t) for t in raw_tokens(text) if t not in stop]


def phrase_key(text: str, stopwords: Iterable[str] = ()) -> Tuple[str, ...]:
    return tuple(tokens(text, stopwords))
