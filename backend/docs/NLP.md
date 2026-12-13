# Campaign relevance (Phase 6)

## 1. What text the dataset actually contains

`GET /api/v1/nlp/capabilities` runs this audit on the loaded data at startup (`graphiq_nlp/audit.py`).

| Category | Available | Evidence |
|---|---|---|
| Influencer profiles (bios) | **No** | No bio, description or headline column. `influencer_name` is a placeholder ("Synthetic Creator 0042"). |
| Posts | **No** | Only `post_count`, a number. |
| Interaction messages | **No** | Edges hold numbers (frequency, counts, response rate, overlap, probability) and a 4-value `relationship_type` label. |
| Campaign descriptions | **No** (not stored) | A description sent in a request is matched against the vocabulary, not stored or embedded. |
| Comments | **No** | No such column. |
| Reviews | **No** | No such column. |
| Industry descriptions | **No** | Industries (7) and niches (19) are bare labels. |

Column types reported for the nodes:
- `influencer_id`: identifier
- `influencer_name`: placeholder
- `industry`, `niche`, `platform`: categorical labels
- `account_active`: boolean
- `followers`, `engagement_rate`, `growth_percentage`, `activity_reach`, `post_count`, `years_active`, `cost_quote`: numeric metrics (not text)

`dblp_v14.json` (20 GB) in the project folder is real text: DBLP paper titles and abstracts. Nothing in it links to a creator ID, so it can't describe GraphIQ creators and isn't used.

**What this means for the API**

- **Semantic similarity is unavailable.** There is no creator text to embed. Embedding the niche label alone would only reproduce the keyword match, presented as something more.
- **Sentiment is unavailable.** There is no text written by people at interaction level.
  - The pre-Phase-3 code read a `sentiment` edge column that the old generator filled with random uniform values. That column no longer exists.
  - Engagement rate and response rate are not sentiment, and are not used as a stand-in.
- **Both scores are always `null`,** and every response says why in `capabilities`.

## 2. Keyword relevance

Code: `graphiq_nlp/text.py`, `vocabulary.py`, `relevance.py`. Vocabulary: `graphiq_nlp/vocabulary.json`; set `NLP_VOCABULARY_PATH` to use your own copy.

**Input** (`POST /api/v1/nlp/score-relevance`):
- `campaign_name`, `campaign_description`, `target_audience`
- `industries[]`, `niches[]`: canonical names or aliases
- `keywords[]`
- `min_score`, `top_n` (1–100), `active_only`, `tie_break`

At least one of keywords, niches, industries or the three text fields must be non-empty; otherwise the request gets a 422.

**Normalisation** (applied to both the vocabulary and the query):
- NFKC, lower case, `&` → "and"
- tokens split on non-alphanumerics, so "CI/CD" becomes "ci cd"
- light plural folding
- stop words removed

**Phrase matching:** the longest vocabulary phrase is matched first, without overlaps. "cloud security" therefore matches the Cloud Security niche, not the "cloud" industry alias.

| Match kind | Strength | Example |
|---|---|---|
| `niche_exact`: niche name or alias | 1.00 | "payments", "GenAI", "appsec" |
| `niche_synonym` | 0.85 | "UPI", "kubernetes", "zero trust" |
| `industry`: industry name or alias | 0.70 | "fintech", "security", "AI" |
| `partial_overlap`: leftover words vs niche name | 0.40 × overlap | "machine" → Machine Learning 0.20 |
| `sibling_niche`: niche filter, same industry | 0.50 | niche Payments → WealthTech creators |

**Guards against false matches**

- Whole tokens only, never substrings. "ai" doesn't match "ch**ai**n".
- 56 generic terms are ignored and listed back in `query.ignored_terms`. Examples: creator, influencer, brand, ambassador, campaign, social, media, tech, growth, b2b. A keyword made only of these matches nothing.
- The loader rejects a phrase that maps to two concepts, so "pipeline" must be written as "data pipeline" or "pipeline generation". It also rejects a phrase made only of generic terms.
- "data" was removed as an industry alias because it falsely matched briefs that only mention company data.
- Names are never matched.

**Components** (weights in `vocabulary.json`, renormalised over the components the request actually supplied):

| Component | Weight | Value for a creator in niche *n*, industry *i* |
|---|---|---|
| `keywords` | 0.35 | Mean over the request's scorable keywords of the best match strength for *n* / *i*. An unmatched keyword counts as 0. |
| `niche_filter` | 0.35 | 1 if *n* was requested; 0.5 if *i* is a requested niche's industry; else 0 |
| `industry_filter` | 0.15 | 1 if *i* was requested, else 0 |
| `campaign_text` | 0.15 | Best phrase strength found in name, description or audience. Counted only if the text contained a vocabulary phrase. |

- `keyword_relevance_score` = Σ wᶜ·componentᶜ.
- `final_relevance_score` combines keyword, semantic and sentiment scores using `final_weights`, leaving out any score that isn't available. With this dataset it equals `keyword_relevance_score`.
- Each item carries `score_breakdown`, `matched_keywords`, `unmatched_keywords`, `matched_text_terms` and an `explanation` that spells out the arithmetic.

**Ties:** creators in the same niche always score the same, because the dataset has nothing else to separate them. `tie_break` orders them and is reported per item as `tie_break_value`. The options are `expected_spread` (default), `engagement_rate`, `followers` and `influencer_id`. It never changes a score.

**Threshold:** creators with `final_relevance_score < min_score` are removed on the server. The response reports `excluded_below_threshold` and `excluded_inactive`. NLPScorerView sends the slider value and re-queries when it changes.

`POST /api/v1/nlp/campaign-ranking` takes the same request. It ranks the creators that pass the threshold by `final_relevance_score × σ({v}) / max σ`.

## 3. Validation

The labelled briefs are in `tests/fixtures/nlp_labelled_queries.json`: 18 cases with niche grades (2 = target, 1 = acceptable). They cover:
- exact niche
- synonym
- partial keyword
- unrelated / generic-only
- multiple industries
- industry filter
- name, description or audience only
- the "AI" substring trap
- two **known gaps**: paraphrases the vocabulary doesn't cover

Inactive-creator handling and empty input are covered by the API tests. Run `python benchmarks/evaluate_nlp.py` to reproduce the numbers.

| Graded cases (14, gaps excluded) | P@1 | R@3 | NDCG@3 | NDCG@5 |
|---|---|---|---|---|
| Niche level | 1.00 | 0.96 | 0.92 | 0.92 |

| Creator level | P@10 | P@100 | NDCG@10 | R@100 |
|---|---|---|---|---|
| | 1.00 | 1.00 | 1.00 | 0.36 |

- **Recall@100 is limited by depth.** A niche has 200+ active creators, so the top 100 can't contain them all.
- **Known gaps score 0.** "money transfer, fraud prevention" and a security brief written without security vocabulary return **no creators**, not wrong ones. This is the limit of keyword matching without text or embeddings.
- **Read these numbers carefully.** The labels and the vocabulary were written by the same author. High scores show that the rules behave as designed on these briefs; they are not evidence of real-world retrieval quality. Labelled briefs from actual campaign managers would be the honest test.

## 4. Adding semantic similarity or sentiment later

Both need data, not code:

- **Semantic similarity:** add creator text (bios or recent post text) as a node column, and configure an embedding model. The audit marks profile text as available when a `bio`, `description`, `headline` or `post_text` column holds real free text.
- **Sentiment:** add interaction-level text (messages, comments or reviews) on the edges, and configure a sentiment model.

`capabilities()` already reports text found but no model configured. `final_weights` in `vocabulary.json` already reserves slots for both scores.
