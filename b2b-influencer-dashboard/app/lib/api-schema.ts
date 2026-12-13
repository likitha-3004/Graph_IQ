export interface paths {
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Health
         * @description Liveness (public): the process is up. `graph_loaded` says whether graph endpoints can answer.
         */
        get: operations["health_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/ready": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Ready
         * @description Readiness (public): graph loaded and validated, user store reachable. 503 otherwise.
         */
        get: operations["ready_ready_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dataset/metadata": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Dataset Metadata */
        get: operations["dataset_metadata_api_v1_dataset_metadata_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dataset/validation": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Dataset Validation */
        get: operations["dataset_validation_api_v1_dataset_validation_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/graph/stats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Graph Stats
         * @description Network statistics of the validated graph.
         */
        get: operations["graph_stats_api_v1_graph_stats_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/niches": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Niches
         * @description Niches, industries and platforms present in the dataset (valid filter values).
         */
        get: operations["niches_api_v1_niches_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/engine/info": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Engine Info */
        get: operations["engine_info_api_v1_engine_info_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/login": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Login
         * @description OAuth2 password form (username, password) -> bearer token.
         *     401 wrong credentials, 403 disabled account, 422 password over 72 bytes.
         */
        post: operations["login_api_auth_login_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/register": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Register
         * @description Create an account: username 3-50 of [A-Za-z0-9_.-]; unique e-mail; password 8-72 characters,
         *     at most 72 bytes in UTF-8, with a letter and a digit, not containing the username.
         */
        post: operations["register_api_auth_register_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Me */
        get: operations["me_api_auth_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/logout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Logout
         * @description Revoke the presented token (shared across workers) until it would have expired.
         */
        post: operations["logout_api_auth_logout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/users": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Users
         * @description All accounts (no password hashes). Admin only: other users get 403.
         */
        get: operations["list_users_api_admin_users_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/users/{username}/disable": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Disable User
         * @description Disable an account: its tokens stop working (403) and it cannot log in.
         */
        post: operations["disable_user_api_admin_users__username__disable_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/users/{username}/enable": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Enable User */
        post: operations["enable_user_api_admin_users__username__enable_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/admin/cache/invalidate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Invalidate Cache
         * @description Delete cached optimizer and/or Monte Carlo results (SCAN + UNLINK on GraphIQ keys only;
         *     the Redis database is never flushed). Not needed after a dataset, probability-model or code
         *     change: those select a new key namespace automatically. Admin only.
         */
        post: operations["invalidate_cache_api_admin_cache_invalidate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Campaigns
         * @description Your campaigns, most recently updated first.
         */
        get: operations["list_campaigns_api_v1_campaigns_get"];
        put?: never;
        /**
         * Create
         * @description Create a campaign. Filters, locked seeds and budget are validated like an optimisation request.
         */
        post: operations["create_api_v1_campaigns_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Campaign */
        get: operations["get_campaign_api_v1_campaigns__campaign_id__get"];
        put?: never;
        post?: never;
        /**
         * Delete
         * @description Delete the campaign and its run history; its queued or running jobs are cancelled.
         */
        delete: operations["delete_api_v1_campaigns__campaign_id__delete"];
        options?: never;
        head?: never;
        /**
         * Update
         * @description Change any subset of name, description, budget and saved settings.
         */
        patch: operations["update_api_v1_campaigns__campaign_id__patch"];
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}/optimize": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Optimize
         * @description Run one optimizer with the campaign's budget and settings; the result is saved and becomes the portfolio.
         */
        post: operations["optimize_api_v1_campaigns__campaign_id__optimize_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}/simulate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Simulate
         * @description Monte Carlo evaluation of the selected portfolio (or given seed_ids); the result is saved.
         */
        post: operations["simulate_api_v1_campaigns__campaign_id__simulate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}/relevance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Relevance
         * @description Campaign relevance from the saved keywords, filters and description; the result is saved.
         */
        post: operations["relevance_api_v1_campaigns__campaign_id__relevance_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}/compare/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Compare Job
         * @description Queue a comparison with the campaign's settings; it is saved as a run when it finishes.
         */
        post: operations["compare_job_api_v1_campaigns__campaign_id__compare_jobs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}/portfolio": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        /**
         * Select Portfolio
         * @description Select the portfolio from an earlier optimisation run, or set explicit seed ids (within budget).
         */
        put: operations["select_portfolio_api_v1_campaigns__campaign_id__portfolio_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Runs
         * @description Optimisation, simulation, comparison and relevance history, newest first.
         */
        get: operations["list_runs_api_v1_campaigns__campaign_id__runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/campaigns/{campaign_id}/runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Run Detail
         * @description One run with its full stored result.
         */
        get: operations["run_detail_api_v1_campaigns__campaign_id__runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dashboard/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Summary
         * @description Dataset metadata, network statistics, top creators by influence score, community statistics, optimizers.
         */
        get: operations["summary_api_v1_dashboard_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/graph/sample": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Sample
         * @description Real subgraph grown best-first from the top hubs along their most probable edges.
         */
        get: operations["sample_api_v1_graph_sample_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/graph/ego/{node_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Ego */
        get: operations["ego_api_v1_graph_ego__node_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/graph/community/{community_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Community */
        get: operations["community_api_v1_graph_community__community_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/graph/neighbors/{node_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Neighbors */
        get: operations["neighbors_api_v1_graph_neighbors__node_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/graph/edges/{source}/{target}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Edge
         * @description Edge details (direction source -> target: target follows source) and its reverse, if any.
         */
        get: operations["edge_api_v1_graph_edges__source___target__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/analytics/summary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Summary
         * @description Calculation metadata: methods, configuration, timings, modularity.
         */
        get: operations["summary_api_v1_analytics_summary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/analytics/nodes/{node_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Node
         * @description Node details: centrality metrics, influence score with contributions, ranks.
         */
        get: operations["node_api_v1_analytics_nodes__node_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/analytics/rankings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Rankings */
        get: operations["rankings_api_v1_analytics_rankings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/analytics/communities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Communities
         * @description Louvain communities: modularity, size distribution, member composition (numeric ids only).
         */
        get: operations["communities_api_v1_analytics_communities_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/analytics/communities/{community_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Community */
        get: operations["community_api_v1_analytics_communities__community_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Blii
         * @description BLII: cost-benefit greedy on unified IC marginal gains with exact local updates (heuristic).
         */
        post: operations["blii_api_v1_optimize_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/greedy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Greedy
         * @description Plain budgeted greedy, best of cost-benefit / unit-cost / best singleton: (1/2)(1-1/e).
         */
        post: operations["greedy_api_v1_optimize_greedy_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/celf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Celf
         * @description CELF lazy-forward greedy (same portfolio as plain greedy, fewer evaluations).
         */
        post: operations["celf_api_v1_optimize_celf_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/celf-plus-plus": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Celf Pp
         * @description CELF++ with the previous-best marginal-gain cache.
         */
        post: operations["celf_pp_api_v1_optimize_celf_plus_plus_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/community": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Community
         * @description Community-aware: feasible proportional allocation over Louvain communities, CELF per community.
         */
        post: operations["community_api_v1_optimize_community_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/prefilter-celf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Prefilter Celf
         * @description Heuristic pre-filter + CELF (documented feature weights; not a trained model).
         */
        post: operations["prefilter_celf_api_v1_optimize_prefilter_celf_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/growth-recency": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Growth Recency
         * @description Growth and Recency Heuristic (no temporal model; no prediction).
         */
        post: operations["growth_recency_api_v1_optimize_growth_recency_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/graphsage-celf": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Graphsage Celf Deprecated
         * @deprecated
         * @description Deprecated path: runs Heuristic Pre-filter + CELF.
         */
        post: operations["graphsage_celf_deprecated_api_v1_optimize_graphsage_celf_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/temporal-gnn": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Temporal Gnn Deprecated
         * @deprecated
         * @description Deprecated path: runs the Growth and Recency Heuristic.
         */
        post: operations["temporal_gnn_deprecated_api_v1_optimize_temporal_gnn_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/compare": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Compare
         * @description Every requested optimizer (default: all seven) under one methodology. Runs synchronously
         *     (about 11 s for all seven at INR 50,000); use /optimize/compare/jobs to run it in the background.
         */
        post: operations["compare_api_v1_optimize_compare_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/optimize/compare/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Compare Job
         * @description Queue a comparison; poll /api/v1/jobs/{job_id}.
         */
        post: operations["compare_job_api_v1_optimize_compare_jobs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Job List
         * @description Your jobs, newest first, with execution metadata (never another user's).
         */
        get: operations["job_list_api_v1_jobs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs/{job_id}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Job Retry
         * @description Re-run a failed or cancelled job with the same request. Idempotent: a second call returns the
         *     retry already started instead of queuing another.
         */
        post: operations["job_retry_api_v1_jobs__job_id__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Job Status
         * @description queued | running | completed (with result) | failed (with error) | cancelled. Visible from every worker.
         */
        get: operations["job_status_api_v1_jobs__job_id__get"];
        put?: never;
        post?: never;
        /**
         * Job Cancel
         * @description Cancel: a queued job stops immediately; a running comparison stops before its next algorithm.
         */
        delete: operations["job_cancel_api_v1_jobs__job_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/evaluate/monte-carlo": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Monte Carlo
         * @description Seed-set evaluation and spread statistics: sigma(S) under Independent Cascade
         *     (10-500 simulations, explicit random seed, 95% confidence interval of the mean).
         *     Unknown influencer ids return 422.
         */
        post: operations["monte_carlo_api_v1_evaluate_monte_carlo_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/evaluate/marginal-gain": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Marginal Gain
         * @description Delta(v | S) = sigma(S + v) - sigma(S) on common simulated worlds (never negative).
         */
        post: operations["marginal_gain_api_v1_evaluate_marginal_gain_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/nlp/capabilities": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Capabilities
         * @description Which NLP capabilities the loaded dataset supports, the text audit behind that, and the vocabulary.
         */
        get: operations["capabilities_api_v1_nlp_capabilities_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/nlp/score-relevance": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Score Relevance
         * @description Rank creators by campaign relevance (taxonomy/keyword matching). min_score filters the result set.
         */
        post: operations["score_relevance_api_v1_nlp_score_relevance_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/nlp/campaign-ranking": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Campaign Ranking
         * @description Relevant creators (final_relevance_score >= min_score) ranked by relevance x normalised IC spread.
         */
        post: operations["campaign_ranking_api_v1_nlp_campaign_ranking_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/cache/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Cache Health
         * @description Redis status for the result caches (disabled, connected or unavailable) and the
         *     graph-metrics cache source. No connection details are returned.
         */
        get: operations["cache_health_api_v1_cache_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/cache/stats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Cache Stats
         * @description Per-worker cache counters: requests, hits, misses, hit ratio, bypasses, errors by
         *     category (connection, serialization, invalidation, lock), Redis latency, single-flight
         *     waits and the computation time saved by hits. Counters reset when the worker restarts.
         */
        get: operations["cache_stats_api_v1_cache_stats_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** AdminUserItem */
        AdminUserItem: {
            /** Username */
            username: string;
            /** Email */
            email?: string | null;
            /** Role */
            role: string;
            /** Disabled */
            disabled: boolean;
            /** Created At */
            created_at: string;
        };
        /** AdminUsersResponse */
        AdminUsersResponse: {
            /** Count */
            count: number;
            /** Items */
            items: components["schemas"]["AdminUserItem"][];
        };
        /** AnalyticsSummaryResponse */
        AnalyticsSummaryResponse: {
            /** Dataset Version */
            dataset_version: string;
            /** Config */
            config: Record<string, never>;
            /** Config Hash */
            config_hash: string;
            /** Computed At */
            computed_at: string;
            /** Nodes */
            nodes: number;
            /** Edges */
            edges: number;
            /** Active Nodes */
            active_nodes: number;
            /** Timings S */
            timings_s: {
                [key: string]: number;
            };
            pagerank: components["schemas"]["PagerankMethod"];
            betweenness: components["schemas"]["BetweennessInfo"];
            closeness: components["schemas"]["ClosenessMethod"];
            louvain: components["schemas"]["LouvainMethod"];
            /** Normalization */
            normalization: string;
            /** Influence Score */
            influence_score: Record<string, never>;
            /** Expected Spread */
            expected_spread?: Record<string, never> | null;
        };
        /** BetweennessInfo */
        BetweennessInfo: {
            weighted: components["schemas"]["BetweennessMethod"];
            unweighted?: components["schemas"]["BetweennessMethod"] | null;
        } & {
            [key: string]: unknown;
        };
        /** BetweennessMethod */
        BetweennessMethod: {
            /** Method */
            method: string;
            /** K */
            k?: number | null;
            /** Seed */
            seed?: number | null;
            /** Path Length */
            path_length: string;
            /** Normalization */
            normalization: string;
        } & {
            [key: string]: unknown;
        };
        /** Body_login_api_auth_login_post */
        Body_login_api_auth_login_post: {
            /** Grant Type */
            grant_type?: string | null;
            /** Username */
            username: string;
            /** Password */
            password: string;
            /**
             * Scope
             * @default
             */
            scope: string;
            /** Client Id */
            client_id?: string | null;
            /** Client Secret */
            client_secret?: string | null;
        };
        /** CacheHealthResponse */
        CacheHealthResponse: {
            /** Enabled */
            enabled: boolean;
            /**
             * Status
             * @enum {string}
             */
            status: "disabled" | "connected" | "unavailable";
            /** Ping Ms */
            ping_ms?: number | null;
            /** Metrics Cache */
            metrics_cache: Record<string, never>;
        };
        /** CacheInvalidateRequest */
        CacheInvalidateRequest: {
            /**
             * Scope
             * @description optimizer: portfolio/comparison results; spread: Monte Carlo results; all: both
             * @default all
             * @enum {string}
             */
            scope: "optimizer" | "spread" | "all";
        };
        /** CacheInvalidateResponse */
        CacheInvalidateResponse: {
            /** Scope */
            scope: string;
            /** Deleted */
            deleted: {
                [key: string]: number | null;
            };
            /**
             * Redis
             * @enum {string}
             */
            redis: "disabled" | "connected" | "unavailable";
        };
        /** CacheStatsResponse */
        CacheStatsResponse: {
            health: components["schemas"]["CacheHealthResponse"];
            /** Optimizer Results */
            optimizer_results: Record<string, never>;
            /** Spread Results */
            spread_results: Record<string, never>;
            /** Configuration */
            configuration: Record<string, never>;
        };
        /** CampaignCompareRequest */
        CampaignCompareRequest: {
            /** Algorithms */
            algorithms?: ("blii" | "greedy" | "celf" | "celf_pp" | "community" | "prefilter_celf" | "growth_recency")[] | null;
        };
        /** CampaignConfig */
        CampaignConfig: {
            /** Niche Filter */
            niche_filter?: string | null;
            /** Industry Filter */
            industry_filter?: string | null;
            /** Max Seeds */
            max_seeds?: number | null;
            /**
             * Active Only
             * @default true
             */
            active_only: boolean;
            /**
             * Locked Seed Ids
             * @default []
             */
            locked_seed_ids: string[];
            /**
             * Keywords
             * @default []
             */
            keywords: string[];
            /** Algorithm */
            algorithm: string;
        };
        /** CampaignCreateRequest */
        CampaignCreateRequest: {
            /** Niche Filter */
            niche_filter?: string | null;
            /** Industry Filter */
            industry_filter?: string | null;
            /** Max Seeds */
            max_seeds?: number | null;
            /**
             * Active Only
             * @default true
             */
            active_only: boolean;
            /** Locked Seed Ids */
            locked_seed_ids?: string[];
            /** Keywords */
            keywords?: string[];
            /**
             * Algorithm
             * @default celf
             * @enum {string}
             */
            algorithm: "blii" | "greedy" | "celf" | "celf_pp" | "community" | "prefilter_celf" | "growth_recency";
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            /**
             * Budget
             * @description INR, > 0 and <= 100,000,000
             */
            budget: number;
        };
        /** CampaignDeletedResponse */
        CampaignDeletedResponse: {
            /** Campaign Id */
            campaign_id: string;
            /** Deleted */
            deleted: boolean;
        };
        /** CampaignDetail */
        CampaignDetail: {
            /** Campaign Id */
            campaign_id: string;
            /** Owner */
            owner: string;
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            /** Budget */
            budget: number;
            config: components["schemas"]["CampaignConfig"];
            /** Portfolio */
            portfolio: components["schemas"]["PortfolioMember"][];
            /** Portfolio Total Cost */
            portfolio_total_cost: number;
            /** Portfolio Run Id */
            portfolio_run_id?: string | null;
            /** Created At */
            created_at: string;
            /** Updated At */
            updated_at: string;
            /** Recent Runs */
            recent_runs: components["schemas"]["CampaignRunSummary"][];
        };
        /** CampaignListResponse */
        CampaignListResponse: {
            /** Count */
            count: number;
            /** Items */
            items: components["schemas"]["CampaignSummary"][];
        };
        /** CampaignOptimizeRequest */
        CampaignOptimizeRequest: {
            /**
             * Algorithm
             * @description default: the campaign's saved algorithm
             */
            algorithm?: ("blii" | "greedy" | "celf" | "celf_pp" | "community" | "prefilter_celf" | "growth_recency") | null;
        };
        /**
         * CampaignPortfolioRequest
         * @description Select the portfolio from one of the campaign's optimisation runs, or give the seed ids.
         */
        CampaignPortfolioRequest: {
            /** Run Id */
            run_id?: string | null;
            /** Seed Ids */
            seed_ids?: string[] | null;
        };
        /** CampaignRankingItem */
        CampaignRankingItem: {
            /** Rank */
            rank: number;
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Niche */
            niche: string;
            /** Industry */
            industry: string;
            /** Platform */
            platform?: string | null;
            /** Followers */
            followers?: number | null;
            /** Cost Quote */
            cost_quote?: number | null;
            /** Account Active */
            account_active: boolean;
            /** Keyword Relevance Score */
            keyword_relevance_score: number;
            /** Semantic Similarity Score */
            semantic_similarity_score?: number | null;
            /** Sentiment Score */
            sentiment_score?: number | null;
            /** Final Relevance Score */
            final_relevance_score: number;
            /** Score Breakdown */
            score_breakdown: {
                [key: string]: number;
            };
            /** Matched Keywords */
            matched_keywords: string[];
            /** Unmatched Keywords */
            unmatched_keywords: string[];
            /** Matched Text Terms */
            matched_text_terms: string[];
            /** Explanation */
            explanation: string;
            /** Tie Break Value */
            tie_break_value?: number | null;
            /** Expected Spread Singleton */
            expected_spread_singleton: number;
            /** Campaign Score */
            campaign_score: number;
        };
        /** CampaignRankingResponse */
        CampaignRankingResponse: {
            /** Method */
            method: string;
            query: components["schemas"]["ParsedQueryInfo"];
            /** Component Weights */
            component_weights: {
                [key: string]: number;
            };
            /** Min Score */
            min_score: number;
            /** Top N */
            top_n: number;
            /** Total Matches */
            total_matches: number;
            /** Excluded Below Threshold */
            excluded_below_threshold: number;
            /** Scoring */
            scoring: Record<string, never>;
            /** Items */
            items: components["schemas"]["CampaignRankingItem"][];
            capabilities: components["schemas"]["NLPCapabilities"];
            /** Message */
            message?: string | null;
        };
        /**
         * CampaignRelevanceRequest
         * @description Campaign brief. At least one of keywords, niches, industries, campaign_name,
         *     campaign_description or target_audience must carry content.
         */
        CampaignRelevanceRequest: {
            /** Campaign Name */
            campaign_name?: string | null;
            /** Campaign Description */
            campaign_description?: string | null;
            /**
             * Industries
             * @description industry names or aliases from /api/v1/nlp/capabilities
             */
            industries?: string[];
            /**
             * Niches
             * @description niche names or aliases
             */
            niches?: string[];
            /** Keywords */
            keywords?: string[];
            /** Target Audience */
            target_audience?: string | null;
            /**
             * Min Score
             * @description creators with final_relevance_score below this are excluded
             * @default 0
             */
            min_score: number;
            /**
             * Top N
             * @default 20
             */
            top_n: number;
            /**
             * Active Only
             * @default true
             */
            active_only: boolean;
            /**
             * Tie Break
             * @description orders creators with equal scores; never changes a score
             * @default expected_spread
             * @enum {string}
             */
            tie_break: "expected_spread" | "engagement_rate" | "followers" | "influencer_id";
        };
        /** CampaignRelevanceResponse */
        CampaignRelevanceResponse: {
            /** Method */
            method: string;
            query: components["schemas"]["ParsedQueryInfo"];
            /** Component Weights */
            component_weights: {
                [key: string]: number;
            };
            /** Final Weights */
            final_weights: {
                [key: string]: number;
            };
            /** Min Score */
            min_score: number;
            /** Top N */
            top_n: number;
            /** Active Only */
            active_only: boolean;
            /** Tie Break */
            tie_break: string;
            /** Total Scored */
            total_scored: number;
            /** Excluded Inactive */
            excluded_inactive: number;
            /** Excluded Below Threshold */
            excluded_below_threshold: number;
            /** Total Matches */
            total_matches: number;
            /** Items */
            items: components["schemas"]["RelevanceItem"][];
            capabilities: components["schemas"]["NLPCapabilities"];
            /** Vocabulary Version */
            vocabulary_version: string;
            /** Dataset Version */
            dataset_version: string;
            /** Message */
            message?: string | null;
            /** Note */
            note: string;
        };
        /** CampaignRequest */
        CampaignRequest: {
            /**
             * Budget
             * @description INR, > 0 and <= 100,000,000
             * @default 50000
             */
            budget: number;
            /**
             * Niche Filter
             * @description case-insensitive substring of a niche; '' or 'all' = no filter
             */
            niche_filter?: string | null;
            /**
             * Industry Filter
             * @description case-insensitive substring of an industry
             */
            industry_filter?: string | null;
            /**
             * Max Seeds
             * @description optional seed-count limit
             */
            max_seeds?: number | null;
            /**
             * Candidate Fraction
             * @description shortlist size for prefilter_celf
             * @default 0.3
             */
            candidate_fraction: number;
            /**
             * Community Allocation
             * @default size
             * @enum {string}
             */
            community_allocation: "size" | "influence";
            /** Max Seeds Per Community */
            max_seeds_per_community?: number | null;
            /** Max Budget Share Per Community */
            max_budget_share_per_community?: number | null;
            /**
             * Reallocate Leftover
             * @default true
             */
            reallocate_leftover: boolean;
            /**
             * Locked Seed Ids
             * @description creators every portfolio must contain; paid from the budget
             */
            locked_seed_ids?: string[];
            /**
             * Active Only
             * @description False also makes inactive accounts eligible
             * @default true
             */
            active_only: boolean;
            /**
             * Use Cache
             * @description false: skip the cached result and compute afresh (the fresh result replaces the cached one). Results are deterministic for identical inputs, so a cached and a fresh result are equal
             * @default true
             */
            use_cache: boolean;
        };
        /** CampaignRunListResponse */
        CampaignRunListResponse: {
            /** Campaign Id */
            campaign_id: string;
            /** Count */
            count: number;
            /** Items */
            items: components["schemas"]["CampaignRunSummary"][];
        };
        /**
         * CampaignRunResponse
         * @description One persisted run; exactly one of the result fields is set for a completed run.
         */
        CampaignRunResponse: {
            /** Campaign Id */
            campaign_id: string;
            run: components["schemas"]["CampaignRunSummary"];
            optimization?: components["schemas"]["OptimizationResponse"] | null;
            simulation?: components["schemas"]["MonteCarloResponse"] | null;
            relevance?: components["schemas"]["CampaignRelevanceResponse"] | null;
            comparison?: components["schemas"]["CompareResponse"] | null;
        };
        /** CampaignRunSummary */
        CampaignRunSummary: {
            /** Run Id */
            run_id: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "optimization" | "simulation" | "comparison" | "relevance";
            /** Algorithm */
            algorithm?: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "failed" | "cancelled";
            /** Job Id */
            job_id?: string | null;
            /** Created At */
            created_at: string;
            /** Finished At */
            finished_at?: string | null;
            /** Error */
            error?: string | null;
            /** Budget */
            budget?: number | null;
            /**
             * Seed Ids
             * @default []
             */
            seed_ids: string[];
            /** Seed Count */
            seed_count?: number | null;
            /** Total Cost */
            total_cost?: number | null;
            /** Expected Spread */
            expected_spread?: number | null;
            /** Confidence Interval */
            confidence_interval?: number[] | null;
            /** Simulation Count */
            simulation_count?: number | null;
            /** Random Seed */
            random_seed?: number | null;
            /** Leader */
            leader?: string | null;
            /** Total Matches */
            total_matches?: number | null;
            /** Dataset Version */
            dataset_version?: string | null;
        };
        /** CampaignSimulateRequest */
        CampaignSimulateRequest: {
            /**
             * Seed Ids
             * @description default: the campaign's selected portfolio
             */
            seed_ids?: string[] | null;
            /**
             * Num Simulations
             * @default 500
             */
            num_simulations: number;
            /**
             * Random Seed
             * @default 2026
             */
            random_seed: number;
        };
        /** CampaignSummary */
        CampaignSummary: {
            /** Campaign Id */
            campaign_id: string;
            /** Name */
            name: string;
            /** Description */
            description?: string | null;
            /** Budget */
            budget: number;
            /** Algorithm */
            algorithm: string;
            /** Portfolio Size */
            portfolio_size: number;
            /** Run Count */
            run_count: number;
            /** Created At */
            created_at: string;
            /** Updated At */
            updated_at: string;
        };
        /**
         * CampaignUpdateRequest
         * @description Partial update: only the fields present are changed.
         */
        CampaignUpdateRequest: {
            /** Name */
            name?: string | null;
            /** Description */
            description?: string | null;
            /** Budget */
            budget?: number | null;
            /** Niche Filter */
            niche_filter?: string | null;
            /** Industry Filter */
            industry_filter?: string | null;
            /** Max Seeds */
            max_seeds?: number | null;
            /** Active Only */
            active_only?: boolean | null;
            /** Locked Seed Ids */
            locked_seed_ids?: string[] | null;
            /** Keywords */
            keywords?: string[] | null;
            /** Algorithm */
            algorithm?: ("blii" | "greedy" | "celf" | "celf_pp" | "community" | "prefilter_celf" | "growth_recency") | null;
        };
        /** Capability */
        Capability: {
            /** Available */
            available: boolean;
            /** Reason */
            reason: string;
        };
        /** ClosenessMethod */
        ClosenessMethod: {
            /** Direction */
            direction: string;
            /** Normalization */
            normalization: string;
            /** Weighted Distance */
            weighted_distance?: string | null;
        } & {
            [key: string]: unknown;
        };
        /** CommunitiesResponse */
        CommunitiesResponse: {
            /** Dataset Version */
            dataset_version: string;
            /** Modularity */
            modularity: number;
            /** Count */
            count: number;
            distribution: components["schemas"]["CommunityDistribution"];
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Items */
            items: components["schemas"]["CommunitySummary"][];
            /** Metadata */
            metadata: Record<string, never>;
        };
        /** CommunityDistribution */
        CommunityDistribution: {
            /** Communities */
            communities: number;
            /** Largest */
            largest: number;
            /** Smallest */
            smallest: number;
            /** Sizes Desc */
            sizes_desc: number[];
            /** Histogram */
            histogram: {
                [key: string]: number;
            };
        };
        /** CommunityResponse */
        CommunityResponse: {
            /** Community Id */
            community_id: number;
            /** Size */
            size: number;
            /** Active Members */
            active_members: number;
            /** Internal Edges */
            internal_edges: number;
            /** Edges Out Of Community */
            edges_out_of_community: number;
            /** Edges Into Community */
            edges_into_community: number;
            /** Top Industries */
            top_industries: components["schemas"]["CompositionItem"][];
            /** Top Niches */
            top_niches: components["schemas"]["CompositionItem"][];
            /** Top Platforms */
            top_platforms: components["schemas"]["CompositionItem"][];
            /** Dataset Version */
            dataset_version: string;
            /** Modularity */
            modularity: number;
        };
        /** CommunitySubgraphResponse */
        CommunitySubgraphResponse: {
            /** Nodes */
            nodes: components["schemas"]["TopologyNode"][];
            /** Edges */
            edges: components["schemas"]["EdgeRecord"][];
            meta: components["schemas"]["TopologyMeta"];
            community: components["schemas"]["CommunitySummary"];
        };
        /** CommunitySummary */
        CommunitySummary: {
            /** Community Id */
            community_id: number;
            /** Size */
            size: number;
            /** Active Members */
            active_members: number;
            /** Internal Edges */
            internal_edges: number;
            /** Edges Out Of Community */
            edges_out_of_community: number;
            /** Edges Into Community */
            edges_into_community: number;
            /** Top Industries */
            top_industries: components["schemas"]["CompositionItem"][];
            /** Top Niches */
            top_niches: components["schemas"]["CompositionItem"][];
            /** Top Platforms */
            top_platforms: components["schemas"]["CompositionItem"][];
        };
        /** CompareRequest */
        CompareRequest: {
            /**
             * Budget
             * @description INR, > 0 and <= 100,000,000
             * @default 50000
             */
            budget: number;
            /**
             * Niche Filter
             * @description case-insensitive substring of a niche; '' or 'all' = no filter
             */
            niche_filter?: string | null;
            /**
             * Industry Filter
             * @description case-insensitive substring of an industry
             */
            industry_filter?: string | null;
            /**
             * Max Seeds
             * @description optional seed-count limit
             */
            max_seeds?: number | null;
            /**
             * Candidate Fraction
             * @description shortlist size for prefilter_celf
             * @default 0.3
             */
            candidate_fraction: number;
            /**
             * Community Allocation
             * @default size
             * @enum {string}
             */
            community_allocation: "size" | "influence";
            /** Max Seeds Per Community */
            max_seeds_per_community?: number | null;
            /** Max Budget Share Per Community */
            max_budget_share_per_community?: number | null;
            /**
             * Reallocate Leftover
             * @default true
             */
            reallocate_leftover: boolean;
            /**
             * Locked Seed Ids
             * @description creators every portfolio must contain; paid from the budget
             */
            locked_seed_ids?: string[];
            /**
             * Active Only
             * @description False also makes inactive accounts eligible
             * @default true
             */
            active_only: boolean;
            /**
             * Use Cache
             * @description false: skip the cached result and compute afresh (the fresh result replaces the cached one). Results are deterministic for identical inputs, so a cached and a fresh result are equal
             * @default true
             */
            use_cache: boolean;
            /**
             * Algorithms
             * @description default: every optimizer
             */
            algorithms?: ("blii" | "greedy" | "celf" | "celf_pp" | "community" | "prefilter_celf" | "growth_recency")[] | null;
        };
        /** CompareResponse */
        CompareResponse: {
            /** Budget */
            budget: number;
            /** Filters */
            filters: {
                [key: string]: string | null;
            };
            /** Algorithms */
            algorithms: string[];
            /** Ranking By Expected Spread */
            ranking_by_expected_spread: string[];
            /** Methodology */
            methodology: Record<string, never>;
            /** Results */
            results: {
                [key: string]: components["schemas"]["OptimizationResponse"];
            };
            /**
             * Failures
             * @default {}
             */
            failures: {
                [key: string]: string;
            };
            /** Execution Time Ms */
            execution_time_ms: number;
        };
        /** ComponentStats */
        ComponentStats: {
            /** Count */
            count: number;
            /** Largest */
            largest: number;
            /** Largest Share */
            largest_share: number;
        };
        /** CompositionItem */
        CompositionItem: {
            /** Value */
            value?: string | null;
            /** Count */
            count: number;
            /** Share */
            share: number;
        };
        /** DashboardAnalytics */
        DashboardAnalytics: {
            /** Config Hash */
            config_hash: string;
            /** Computed At */
            computed_at?: string | null;
            /** Score Weights */
            score_weights: {
                [key: string]: number;
            };
            /** Influence Score Type */
            influence_score_type: string;
        };
        /** DashboardCommunities */
        DashboardCommunities: {
            /** Count */
            count: number;
            /** Modularity */
            modularity: number;
            distribution: components["schemas"]["CommunityDistribution"];
        };
        /** DashboardNetwork */
        DashboardNetwork: {
            /** Num Nodes */
            num_nodes: number;
            /** Num Edges */
            num_edges: number;
            /** Active Nodes */
            active_nodes: number;
            /** Density */
            density: number;
            /** Reciprocity */
            reciprocity: number;
            /** Isolated Nodes */
            isolated_nodes: number;
            weakly_connected_components: components["schemas"]["ComponentStats"];
            strongly_connected_components: components["schemas"]["ComponentStats"];
            /** Edge Probability */
            edge_probability: {
                [key: string]: number;
            };
        };
        /** DashboardResponse */
        DashboardResponse: {
            dataset: components["schemas"]["DatasetMetadataResponse"];
            network: components["schemas"]["DashboardNetwork"];
            /** Top Influencers */
            top_influencers: components["schemas"]["NodeSummary"][];
            communities: components["schemas"]["DashboardCommunities"];
            /** Top Communities */
            top_communities: components["schemas"]["CommunitySummary"][];
            /** Optimizers */
            optimizers: components["schemas"]["OptimizerInfo"][];
            analytics: components["schemas"]["DashboardAnalytics"];
        };
        /** DatasetMetadataResponse */
        DatasetMetadataResponse: {
            /** Schema Version */
            schema_version: string;
            /** Dataset Version */
            dataset_version: string;
            /** Fingerprint */
            fingerprint: string;
            /** Fingerprint Verified */
            fingerprint_verified: boolean;
            /** Num Nodes */
            num_nodes: number;
            /** Num Edges */
            num_edges: number;
            /** Generation Seed */
            generation_seed?: number | null;
            /** Generated At */
            generated_at?: string | null;
            /** Validation Status */
            validation_status: string;
            /** Validation Failed */
            validation_failed: string[];
            /** Validation Warnings */
            validation_warnings: string[];
            /** Synthetic */
            synthetic: boolean;
            /** Edge Semantics */
            edge_semantics: string;
        };
        /** DegreeStats */
        DegreeStats: {
            /** Mean */
            mean: number;
            /** Std */
            std: number;
            /** Min */
            min: number;
            /** P25 */
            p25: number;
            /** Median */
            median: number;
            /** P75 */
            p75: number;
            /** Max */
            max: number;
            /** Histogram */
            histogram: {
                [key: string]: number;
            };
            /** Zero */
            zero?: number | null;
        };
        /** EdgeDetailsResponse */
        EdgeDetailsResponse: {
            /** Dataset Version */
            dataset_version: string;
            edge: components["schemas"]["EdgeRecord"];
            reverse_edge?: components["schemas"]["EdgeRecord"] | null;
            source: components["schemas"]["NodeSummary"];
            target: components["schemas"]["NodeSummary"];
        };
        /** EdgeRecord */
        EdgeRecord: {
            /** Source */
            source: string;
            /** Target */
            target: string;
            /** Activation Probability */
            activation_probability: number;
            /** Influence Probability */
            influence_probability?: number | null;
            /** Reciprocal */
            reciprocal: boolean;
            /** Interaction Frequency */
            interaction_frequency?: number | null;
            /** Interaction Count */
            interaction_count?: number | null;
            /** Collaboration Count */
            collaboration_count?: number | null;
            /** Response Rate */
            response_rate?: number | null;
            /** Relationship Duration */
            relationship_duration?: number | null;
            /** Relationship Type */
            relationship_type?: string | null;
            /** Last Interaction */
            last_interaction?: number | null;
            /** Audience Overlap */
            audience_overlap?: number | null;
        };
        /** EgoResponse */
        EgoResponse: {
            /** Nodes */
            nodes: components["schemas"]["TopologyNode"][];
            /** Edges */
            edges: components["schemas"]["EdgeRecord"][];
            meta: components["schemas"]["TopologyMeta"];
            /** Center Node */
            center_node: string;
            /** Total Neighbors */
            total_neighbors: number;
            center: components["schemas"]["NodeDetailsResponse"];
            /** Incoming */
            incoming: components["schemas"]["EdgeRecord"][];
            /** Outgoing */
            outgoing: components["schemas"]["EdgeRecord"][];
        };
        /** EngineInfoResponse */
        EngineInfoResponse: {
            /** Engine Version */
            engine_version: string;
            /** Nodes */
            nodes: number;
            /** Edges */
            edges: number;
            /** Eligible Node Count */
            eligible_node_count: number;
            /** Dataset Hash */
            dataset_hash: string;
            probability_model: components["schemas"]["ProbabilityModelInfo"];
            /** Edge Probability Mean */
            edge_probability_mean: number;
            /** Optimizer Worlds */
            optimizer_worlds: {
                [key: string]: number;
            };
            /** Evaluation Worlds */
            evaluation_worlds: {
                [key: string]: number;
            };
            /** Cache */
            cache: Record<string, never>;
        };
        /** ErrorResponse */
        ErrorResponse: {
            /** Detail */
            detail: unknown;
        };
        /** EvaluationInfo */
        EvaluationInfo: {
            /** Simulation Count */
            simulation_count: number;
            /** Random Seed */
            random_seed: number;
            /** Standard Deviation */
            standard_deviation: number;
            /** Confidence Interval */
            confidence_interval: number[];
            /** Eligible Node Count */
            eligible_node_count: number;
            /** Probability Model Hash */
            probability_model_hash: string;
            /** Evaluation Time Ms */
            evaluation_time_ms: number;
        };
        /** GraphStatsResponse */
        GraphStatsResponse: {
            /** Dataset Version */
            dataset_version: string;
            /** Num Nodes */
            num_nodes: number;
            /** Num Edges */
            num_edges: number;
            /** Density */
            density: number;
            /** Reciprocity */
            reciprocity: number;
            /** Is Dag */
            is_dag: boolean;
            /** Share Edges Low To High Id */
            share_edges_low_to_high_id: number;
            /** Isolated Nodes */
            isolated_nodes: number;
            in_degree: components["schemas"]["DegreeStats"];
            out_degree: components["schemas"]["DegreeStats"];
            /** Weakly Connected Components */
            weakly_connected_components: {
                [key: string]: number;
            };
            /** Strongly Connected Components */
            strongly_connected_components: {
                [key: string]: number;
            };
            /** Edge Probability */
            edge_probability: {
                [key: string]: number;
            };
            /** Cost */
            cost: {
                [key: string]: number | null;
            };
            /** Industry Distribution */
            industry_distribution: {
                [key: string]: number;
            };
            /** Niche Distribution */
            niche_distribution: {
                [key: string]: number;
            };
            /** Platform Distribution */
            platform_distribution: {
                [key: string]: number;
            };
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** HealthResponse */
        HealthResponse: {
            /**
             * Status
             * @constant
             */
            status: "ok";
            /** Version */
            version: string;
            /** Graph Loaded */
            graph_loaded: boolean;
            /** Uptime S */
            uptime_s: number;
        };
        /** InfluenceScore */
        InfluenceScore: {
            /** Score */
            score: number;
            /** Weights */
            weights: {
                [key: string]: number;
            };
            /** Contributions */
            contributions: {
                [key: string]: number;
            };
            /** Normalized Inputs */
            normalized_inputs: {
                [key: string]: number;
            };
            /** Raw Inputs */
            raw_inputs: {
                [key: string]: number;
            };
            /** Type */
            type: string;
        };
        /** JobCreatedResponse */
        JobCreatedResponse: {
            /** Job Id */
            job_id: string;
            /**
             * Status
             * @constant
             */
            status: "queued";
            /** Status Url */
            status_url: string;
            /** Campaign Id */
            campaign_id?: string | null;
            /** Run Id */
            run_id?: string | null;
            /** Retry Of */
            retry_of?: string | null;
            /**
             * Attempt
             * @default 1
             */
            attempt: number;
        };
        /** JobListResponse */
        JobListResponse: {
            /** Count */
            count: number;
            /** Items */
            items: components["schemas"]["JobSummary"][];
        };
        /** JobStatusResponse */
        JobStatusResponse: {
            /** Job Id */
            job_id: string;
            /** Kind */
            kind: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "failed" | "cancelled";
            /** Created At */
            created_at: string;
            /** Started At */
            started_at?: string | null;
            /** Finished At */
            finished_at?: string | null;
            /** Cancel Requested */
            cancel_requested: boolean;
            /** Error */
            error?: string | null;
            /** Campaign Id */
            campaign_id?: string | null;
            /** Retry Of */
            retry_of?: string | null;
            /**
             * Attempt
             * @default 1
             */
            attempt: number;
            /** Duration S */
            duration_s?: number | null;
            result?: components["schemas"]["CompareResponse"] | null;
        };
        /** JobSummary */
        JobSummary: {
            /** Job Id */
            job_id: string;
            /** Kind */
            kind: string;
            /**
             * Status
             * @enum {string}
             */
            status: "queued" | "running" | "completed" | "failed" | "cancelled";
            /** Campaign Id */
            campaign_id?: string | null;
            /** Retry Of */
            retry_of?: string | null;
            /**
             * Attempt
             * @default 1
             */
            attempt: number;
            /** Created At */
            created_at: string;
            /** Started At */
            started_at?: string | null;
            /** Finished At */
            finished_at?: string | null;
            /** Duration S */
            duration_s?: number | null;
            /** Error */
            error?: string | null;
        };
        /** LogoutResponse */
        LogoutResponse: {
            /** Message */
            message: string;
            /** Revoked Until */
            revoked_until: string;
        };
        /** LouvainMethod */
        LouvainMethod: {
            /** Seed */
            seed: number;
            /** Resolution */
            resolution: number;
            /** Weighted */
            weighted: boolean;
            /** Weight */
            weight?: string | null;
            /** Modularity */
            modularity: number;
            /** Communities */
            communities: number;
            /** Id Order */
            id_order?: string | null;
        } & {
            [key: string]: unknown;
        };
        /** MarginalGainRequest */
        MarginalGainRequest: {
            /** Seed Ids */
            seed_ids?: string[];
            /** Candidate Id */
            candidate_id: string;
            /**
             * Num Simulations
             * @default 500
             */
            num_simulations: number;
            /**
             * Random Seed
             * @default 2026
             */
            random_seed: number;
            /**
             * Use Cache
             * @description false: skip the cached spread and recompute it. The same random_seed reproduces the same worlds; use a different random_seed for an independent experiment
             * @default true
             */
            use_cache: boolean;
        };
        /** MarginalGainResponse */
        MarginalGainResponse: {
            /** Seed Ids */
            seed_ids: string[];
            /** Candidate Id */
            candidate_id: string;
            /** Spread Without */
            spread_without: number;
            /** Spread With */
            spread_with: number;
            /** Marginal Gain */
            marginal_gain: number;
            /** Simulation Count */
            simulation_count: number;
            /** Random Seed */
            random_seed: number;
            /** Dataset Hash */
            dataset_hash: string;
            probability_model: components["schemas"]["ProbabilityModelInfo"];
        };
        /** MonteCarloRequest */
        MonteCarloRequest: {
            /** Seed Ids */
            seed_ids: string[];
            /**
             * Num Simulations
             * @default 500
             */
            num_simulations: number;
            /**
             * Random Seed
             * @default 2026
             */
            random_seed: number;
            /**
             * Use Cache
             * @description false: skip the cached spread and recompute it. The same random_seed reproduces the same worlds; use a different random_seed for an independent experiment
             * @default true
             */
            use_cache: boolean;
        };
        /** MonteCarloResponse */
        MonteCarloResponse: {
            /** Seed Ids */
            seed_ids: string[];
            /** Expected Spread */
            expected_spread: number;
            /** Standard Deviation */
            standard_deviation: number;
            /** Standard Error */
            standard_error: number;
            /** Confidence Interval */
            confidence_interval: number[];
            /** Confidence Level */
            confidence_level: number;
            /** Trial Percentile Interval */
            trial_percentile_interval: number[];
            /** Min Spread */
            min_spread: number;
            /** Max Spread */
            max_spread: number;
            /** Activated Node Count */
            activated_node_count: number;
            /** Spread Percentage */
            spread_percentage: number;
            /** Eligible Node Count */
            eligible_node_count: number;
            /** Simulation Count */
            simulation_count: number;
            /** Random Seed */
            random_seed: number;
            /** Dataset Hash */
            dataset_hash: string;
            probability_model: components["schemas"]["ProbabilityModelInfo"];
            /** Method */
            method: string;
            /** Cached */
            cached: boolean;
            /** Cascade Distribution */
            cascade_distribution: number[];
            /** Seed Followers Total */
            seed_followers_total: number;
        };
        /** NLPCapabilities */
        NLPCapabilities: {
            keyword_relevance: components["schemas"]["Capability"];
            semantic_similarity: components["schemas"]["Capability"];
            sentiment: components["schemas"]["Capability"];
        };
        /** NLPCapabilitiesResponse */
        NLPCapabilitiesResponse: {
            capabilities: components["schemas"]["NLPCapabilities"];
            /** Text Inventory */
            text_inventory: components["schemas"]["TextInventoryItem"][];
            /** Column Types */
            column_types: {
                [key: string]: {
                    [key: string]: string;
                };
            };
            /** Vocabulary */
            vocabulary: Record<string, never>;
            /** Industries */
            industries: {
                [key: string]: string[];
            };
            /** Niches */
            niches: {
                [key: string]: components["schemas"]["NicheTerms"];
            };
        };
        /** NeighborItem */
        NeighborItem: {
            /** Source */
            source: string;
            /** Target */
            target: string;
            /** Activation Probability */
            activation_probability: number;
            /** Influence Probability */
            influence_probability?: number | null;
            /** Reciprocal */
            reciprocal: boolean;
            /** Interaction Frequency */
            interaction_frequency?: number | null;
            /** Interaction Count */
            interaction_count?: number | null;
            /** Collaboration Count */
            collaboration_count?: number | null;
            /** Response Rate */
            response_rate?: number | null;
            /** Relationship Duration */
            relationship_duration?: number | null;
            /** Relationship Type */
            relationship_type?: string | null;
            /** Last Interaction */
            last_interaction?: number | null;
            /** Audience Overlap */
            audience_overlap?: number | null;
            neighbor: components["schemas"]["NodeSummary"];
        };
        /** NeighborPage */
        NeighborPage: {
            /** Total */
            total: number;
            /** Items */
            items: components["schemas"]["NeighborItem"][];
        };
        /** NeighborsResponse */
        NeighborsResponse: {
            /** Influencer Id */
            influencer_id: string;
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            incoming?: components["schemas"]["NeighborPage"] | null;
            outgoing?: components["schemas"]["NeighborPage"] | null;
        };
        /** NicheTerms */
        NicheTerms: {
            /** Industry */
            industry: string;
            /** Aliases */
            aliases: string[];
            /** Synonyms */
            synonyms: string[];
        };
        /** NodeDetailsResponse */
        NodeDetailsResponse: {
            /** Dataset Version */
            dataset_version: string;
            /** Config Hash */
            config_hash: string;
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Industry */
            industry?: string | null;
            /** Niche */
            niche?: string | null;
            /** Platform */
            platform?: string | null;
            /** Followers */
            followers?: number | null;
            /** Engagement Rate */
            engagement_rate?: number | null;
            /** Cost Quote */
            cost_quote?: number | null;
            /** Account Active */
            account_active?: boolean | null;
            /** Community Id */
            community_id: number;
            /** Degree Metrics */
            degree_metrics: {
                [key: string]: number;
            };
            /** Weighted Strength */
            weighted_strength: {
                [key: string]: number;
            };
            /** Pagerank */
            pagerank: number;
            /** Betweenness */
            betweenness: number;
            /** Betweenness Unweighted */
            betweenness_unweighted: number;
            /** Closeness */
            closeness: number;
            /** Closeness Weighted */
            closeness_weighted: number;
            influence_score: components["schemas"]["InfluenceScore"];
            expected_spread_singleton?: components["schemas"]["SingletonSpread"] | null;
            /** Rank */
            rank: {
                [key: string]: number;
            };
            /** Normalized */
            normalized: {
                [key: string]: number;
            };
        };
        /** NodeSummary */
        NodeSummary: {
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Industry */
            industry?: string | null;
            /** Niche */
            niche?: string | null;
            /** Platform */
            platform?: string | null;
            /** Followers */
            followers?: number | null;
            /** Engagement Rate */
            engagement_rate?: number | null;
            /** Cost Quote */
            cost_quote?: number | null;
            /** Account Active */
            account_active?: boolean | null;
            /** Community Id */
            community_id: number;
            /** In Degree */
            in_degree: number;
            /** Out Degree */
            out_degree: number;
            /** Out Strength */
            out_strength: number;
            /** Pagerank */
            pagerank: number;
            /** Betweenness */
            betweenness: number;
            /** Degree Centrality */
            degree_centrality?: number | null;
            /** Closeness */
            closeness: number;
            /** Influence Score */
            influence_score: number;
            /** Expected Spread Singleton */
            expected_spread_singleton?: number | null;
        };
        /** OptimizationResponse */
        OptimizationResponse: {
            /** Algorithm */
            algorithm: string;
            /** Algorithm Name */
            algorithm_name: string;
            /** Implementation Type */
            implementation_type: string;
            /**
             * Classification
             * @enum {string}
             */
            classification: "approximation" | "heuristic";
            /** Approximation Guarantee */
            approximation_guarantee: string;
            /** Budget */
            budget: number;
            /** Selected Influencers */
            selected_influencers: components["schemas"]["SelectedInfluencer"][];
            /** Seed Ids */
            seed_ids: string[];
            /** Seed Count */
            seed_count: number;
            /** Total Cost */
            total_cost: number;
            /** Remaining Budget */
            remaining_budget: number;
            /** Expected Ic Spread */
            expected_ic_spread: number;
            /** Spread Percentage */
            spread_percentage: number;
            /** Cost Per Activated Node */
            cost_per_activated_node?: number | null;
            /** Marginal Gain History */
            marginal_gain_history: number[];
            /** Execution Time Ms */
            execution_time_ms: number;
            /** Gain Evaluations */
            gain_evaluations: number;
            /** Optimizer World Spread */
            optimizer_world_spread: number;
            /** Dataset Hash */
            dataset_hash: string;
            evaluation: components["schemas"]["EvaluationInfo"];
            /** Seed Followers Total */
            seed_followers_total: number;
            /** Details */
            details: Record<string, never>;
            /** Message */
            message?: string | null;
            /** Deprecated Path */
            deprecated_path?: string | null;
            /**
             * Cached
             * @default false
             */
            cached: boolean;
        };
        /** OptimizerInfo */
        OptimizerInfo: {
            /** Key */
            key: string;
            /** Name */
            name: string;
            /** Classification */
            classification: string;
            /** Endpoint */
            endpoint: string;
        };
        /** PagerankMethod */
        PagerankMethod: {
            /** Graph */
            graph: string;
            /** Weight */
            weight?: string | null;
            /** Alpha */
            alpha: number;
            /** Tol */
            tol?: number | null;
            /** Max Iter */
            max_iter?: number | null;
            /** Dangling */
            dangling?: string | null;
            /** Normalization */
            normalization: string;
        } & {
            [key: string]: unknown;
        };
        /** ParsedQueryInfo */
        ParsedQueryInfo: {
            /** Keywords */
            keywords: string[];
            /** Ignored Terms */
            ignored_terms: string[];
            /** Unmatched Keywords */
            unmatched_keywords: string[];
            /** Keyword Terms */
            keyword_terms: components["schemas"]["ParsedTerm"][];
            /** Resolved Niches */
            resolved_niches: string[];
            /** Resolved Industries */
            resolved_industries: string[];
            /** Campaign Text Supplied */
            campaign_text_supplied: boolean;
            /** Campaign Text Terms */
            campaign_text_terms: components["schemas"]["ParsedTerm"][];
        };
        /** ParsedTerm */
        ParsedTerm: {
            /** Term */
            term: string;
            /** Phrase */
            phrase: string;
            /**
             * Kind
             * @enum {string}
             */
            kind: "niche_exact" | "niche_synonym" | "industry" | "partial_overlap";
            /** Target */
            target: string;
            /** Strength */
            strength: number;
        };
        /** PortfolioMember */
        PortfolioMember: {
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Industry */
            industry?: string | null;
            /** Niche */
            niche?: string | null;
            /** Cost */
            cost: number;
        };
        /**
         * ProbabilityModelInfo
         * @description Independent Cascade configuration used for every simulation (fixed per server).
         */
        ProbabilityModelInfo: {
            /** Model */
            model: string;
            /** Engine Version */
            engine_version?: string | null;
            /** Probability Attr */
            probability_attr: string;
            /** Overlap Adjustment */
            overlap_adjustment?: string | null;
            /** Overlap Attr */
            overlap_attr?: string | null;
            /** Overlap Strength */
            overlap_strength?: number | null;
            /** Missing Policy */
            missing_policy?: string | null;
            /** Model Hash */
            model_hash?: string | null;
        } & {
            [key: string]: unknown;
        };
        /** RankingItem */
        RankingItem: {
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Industry */
            industry?: string | null;
            /** Niche */
            niche?: string | null;
            /** Platform */
            platform?: string | null;
            /** Followers */
            followers?: number | null;
            /** Engagement Rate */
            engagement_rate?: number | null;
            /** Cost Quote */
            cost_quote?: number | null;
            /** Account Active */
            account_active?: boolean | null;
            /** Community Id */
            community_id: number;
            /** In Degree */
            in_degree: number;
            /** Out Degree */
            out_degree: number;
            /** Out Strength */
            out_strength: number;
            /** Pagerank */
            pagerank: number;
            /** Betweenness */
            betweenness: number;
            /** Degree Centrality */
            degree_centrality?: number | null;
            /** Closeness */
            closeness: number;
            /** Influence Score */
            influence_score: number;
            /** Expected Spread Singleton */
            expected_spread_singleton?: number | null;
            /** Value */
            value: number;
            /** Position */
            position: number;
            /** Global Rank */
            global_rank: number;
        };
        /** RankingResponse */
        RankingResponse: {
            /** Dataset Version */
            dataset_version: string;
            /** Config Hash */
            config_hash: string;
            /** Rank By */
            rank_by: string;
            /**
             * Order
             * @enum {string}
             */
            order: "asc" | "desc";
            /** Page */
            page: number;
            /** Page Size */
            page_size: number;
            /** Total */
            total: number;
            /** Pages */
            pages: number;
            /** Filters */
            filters: Record<string, never>;
            /** Score Weights */
            score_weights?: {
                [key: string]: number;
            } | null;
            /** Items */
            items: components["schemas"]["RankingItem"][];
        };
        /** ReadinessResponse */
        ReadinessResponse: {
            /** Ready */
            ready: boolean;
            /** Graph Loaded */
            graph_loaded: boolean;
            /** Graph Error */
            graph_error?: string | null;
            /** Dataset Version */
            dataset_version?: string | null;
            /** Data Validation Status */
            data_validation_status?: string | null;
            /** User Store */
            user_store: boolean;
            /**
             * Redis
             * @enum {string}
             */
            redis: "connected" | "unavailable" | "disabled";
            /** Spread Engine */
            spread_engine?: string | null;
            /** Optimizers */
            optimizers: string[];
            /** User Store Schema */
            user_store_schema?: number | null;
            /** State Digest */
            state_digest?: string | null;
            /** Graph Metrics */
            graph_metrics?: ("cache" | "computed" | "computed-uncached") | null;
            /** Worker Pid */
            worker_pid: number;
        };
        /** RegisterRequest */
        RegisterRequest: {
            /** Username */
            username: string;
            /**
             * Password
             * @description 8-72 characters and at most 72 bytes in UTF-8; a letter and a digit
             */
            password: string;
            /**
             * Email
             * @description unique, case-insensitive
             */
            email: string;
        };
        /** RegisterResponse */
        RegisterResponse: {
            /** Access Token */
            access_token: string;
            /**
             * Token Type
             * @default bearer
             * @constant
             */
            token_type: "bearer";
            /** Username */
            username: string;
            /** Expires In Minutes */
            expires_in_minutes: number;
            /** Message */
            message: string;
        };
        /** RelevanceItem */
        RelevanceItem: {
            /** Rank */
            rank: number;
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Niche */
            niche: string;
            /** Industry */
            industry: string;
            /** Platform */
            platform?: string | null;
            /** Followers */
            followers?: number | null;
            /** Cost Quote */
            cost_quote?: number | null;
            /** Account Active */
            account_active: boolean;
            /** Keyword Relevance Score */
            keyword_relevance_score: number;
            /** Semantic Similarity Score */
            semantic_similarity_score?: number | null;
            /** Sentiment Score */
            sentiment_score?: number | null;
            /** Final Relevance Score */
            final_relevance_score: number;
            /** Score Breakdown */
            score_breakdown: {
                [key: string]: number;
            };
            /** Matched Keywords */
            matched_keywords: string[];
            /** Unmatched Keywords */
            unmatched_keywords: string[];
            /** Matched Text Terms */
            matched_text_terms: string[];
            /** Explanation */
            explanation: string;
            /** Tie Break Value */
            tie_break_value?: number | null;
        };
        /** SampleResponse */
        SampleResponse: {
            /** Nodes */
            nodes: components["schemas"]["TopologyNode"][];
            /** Edges */
            edges: components["schemas"]["EdgeRecord"][];
            meta: components["schemas"]["TopologyMeta"];
            /** Total Graph Nodes */
            total_graph_nodes: number;
            /** Total Graph Edges */
            total_graph_edges: number;
        };
        /** SelectedInfluencer */
        SelectedInfluencer: {
            /** Selection Order */
            selection_order: number;
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Industry */
            industry?: string | null;
            /** Niche */
            niche?: string | null;
            /** Platform */
            platform?: string | null;
            /** Followers */
            followers?: number | null;
            /** Cost */
            cost: number;
            /** Remaining Budget Before */
            remaining_budget_before: number;
            /** Remaining Budget After */
            remaining_budget_after: number;
            /** Expected Spread Before */
            expected_spread_before: number;
            /** Expected Spread After */
            expected_spread_after: number;
            /** Marginal Gain */
            marginal_gain: number;
            /** Selection Ratio */
            selection_ratio: number;
            /** Community Id */
            community_id: number;
            /** Selection Reason */
            selection_reason: string;
            /**
             * Locked
             * @default false
             */
            locked: boolean;
            /** Account Active */
            account_active?: boolean | null;
            /** Pagerank */
            pagerank?: number | null;
            /** Influence Score */
            influence_score?: number | null;
        };
        /** SingletonSpread */
        SingletonSpread: {
            /** Value */
            value: number;
            /** Simulation Count */
            simulation_count: number;
            /** Random Seed */
            random_seed: number;
            /** Type */
            type: string;
        };
        /** TaxonomyResponse */
        TaxonomyResponse: {
            /** Niches */
            niches: string[];
            /** Industries */
            industries: string[];
            /** Platforms */
            platforms: string[];
            /** Industry Niches */
            industry_niches: {
                [key: string]: string[];
            };
        };
        /** TextInventoryItem */
        TextInventoryItem: {
            /** Category */
            category: string;
            /** Available */
            available: boolean;
            /** Source */
            source?: string | null;
            /** Detail */
            detail: string;
        };
        /** TokenResponse */
        TokenResponse: {
            /** Access Token */
            access_token: string;
            /**
             * Token Type
             * @default bearer
             * @constant
             */
            token_type: "bearer";
            /** Username */
            username: string;
            /** Expires In Minutes */
            expires_in_minutes: number;
        };
        /** TopologyMeta */
        TopologyMeta: {
            /** Node Count */
            node_count: number;
            /** Edge Count */
            edge_count: number;
            /** Weakly Connected Components */
            weakly_connected_components: number;
            /** Edge Semantics */
            edge_semantics: string;
            /** Dataset Version */
            dataset_version: string;
            /** Method */
            method: string;
            /** Hubs */
            hubs?: string[] | null;
            /** Rank By */
            rank_by?: string | null;
            /** Center */
            center?: string | null;
            /** Radius */
            radius?: number | null;
            /** Community Id */
            community_id?: number | null;
            /** Community Size */
            community_size?: number | null;
            /** Truncated */
            truncated?: boolean | null;
        };
        /** TopologyNode */
        TopologyNode: {
            /** Influencer Id */
            influencer_id: string;
            /** Name */
            name?: string | null;
            /** Industry */
            industry?: string | null;
            /** Niche */
            niche?: string | null;
            /** Platform */
            platform?: string | null;
            /** Followers */
            followers?: number | null;
            /** Engagement Rate */
            engagement_rate?: number | null;
            /** Cost Quote */
            cost_quote?: number | null;
            /** Account Active */
            account_active?: boolean | null;
            /** Community Id */
            community_id: number;
            /** In Degree */
            in_degree: number;
            /** Out Degree */
            out_degree: number;
            /** Out Strength */
            out_strength: number;
            /** Pagerank */
            pagerank: number;
            /** Betweenness */
            betweenness: number;
            /** Degree Centrality */
            degree_centrality?: number | null;
            /** Closeness */
            closeness: number;
            /** Influence Score */
            influence_score: number;
            /** Expected Spread Singleton */
            expected_spread_singleton?: number | null;
            /** Is Center */
            is_center?: boolean | null;
        };
        /** UserResponse */
        UserResponse: {
            /** Username */
            username: string;
            /** Email */
            email?: string | null;
            /** Role */
            role: string;
            /** Created At */
            created_at: string;
        };
        /** ValidationCheck */
        ValidationCheck: {
            /** Name */
            name: string;
            /**
             * Status
             * @enum {string}
             */
            status: "pass" | "warn" | "fail" | "info";
            /** Detail */
            detail: string;
            /** Value */
            value?: unknown;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /** ValidationReportResponse */
        ValidationReportResponse: {
            /** Status */
            status: string;
            /** Failed */
            failed: string[];
            /** Warnings */
            warnings: string[];
            /** Checks */
            checks: components["schemas"]["ValidationCheck"][];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    health_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HealthResponse"];
                };
            };
        };
    };
    ready_ready_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessResponse"];
                };
            };
            /** @description Not ready (body says why) */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessResponse"];
                };
            };
        };
    };
    dataset_metadata_api_v1_dataset_metadata_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DatasetMetadataResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    dataset_validation_api_v1_dataset_validation_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ValidationReportResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    graph_stats_api_v1_graph_stats_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GraphStatsResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    niches_api_v1_niches_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaxonomyResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    engine_info_api_v1_engine_info_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EngineInfoResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    login_api_auth_login_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/x-www-form-urlencoded": components["schemas"]["Body_login_api_auth_login_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    register_api_auth_register_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RegisterRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RegisterResponse"];
                };
            };
            /** @description Conflict (already exists) */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    me_api_auth_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["UserResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    logout_api_auth_logout_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LogoutResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_users_api_admin_users_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminUsersResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    disable_user_api_admin_users__username__disable_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                username: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminUserItem"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    enable_user_api_admin_users__username__enable_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                username: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdminUserItem"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    invalidate_cache_api_admin_cache_invalidate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["CacheInvalidateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CacheInvalidateResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_campaigns_api_v1_campaigns_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignListResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    create_api_v1_campaigns_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignCreateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignDetail"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    get_campaign_api_v1_campaigns__campaign_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignDetail"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    delete_api_v1_campaigns__campaign_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignDeletedResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    update_api_v1_campaigns__campaign_id__patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignUpdateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignDetail"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    optimize_api_v1_campaigns__campaign_id__optimize_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignOptimizeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignRunResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    simulate_api_v1_campaigns__campaign_id__simulate_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignSimulateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignRunResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    relevance_api_v1_campaigns__campaign_id__relevance_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignRunResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    compare_job_api_v1_campaigns__campaign_id__compare_jobs_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignCompareRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobCreatedResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    select_portfolio_api_v1_campaigns__campaign_id__portfolio_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignPortfolioRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignDetail"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    list_runs_api_v1_campaigns__campaign_id__runs_get: {
        parameters: {
            query?: {
                kind?: ("optimization" | "simulation" | "comparison" | "relevance") | null;
            };
            header?: never;
            path: {
                campaign_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignRunListResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    run_detail_api_v1_campaigns__campaign_id__runs__run_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                campaign_id: string;
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignRunResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    summary_api_v1_dashboard_summary_get: {
        parameters: {
            query?: {
                top?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DashboardResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    sample_api_v1_graph_sample_get: {
        parameters: {
            query?: {
                max_nodes?: number;
                hubs?: number;
                rank_by?: string;
                community_id?: number | null;
                industry?: string | null;
                niche?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SampleResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    ego_api_v1_graph_ego__node_id__get: {
        parameters: {
            query?: {
                radius?: number;
                max_nodes?: number;
                direction?: "both" | "out" | "in";
            };
            header?: never;
            path: {
                node_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EgoResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    community_api_v1_graph_community__community_id__get: {
        parameters: {
            query?: {
                max_nodes?: number;
            };
            header?: never;
            path: {
                community_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommunitySubgraphResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    neighbors_api_v1_graph_neighbors__node_id__get: {
        parameters: {
            query?: {
                direction?: "both" | "out" | "in";
                page?: number;
                page_size?: number;
            };
            header?: never;
            path: {
                node_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NeighborsResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    edge_api_v1_graph_edges__source___target__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                source: string;
                target: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EdgeDetailsResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    summary_api_v1_analytics_summary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AnalyticsSummaryResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    node_api_v1_analytics_nodes__node_id__get: {
        parameters: {
            query?: {
                /** @description metric:weight list summing to 1, e.g. pagerank:0.5,betweenness:0.3,out_degree:0.2 */
                score_weights?: string | null;
            };
            header?: never;
            path: {
                node_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NodeDetailsResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    rankings_api_v1_analytics_rankings_get: {
        parameters: {
            query?: {
                /** @description one of ['betweenness', 'betweenness_unweighted', 'closeness', 'closeness_weighted', 'degree', 'degree_centrality', 'expected_spread', 'in_degree', 'in_strength', 'influence_score', 'out_degree', 'out_strength', 'pagerank', 'total_degree', 'weighted_degree'] */
                rank_by?: string;
                order?: "asc" | "desc";
                page?: number;
                page_size?: number;
                active_only?: boolean;
                industry?: string | null;
                niche?: string | null;
                community_id?: number | null;
                /** @description metric:weight list summing to 1, e.g. pagerank:0.5,betweenness:0.3,out_degree:0.2 */
                score_weights?: string | null;
                /** @description case-insensitive substring of the creator id or name */
                search?: string | null;
                /** @description minimum cost_quote (INR) */
                min_cost?: number | null;
                /** @description maximum cost_quote (INR) */
                max_cost?: number | null;
                /** @description minimum influence score (0-1) */
                min_influence_score?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RankingResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    communities_api_v1_analytics_communities_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommunitiesResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    community_api_v1_analytics_communities__community_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                community_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommunityResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    blii_api_v1_optimize_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    greedy_api_v1_optimize_greedy_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    celf_api_v1_optimize_celf_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    celf_pp_api_v1_optimize_celf_plus_plus_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    community_api_v1_optimize_community_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    prefilter_celf_api_v1_optimize_prefilter_celf_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    growth_recency_api_v1_optimize_growth_recency_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    graphsage_celf_deprecated_api_v1_optimize_graphsage_celf_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    temporal_gnn_deprecated_api_v1_optimize_temporal_gnn_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OptimizationResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    compare_api_v1_optimize_compare_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CompareRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CompareResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    compare_job_api_v1_optimize_compare_jobs_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CompareRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobCreatedResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    job_list_api_v1_jobs_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobListResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    job_retry_api_v1_jobs__job_id__retry_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobCreatedResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    job_status_api_v1_jobs__job_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobStatusResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    job_cancel_api_v1_jobs__job_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobStatusResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Resource not found */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    monte_carlo_api_v1_evaluate_monte_carlo_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MonteCarloRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MonteCarloResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    marginal_gain_api_v1_evaluate_marginal_gain_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MarginalGainRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MarginalGainResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    capabilities_api_v1_nlp_capabilities_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NLPCapabilitiesResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    score_relevance_api_v1_nlp_score_relevance_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRelevanceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignRelevanceResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    campaign_ranking_api_v1_nlp_campaign_ranking_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CampaignRelevanceRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CampaignRankingResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Invalid input (validation error) */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    cache_health_api_v1_cache_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CacheHealthResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
    cache_stats_api_v1_cache_stats_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CacheStatsResponse"];
                };
            };
            /** @description Missing, invalid, expired or revoked token */
            401: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Authenticated but not allowed (disabled account or role) */
            403: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
            /** @description Graph not loaded or a backing store is unavailable */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ErrorResponse"];
                };
            };
        };
    };
}
