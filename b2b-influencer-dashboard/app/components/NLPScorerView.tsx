'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  LIMITS,
  getNlpCapabilities,
  scoreCampaignRelevance,
  type CampaignRelevanceRequest,
  type RelevanceItem,
} from '../lib/api';
import { useAction, useApi } from '../lib/useApi';
import { useWorkspace } from '../lib/workspace';
import { formatMoney } from '../lib/format';
import { EmptyState, ErrorState } from './ui/StatePanel';
import { Download, Plus, Search, X } from 'lucide-react';
import { Badge, Button, Card, Field, IconButton, PageHeader, inputCls, numCls, selectCls } from './ui/kit';
import { BarChartView } from './charts';

export interface RelevanceForm {
  campaignName: string;
  description: string;
  audience: string;
  industries: string[];
  niche: string;
  keywords: string[];
  topN: number;
  minScore: number;
  activeOnly: boolean;
}

const EMPTY_FORM: RelevanceForm = {
  campaignName: '', description: '', audience: '', industries: [], niche: '', keywords: [], topN: 10, minScore: 0, activeOnly: true,
};

/**
 * Campaign relevance matcher.
 *
 * Every number shown comes from POST /api/v1/nlp/score-relevance. The dataset has no
 * creator text, so relevance is taxonomy/keyword matching; semantic similarity and
 * sentiment are shown as unavailable with the backend's reason. The minimum-score
 * slider is sent to the server and re-runs the query, so it changes the result set.
 * The last form and result are kept in the dashboard workspace across tab switches.
 */
