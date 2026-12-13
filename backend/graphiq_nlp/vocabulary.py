"""
Load and validate the B2B vocabulary (vocabulary.json).

Every phrase maps to exactly one concept, a niche or an industry. Loading
fails with VocabularyError when:
  * a phrase maps to two different concepts (ambiguous terms such as
    "pipeline" must be written as "data pipeline" / "pipeline generation");
  * a phrase is empty after normalisation or made only of generic terms;
  * a niche names an industry that is not defined;
  * a weight or strength is outside [0, 1].
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

from .text import fold, phrase_key

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vocabulary.json")

KIND_NICHE_EXACT = "niche_exact"
KIND_NICHE_SYNONYM = "niche_synonym"
KIND_INDUSTRY = "industry"
KIND_PARTIAL = "partial_overlap"


class VocabularyError(ValueError):
    pass


@dataclass(frozen=True)
class Concept:
    kind: str  # niche_exact | niche_synonym | industry
    target: str  # niche or industry name
    phrase: str  # phrase as written in the vocabulary


@dataclass
class Vocabulary:
    version: str
    path: str
    sha256: str
    strengths: Dict[str, float]
    component_weights: Dict[str, float]
    final_weights: Dict[str, float]
    stopwords: frozenset
    generic: frozenset  # folded tokens
    industries: Dict[str, List[str]]  # industry -> aliases
    niches: Dict[str, dict]  # niche -> {industry, aliases, synonyms}
    index: Dict[Tuple[str, ...], Concept] = field(default_factory=dict)
    max_phrase_len: int = 1
    niche_name_tokens: Dict[str, frozenset] = field(default_factory=dict)

    # ------------------------------------------------------------------ lookup
    def key(self, text: str) -> Tuple[str, ...]:
        return phrase_key(text, self.stopwords)

    def industry_of(self, niche: str) -> str:
        return self.niches[niche]["industry"]

    def resolve(self, value: str, kind: str) -> Optional[str]:
        """Map a user-supplied niche/industry name or alias to its canonical name."""
        k = self.key(value)
        names = self.niches if kind == "niche" else self.industries
        for name in names:
            if self.key(name) == k:
                return name
        c = self.index.get(k)
        if c is None:
            return None
        if kind == "niche" and c.kind == KIND_NICHE_EXACT:
            return c.target
        if kind == "industry" and c.kind == KIND_INDUSTRY:
            return c.target
        return None

    def summary(self) -> dict:
        return {
            "version": self.version, "path": self.path, "sha256": self.sha256,
            "industries": len(self.industries), "niches": len(self.niches), "phrases": len(self.index),
            "generic_terms": sorted(self.generic), "match_strengths": dict(self.strengths),
            "component_weights": dict(self.component_weights), "final_weights": dict(self.final_weights),
        }

    def terms(self) -> Dict[str, dict]:
        return {n: {"industry": d["industry"], "aliases": list(d["aliases"]), "synonyms": list(d["synonyms"])}
                for n, d in self.niches.items()}


def _check_unit(name: str, values: Dict[str, float]) -> Dict[str, float]:
    out = {}
    for k, v in values.items():
        v = float(v)
        if not 0.0 <= v <= 1.0:
            raise VocabularyError(f"{name}.{k}={v} must be within [0, 1]")
        out[k] = v
    return out


def load_vocabulary(path: Optional[str] = None) -> Vocabulary:
    path = path or DEFAULT_PATH
    with open(path, "rb") as fh:
        raw = fh.read()
    data = json.loads(raw.decode("utf-8"))
    stop = frozenset(w.lower() for w in data.get("stopwords", []))
    generic = frozenset(fold(w.lower()) for w in data.get("generic_terms", []))
    strengths = _check_unit("match_strengths", data["match_strengths"])
    for k in ("niche_exact", "niche_synonym", "industry", "partial_overlap", "sibling_niche"):
        if k not in strengths:
            raise VocabularyError(f"match_strengths.{k} missing")
    cw = _check_unit("component_weights", data["component_weights"])
    fw = _check_unit("final_weights", data["final_weights"])
    industries = {name: list(d.get("aliases", [])) for name, d in data["industries"].items()}
    niches = {}
    for name, d in data["niches"].items():
        if d.get("industry") not in industries:
            raise VocabularyError(f"niche {name!r} names unknown industry {d.get('industry')!r}")
        niches[name] = {"industry": d["industry"], "aliases": list(d.get("aliases", [])),
                        "synonyms": list(d.get("synonyms", []))}

    vocab = Vocabulary(version=str(data.get("version", "unversioned")), path=path,
                       sha256=hashlib.sha256(raw).hexdigest(), strengths=strengths, component_weights=cw,
                       final_weights=fw, stopwords=stop, generic=generic, industries=industries, niches=niches)

    def add(phrase: str, concept: Concept) -> None:
        k = vocab.key(phrase)
        if not k:
            raise VocabularyError(f"phrase {phrase!r} is empty after normalisation")
        if all(t in generic for t in k):
            raise VocabularyError(f"phrase {phrase!r} consists only of generic terms")
        prev = vocab.index.get(k)
        if prev is not None and (prev.target != concept.target or prev.kind != concept.kind):
            raise VocabularyError(
                f"phrase {phrase!r} maps to both {prev.target!r} ({prev.kind}) and {concept.target!r} ({concept.kind})")
        if prev is None:
            vocab.index[k] = concept

    for name, aliases in industries.items():
        for p in [name, *aliases]:
            add(p, Concept(KIND_INDUSTRY, name, p))
    for name, d in niches.items():
        for p in [name, *d["aliases"]]:
            add(p, Concept(KIND_NICHE_EXACT, name, p))
        for p in d["synonyms"]:
            add(p, Concept(KIND_NICHE_SYNONYM, name, p))
        vocab.niche_name_tokens[name] = frozenset(t for t in vocab.key(name) if t not in generic)
    vocab.max_phrase_len = max(len(k) for k in vocab.index)
    return vocab


def coverage_problems(vocab: Vocabulary, niches: Iterable[str], industries: Iterable[str]) -> List[str]:
    """Dataset labels that the vocabulary does not cover (should be empty)."""
    out = [f"niche {n!r} not in vocabulary" for n in sorted(set(niches)) if n not in vocab.niches]
    out += [f"industry {i!r} not in vocabulary" for i in sorted(set(industries)) if i not in vocab.industries]
    return out
