"""
B2B campaign keyword relevance over creator metadata.

What is compared
----------------
Only a creator's ``niche`` and ``industry`` labels. The dataset has no
bios, posts or messages, and ``influencer_name`` is a placeholder
("Synthetic Creator 0042"), so names are never matched. Every creator in
the same niche therefore receives the same relevance score; ties are
ordered by an explicit, separately reported tie-break key.

Query parsing
-------------
1. Each keyword is normalised (text.py) and scanned left to right for the
   longest vocabulary phrase (longest-match-first, non-overlapping).
   A phrase is a niche alias (niche_exact), a niche synonym (niche_synonym)
   or an industry alias (industry).
2. Tokens no phrase consumed, minus stop words and generic terms, are
   compared with each niche name: overlap = |tokens ∩ name tokens| / |name
   tokens|, strength = partial_overlap × overlap ("machine" -> Machine
   Learning, 0.4 × 1/2).
3. A keyword made only of generic terms ("creator", "influencer",
   "brand") is ignored and reported; it never matches anything.
4. Campaign name, description and target audience are scanned for phrases
   the same way (no partial-overlap tier for free text).

Scoring a creator with niche n in industry i
--------------------------------------------
strength(match) = s if the match targets n (niche kinds) or i (industry kind), else 0

  keywords       = mean over scorable keywords of max strength over that keyword's matches
  niche_filter   = 1 if n in requested niches; sibling_niche if i is the industry of a requested niche; else 0
  industry_filter= 1 if i in requested industries, else 0
  campaign_text  = max strength over phrases found in name/description/audience

keyword_relevance_score = Σ w_c · component_c / Σ w_c over the components the
request actually supplied (campaign_text counts only when it contained at
least one vocabulary phrase).

final_relevance_score = Σ final_weight_k · score_k / Σ final_weight_k over the
scores that are available. Semantic similarity and sentiment are not
available for this dataset, so final_relevance_score == keyword_relevance_score.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from .vocabulary import (
    KIND_INDUSTRY,
    KIND_NICHE_EXACT,
    KIND_NICHE_SYNONYM,
    KIND_PARTIAL,
    Vocabulary,
)

KIND_LABEL = {
    KIND_NICHE_EXACT: "niche name",
    KIND_NICHE_SYNONYM: "niche synonym",
    KIND_INDUSTRY: "industry",
    KIND_PARTIAL: "partial word overlap with niche",
}


class QueryError(ValueError):
    """Invalid query (unknown niche/industry, conflicting filters, no input)."""


@dataclass(frozen=True)
class Match:
    term: str  # what the user wrote (keyword, or "campaign text")
    phrase: str  # vocabulary phrase / overlapping words that matched
    kind: str
    target: str
    strength: float

    def strength_for(self, niche: str, industry: str) -> float:
        if self.kind == KIND_INDUSTRY:
            return self.strength if self.target == industry else 0.0
        return self.strength if self.target == niche else 0.0


@dataclass
class ParsedQuery:
    keywords: List[str]
    scorable_keywords: List[str]
    ignored_terms: List[str]
    keyword_matches: Dict[str, List[Match]]
    unmatched_keywords: List[str]
    niches: List[str]
    industries: List[str]
    text_supplied: bool
    text_matches: List[Match]
    components: Dict[str, float] = field(default_factory=dict)  # component -> normalised weight


@dataclass
class ProfileScore:
    niche: str
    industry: str
    keyword_relevance_score: float
    breakdown: Dict[str, float]
    matched_keywords: List[str]
    unmatched_keywords: List[str]
    matched_text_terms: List[str]
    explanation: str


class RelevanceEngine:
    def __init__(self, vocab: Vocabulary):
        self.vocab = vocab

    # ------------------------------------------------------------------ parsing
    def _scan(self, term: str, text: str, allow_partial: bool) -> Tuple[List[Match], bool, bool]:
        """Return (matches, had_scorable_tokens, all_generic) for one keyword or text."""
        v = self.vocab
        toks = list(v.key(text))
        if not toks:
            return [], False, True
        matches: List[Match] = []
        consumed = [False] * len(toks)
        i = 0
        while i < len(toks):
            hit = None
            for L in range(min(v.max_phrase_len, len(toks) - i), 0, -1):
                c = v.index.get(tuple(toks[i:i + L]))
                if c is not None:
                    hit = (L, c)
                    break
            if hit:
                L, c = hit
                matches.append(Match(term, c.phrase, c.kind, c.target, v.strengths[c.kind]))
                for j in range(i, i + L):
                    consumed[j] = True
                i += L
            else:
                i += 1
        left = {t for t, used in zip(toks, consumed) if not used and t not in v.generic}
        all_generic = all(t in v.generic for t in toks)
        if allow_partial and left and not matches:
            for niche, name_toks in v.niche_name_tokens.items():
                common = left & name_toks
                if common and name_toks:
                    s = v.strengths[KIND_PARTIAL] * len(common) / len(name_toks)
                    matches.append(Match(term, " ".join(sorted(common)), KIND_PARTIAL, niche, round(s, 6)))
        return matches, not all_generic, all_generic

    def parse(self, *, keywords: Sequence[str] = (), niches: Sequence[str] = (), industries: Sequence[str] = (),
              campaign_name: Optional[str] = None, campaign_description: Optional[str] = None,
              target_audience: Optional[str] = None) -> ParsedQuery:
        v = self.vocab
        res_niches: List[str] = []
        for n in niches:
            if not n.strip() or n.strip().lower() == "all":
                continue
            r = v.resolve(n, "niche")
            if r is None:
                raise QueryError(f"Unknown niche {n!r}. Valid niches: {', '.join(sorted(v.niches))}")
            if r not in res_niches:
                res_niches.append(r)
        res_ind: List[str] = []
        for s in industries:
            if not s.strip() or s.strip().lower() == "all":
                continue
            r = v.resolve(s, "industry")
            if r is None:
                raise QueryError(f"Unknown industry {s!r}. Valid industries: {', '.join(sorted(v.industries))}")
            if r not in res_ind:
                res_ind.append(r)
        if res_niches and res_ind:
            bad = [n for n in res_niches if v.industry_of(n) not in res_ind]
            if bad:
                raise QueryError(f"Niche(s) {', '.join(bad)} do not belong to the requested industries "
                                 f"{', '.join(res_ind)}")

        kws: List[str] = []
        for k in keywords:
            k = k.strip()
            if k and k.lower() not in (x.lower() for x in kws):
                kws.append(k)
        kw_matches: Dict[str, List[Match]] = {}
        scorable, ignored, unmatched = [], [], []
        for k in kws:
            m, has_tokens, all_generic = self._scan(k, k, allow_partial=True)
            if all_generic:
                ignored.append(k)
                continue
            scorable.append(k)
            kw_matches[k] = m
            if not m:
                unmatched.append(k)

        text = " . ".join(t for t in (campaign_name, campaign_description, target_audience) if t and t.strip())
        text_matches: List[Match] = []
        if text:
            text_matches, _, _ = self._scan("campaign text", text, allow_partial=False)

        q = ParsedQuery(keywords=kws, scorable_keywords=scorable, ignored_terms=ignored, keyword_matches=kw_matches,
                        unmatched_keywords=unmatched, niches=res_niches, industries=res_ind,
                        text_supplied=bool(text), text_matches=text_matches)
        present = {}
        if res_niches:
            present["niche_filter"] = v.component_weights["niche_filter"]
        if res_ind:
            present["industry_filter"] = v.component_weights["industry_filter"]
        if scorable:
            present["keywords"] = v.component_weights["keywords"]
        if text_matches:
            present["campaign_text"] = v.component_weights["campaign_text"]
        total = sum(present.values())
        q.components = {k: w / total for k, w in present.items()} if total > 0 else {}
        return q

    # ------------------------------------------------------------------ scoring
    def score_profile(self, q: ParsedQuery, niche: str, industry: str) -> ProfileScore:
        v = self.vocab
        comp: Dict[str, float] = {}
        notes: List[str] = []
        matched_kw: List[str] = []
        unmatched_kw: List[str] = []

        if "keywords" in q.components:
            per = []
            for k in q.scorable_keywords:
                best, best_m = 0.0, None
                for m in q.keyword_matches[k]:
                    s = m.strength_for(niche, industry)
                    if s > best:
                        best, best_m = s, m
                per.append(best)
                if best_m is not None:
                    matched_kw.append(k)
                    notes.append(f"keyword '{k}' -> {KIND_LABEL[best_m.kind]} '{best_m.phrase}' "
                                 f"of {best_m.target} ({best:.2f})")
                else:
                    unmatched_kw.append(k)
                    notes.append(f"keyword '{k}' -> no match for {niche} / {industry} (0.00)")
            comp["keywords"] = sum(per) / len(per)

        if "niche_filter" in q.components:
            if niche in q.niches:
                comp["niche_filter"] = 1.0
                notes.append(f"requested niche {niche} (1.00)")
            elif industry in {v.industry_of(n) for n in q.niches}:
                comp["niche_filter"] = v.strengths["sibling_niche"]
                notes.append(f"{niche} is a sibling of requested niche(s) in {industry} "
                             f"({v.strengths['sibling_niche']:.2f})")
            else:
                comp["niche_filter"] = 0.0
                notes.append(f"{niche} is not a requested niche (0.00)")

        if "industry_filter" in q.components:
            hit = industry in q.industries
            comp["industry_filter"] = 1.0 if hit else 0.0
            notes.append(f"industry {industry} {'is' if hit else 'is not'} requested ({comp['industry_filter']:.2f})")

        matched_text: List[str] = []
        if "campaign_text" in q.components:
            best = 0.0
            for m in q.text_matches:
                s = m.strength_for(niche, industry)
                if s > 0:
                    matched_text.append(m.phrase)
                best = max(best, s)
            comp["campaign_text"] = best
            notes.append(f"campaign text phrases {', '.join(repr(t) for t in matched_text) or 'none'} "
                         f"for this creator ({best:.2f})")

        score = sum(q.components[c] * comp[c] for c in q.components)
        weights = ", ".join(f"{c} {comp[c]:.2f}×{q.components[c]:.2f}" for c in q.components)
        explanation = f"{niche} / {industry}: " + "; ".join(notes) + f". Weighted: {weights} = {score:.4f}."
        return ProfileScore(niche=niche, industry=industry, keyword_relevance_score=round(score, 6),
                            breakdown={c: round(comp[c], 6) for c in q.components},
                            matched_keywords=matched_kw, unmatched_keywords=unmatched_kw,
                            matched_text_terms=sorted(set(matched_text)), explanation=explanation)

    def final_score(self, keyword_score: float, semantic: Optional[float] = None,
                    sentiment: Optional[float] = None) -> Tuple[float, Dict[str, float]]:
        """Combine the available scores; unavailable ones are left out, not zero-filled."""
        fw = self.vocab.final_weights
        parts = {"keyword_relevance": keyword_score}
        if semantic is not None:
            parts["semantic_similarity"] = semantic
        if sentiment is not None:
            parts["sentiment"] = sentiment
        w = {k: fw.get(k, 0.0) for k in parts}
        if sum(w.values()) <= 0:
            w = {"keyword_relevance": 1.0}
            parts = {"keyword_relevance": keyword_score}
        tot = sum(w.values())
        norm = {k: x / tot for k, x in w.items()}
        return round(sum(norm[k] * parts[k] for k in norm), 6), norm