export function NLPScorerView() {
  const { currency, lastRelevance, setLastRelevance } = useWorkspace();
  const saved = lastRelevance?.form ?? EMPTY_FORM;
  const capsState = useApi((signal) => getNlpCapabilities({ signal }), 'nlp-caps');
  const caps = capsState.data;
  const [campaignName, setCampaignName] = useState(saved.campaignName);
  const [description, setDescription] = useState(saved.description);
  const [audience, setAudience] = useState(saved.audience);
  const [industries, setIndustries] = useState<string[]>(saved.industries);
  const [niche, setNiche] = useState(saved.niche);
  const [keywords, setKeywords] = useState<string[]>(saved.keywords);
  const [inputVal, setInputVal] = useState('');
  const [topN, setTopN] = useState(saved.topN);
  const [minScore, setMinScore] = useState(saved.minScore);
  const [activeOnly, setActiveOnly] = useState(saved.activeOnly);
  const result = lastRelevance?.result ?? null;
  const hasRun = useRef(!!lastRelevance);
  const scoring = useAction((signal, body: Partial<CampaignRelevanceRequest>) => scoreCampaignRelevance(body, { signal }));
  const loading = scoring.running;

  const nicheOptions = useMemo(() => {
    if (!caps) return [];
    return Object.entries(caps.niches)
      .filter(([, t]) => industries.length === 0 || industries.includes(t.industry))
      .map(([n]) => n)
      .sort();
  }, [caps, industries]);

  // A niche outside the selected industries is dropped rather than sent.
  const selectedNiche = niche && nicheOptions.includes(niche) ? niche : '';

  const hasInput =
    keywords.length > 0 || industries.length > 0 || !!selectedNiche ||
    !!campaignName.trim() || !!description.trim() || !!audience.trim();

  const runScorer = useCallback(async () => {
    if (!hasInput) return;
    const form: RelevanceForm = { campaignName, description, audience, industries, niche: selectedNiche, keywords, topN, minScore, activeOnly };
    const res = await scoring.run({
      campaign_name: campaignName.trim() || null,
      campaign_description: description.trim() || null,
      target_audience: audience.trim() || null,
      industries,
      niches: selectedNiche ? [selectedNiche] : [],
      keywords,
      min_score: minScore,
      top_n: topN,
      active_only: activeOnly,
    });
    if (res) {
      setLastRelevance({ result: res, form });
      hasRun.current = true;
    }
  }, [hasInput, campaignName, description, audience, industries, selectedNiche, keywords, minScore, topN, activeOnly, scoring, setLastRelevance]);

  // Threshold, result count and the active filter are server-side filters: re-query when they change.
  const firstRender = useRef(true);
  useEffect(() => {
    if (firstRender.current) { firstRender.current = false; return; }
    if (!hasRun.current) return;
    const t = setTimeout(() => { void runScorer(); }, 300);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [minScore, topN, activeOnly]);

  const addKeyword = () => {
    const val = inputVal.trim().replace(/^"+|"+$/g, '');
    if (val && val.length <= LIMITS.keywordLengthMax && !keywords.some((k) => k.toLowerCase() === val.toLowerCase()) && keywords.length < LIMITS.keywordsMax) {
      setKeywords((k) => [...k, val]);
    }
    setInputVal('');
  };

  const toggleIndustry = (ind: string) =>
    setIndustries((cur) => (cur.includes(ind) ? cur.filter((i) => i !== ind) : [...cur, ind]));

  const formatCost = (val?: number | null) => formatMoney(val, currency, { digits: 0 });

  const exportCSV = () => {
    if (!result) return;
    const esc = (v: unknown) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    const headers = ['rank', 'influencer_id', 'niche', 'industry', 'account_active', 'keyword_relevance_score',
      'semantic_similarity_score', 'sentiment_score', 'final_relevance_score', 'matched_keywords', 'explanation'];
    const rows = result.items.map((m: RelevanceItem) => [
      m.rank, m.influencer_id, esc(m.niche), esc(m.industry), m.account_active, m.keyword_relevance_score,
      m.semantic_similarity_score ?? 'unavailable', m.sentiment_score ?? 'unavailable', m.final_relevance_score,
      esc(m.matched_keywords.join('; ')), esc(m.explanation),
    ]);
    const csv = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = 'campaign_relevance.csv';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const capabilities = result?.capabilities ?? caps?.capabilities;

  return (
    <div className="flex flex-col gap-5">
      <PageHeader title="Campaign Relevance"
        description="Scores your campaign brief against each creator's niche and industry with a B2B vocabulary. Every score comes with the matches that produced it." />

      {capabilities && (
        <div className="flex flex-col gap-1.5 rounded-xl border border-line bg-card p-3 text-xs" data-testid="nlp-capabilities">
          {(['keyword_relevance', 'semantic_similarity', 'sentiment'] as const).map((k) => (
            <div key={k} className="flex flex-wrap items-start gap-2">
              <Badge tone={capabilities[k].available ? 'success' : 'neutral'}>
                {k === 'sentiment' ? 'Sentiment' : k === 'semantic_similarity' ? 'Semantic similarity' : 'Keyword relevance'}: {capabilities[k].available ? 'available' : 'unavailable'}
              </Badge>
              <span className="text-fg-2">{capabilities[k].reason}</span>
            </div>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="lg:col-span-5" title="Campaign brief">
          <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); void runScorer(); }}>
            <Field label="Campaign name" htmlFor="nlp-name">
              <input id="nlp-name" className={inputCls} value={campaignName} maxLength={120} onChange={(e) => setCampaignName(e.target.value)} placeholder="e.g. UPI checkout launch" />
            </Field>
            <Field label="Description" htmlFor="nlp-desc">
              <textarea id="nlp-desc" className={`${inputCls} h-auto min-h-[72px] py-2`} value={description} maxLength={2000}
                onChange={(e) => setDescription(e.target.value)} placeholder="What the campaign promotes and to whom" />
            </Field>
            <Field label="Target audience (optional)" htmlFor="nlp-aud">
              <input id="nlp-aud" className={inputCls} value={audience} maxLength={500} onChange={(e) => setAudience(e.target.value)} placeholder="e.g. CFOs at neobanks" />
            </Field>
            <fieldset>
              <legend className="mb-1.5 text-xs font-medium text-muted">Target industries</legend>
              <div className="flex flex-wrap gap-1.5">
                {caps ? Object.keys(caps.industries).sort().map((ind) => (
                  <button key={ind} type="button" onClick={() => toggleIndustry(ind)} aria-pressed={industries.includes(ind)}
                    className={`rounded-lg border px-2.5 py-1 text-xs cursor-pointer ${industries.includes(ind)
                      ? 'border-accent/50 bg-accent/10 text-accent-soft' : 'border-line text-fg-2 hover:border-line-strong'}`}>
                    {ind}
                  </button>
                )) : <span className="text-xs text-muted">Loading taxonomy…</span>}
              </div>
            </fieldset>
            <Field label="Target B2B niche" htmlFor="nlp-niche">
              <select id="nlp-niche" value={selectedNiche} onChange={(e) => setNiche(e.target.value)} className={selectCls}>
                <option value="">Any niche</option>
                {nicheOptions.map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </Field>
            <div className="flex flex-col gap-1.5">
              <label htmlFor="nlp-kw" className="text-xs font-medium text-muted">Keywords (press Enter or Add)</label>
              <div className="flex gap-2">
                <input id="nlp-kw" type="text" value={inputVal} onChange={(e) => setInputVal(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addKeyword(); } }}
                  placeholder="e.g. kubernetes, upi, zero trust" className={`flex-1 ${inputCls}`} />
                <Button icon={Plus} onClick={addKeyword}>Add</Button>
              </div>
              {keywords.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {keywords.map((kw) => (
                    <span key={kw} className="inline-flex items-center gap-1 rounded-md border border-accent/40 bg-accent/10 py-0.5 pl-2 pr-0.5 text-xs text-accent-soft">
                      {kw}
                      <IconButton label={`Remove keyword ${kw}`} icon={X} className="h-6 w-6" onClick={() => setKeywords((k) => k.filter((x) => x !== kw))} />
                    </span>
                  ))}
                </div>
              )}
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Creators to return" htmlFor="nlp-topn">
                <select id="nlp-topn" value={topN} onChange={(e) => setTopN(Number(e.target.value))} className={selectCls}>
                  {[5, 10, 20, 50, 100].map((n) => <option key={n} value={n}>Top {n}</option>)}
                </select>
              </Field>
              <Field label={`Minimum score (${minScore.toFixed(2)})`} htmlFor="nlp-min">
                <input id="nlp-min" type="range" min="0" max="1" step="0.05" value={minScore} onChange={(e) => setMinScore(parseFloat(e.target.value))}
                  className="h-9 w-full accent-[#14B8A6] cursor-pointer" />
              </Field>
            </div>
            <label className="flex items-center gap-2 text-sm text-fg-2 cursor-pointer">
              <input type="checkbox" checked={activeOnly} onChange={(e) => setActiveOnly(e.target.checked)} className="h-4 w-4 accent-[#14B8A6]" />
              Active accounts only
            </label>
            <Button type="submit" variant="primary" icon={Search} loading={loading} disabled={!hasInput}>{loading ? 'Scoring…' : 'Score creators'}</Button>
            {!hasInput && <span className="text-xs text-faint">Fill in at least one field of the brief.</span>}
            {capsState.error && <ErrorState error={capsState.error} compact onRetry={capsState.reload} />}
          </form>
        </Card>

        <Card className="lg:col-span-7" title={`Matching creators${result ? ` (${result.items.length} of ${result.total_matches})` : ''}`}
          actions={<Button size="sm" icon={Download} onClick={exportCSV} disabled={!result || result.items.length === 0}>CSV</Button>}>
          {scoring.error && <ErrorState error={scoring.error} compact onRetry={runScorer} />}
          {result && (
            <div className="mb-3 flex flex-col gap-1 text-xs text-muted">
              <div>
                {result.total_scored} creators scored above 0 · {result.excluded_below_threshold} below {result.min_score.toFixed(2)}
                {result.active_only ? ` · ${result.excluded_inactive} inactive excluded` : ''}
              </div>
              {result.query.ignored_terms.length > 0 && <div>Ignored generic terms: {result.query.ignored_terms.join(', ')}</div>}
              {result.query.unmatched_keywords.length > 0 && <div>No vocabulary match: {result.query.unmatched_keywords.join(', ')}</div>}
              {result.message && <div className="text-warning">{result.message}</div>}
              <div className="text-faint">{result.note}</div>
            </div>
          )}
          {result && result.items.length > 0 && (
            <div className="mb-4">
              <BarChartView horizontal height={Math.max(160, Math.min(result.items.length, 10) * 26)} ariaLabel="Final relevance score of the top matches"
                data={result.items.slice(0, 10).map((it) => ({ label: it.influencer_id, value: it.final_relevance_score }))} valueFormat={(v) => v.toFixed(2)} />
            </div>
          )}
          <div className="flex flex-col gap-2.5">
            {!result || result.items.length === 0 ? (
              <EmptyState title={result ? 'No creators passed the filters' : 'No results yet'}>
                {result ? 'Lower the minimum score, add keywords, or widen the industries.' : 'Fill in at least one field of the brief and click Score creators.'}
              </EmptyState>
            ) : (
              result.items.map((item) => (
                <div key={item.influencer_id} className="flex flex-col gap-2 rounded-lg border border-line bg-bg/40 p-3.5 hover:border-line-strong">
                  <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                    <div className="flex items-start gap-3">
                      <span className={`${numCls} mt-0.5 text-sm text-faint`}>{String(item.rank).padStart(2, '0')}</span>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-sm font-semibold text-fg">{item.influencer_id}</span>
                          <Badge tone="accent">{(item.final_relevance_score * 100).toFixed(1)}% relevance</Badge>
                          {!item.account_active && <Badge tone="danger">inactive</Badge>}
                        </div>
                        <p className="mt-1 text-xs text-muted">{item.niche} · {item.industry}</p>
                        <div className="mt-1.5 flex flex-wrap gap-1">
                          {[...new Set([...item.matched_keywords, ...item.matched_text_terms])].map((term) => (
                            <Badge key={term}>{term}</Badge>
                          ))}
                        </div>
                      </div>
                    </div>
                    <div className={`${numCls} flex items-center justify-between border-t border-line pt-2 text-xs sm:flex-col sm:items-end sm:justify-center sm:border-t-0 sm:pt-0`}>
                      <span className="text-fg-2">{(item.followers ?? 0).toLocaleString()} followers</span>
                      <span className="text-fg">{formatCost(item.cost_quote)}</span>
                    </div>
                  </div>
                  <details className="text-xs text-fg-2">
                    <summary className="cursor-pointer text-muted">Why this score</summary>
                    <p className="mt-1 leading-relaxed">{item.explanation}</p>
                    <p className="mt-1 font-mono text-muted">
                      keyword {item.keyword_relevance_score.toFixed(4)} · semantic {item.semantic_similarity_score == null ? 'unavailable' : item.semantic_similarity_score.toFixed(4)} · sentiment {item.sentiment_score == null ? 'unavailable' : item.sentiment_score.toFixed(4)}
                    </p>
                  </details>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
