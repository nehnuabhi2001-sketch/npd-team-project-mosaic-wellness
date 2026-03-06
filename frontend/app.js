(function () {
  const state = {
    category: "vitamin c serum",
    loading: false,
    error: "",
    result: null,
    selectedIndex: 0,
  };

  const root = document.getElementById("app");

  function esc(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/\"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function truncate(text, max) {
    const clean = String(text || "").replace(/\s+/g, " ").trim();
    if (clean.length <= max) {
      return clean;
    }
    return clean.slice(0, max - 3) + "...";
  }

  function scoreClass(score) {
    if (score >= 8) return "score-high";
    if (score >= 6) return "score-medium";
    return "score-low";
  }

  function healthClass(status) {
    if (status === "healthy") return "health-dot healthy";
    if (status === "degraded") return "health-dot degraded";
    return "health-dot limited";
  }

  function prettySource(source) {
    const raw = String(source || "").toLowerCase();
    if (raw === "amazon") return "Amazon";
    if (raw === "flipkart") return "Flipkart";
    if (raw === "nykaa") return "Nykaa";
    if (raw.indexOf("reddit") === 0) return "Reddit";
    return raw || "Source";
  }

  function trendSourceLabel(source) {
    if (source === "google_trends") return "Google Trends";
    if (source === "proxy") return "Estimated Demand Proxy";
    return "Unknown";
  }

  function engineLabel(engine) {
    if (engine === "evidence_engine_v2") return "Evidence Engine v2";
    return "Insight Engine";
  }

  function renderCitationList(citations, maxItems) {
    const rows = Array.isArray(citations) ? citations.slice(0, maxItems) : [];
    if (!rows.length) return "";

    const items = rows
      .map((c) => {
        const label = `[${prettySource(c.source)}]`;
        const quote = esc(truncate(c.quote || "", 145));
        if (c.url) {
          return `<li><span>${esc(label)}</span><a href="${esc(c.url)}" target="_blank" rel="noreferrer">${quote}</a></li>`;
        }
        return `<li><span>${esc(label)}</span><span>${quote}</span></li>`;
      })
      .join("");

    return `<ul class="citation-list">${items}</ul>`;
  }

  function trendChart(points, source) {
    const rows = Array.isArray(points) ? points.filter((p) => p && typeof p.value !== "undefined") : [];
    if (rows.length < 2) {
      const msg =
        source === "proxy"
          ? "Estimated demand proxy is active, but trend points are unavailable for this run."
          : "Trend chart unavailable for this run.";
      return `<div class="empty-state">${esc(msg)}</div>`;
    }

    const width = 640;
    const height = 220;
    const pad = 28;
    const values = rows.map((p) => Number(p.value || 0));
    const minVal = Math.min.apply(null, values);
    const maxVal = Math.max.apply(null, values);
    const range = Math.max(maxVal - minVal, 1);

    const line = rows
      .map((p, idx) => {
        const x = pad + (idx / (rows.length - 1 || 1)) * (width - pad * 2);
        const y = height - pad - ((Number(p.value || 0) - minVal) / range) * (height - pad * 2);
        return `${x},${y}`;
      })
      .join(" ");

    const leftDate = esc(rows[0].date || "start");
    const rightDate = esc(rows[rows.length - 1].date || "latest");

    return `
      <div class="trend-wrap">
        <svg viewBox="0 0 ${width} ${height}" class="trend-svg" role="img" aria-label="Demand trend chart">
          <line x1="${pad}" y1="${height - pad}" x2="${width - pad}" y2="${height - pad}" class="axis" />
          <line x1="${pad}" y1="${pad}" x2="${pad}" y2="${height - pad}" class="axis" />
          <polyline points="${line}" class="trend-line" fill="none" />
        </svg>
        <div class="trend-labels">
          <span>${leftDate}</span>
          <span>${rightDate}</span>
        </div>
      </div>
    `;
  }

  function bulletItems(items, emptyText) {
    const rows = Array.isArray(items) ? items : [];
    if (!rows.length) return `<li>${esc(emptyText || "-")}</li>`;
    return rows.map((row) => `<li>${esc(row)}</li>`).join("");
  }

  function renderTop() {
    const result = state.result;
    if (!result) {
      return `<section class="panel empty-panel">Run analysis to discover validated unmet needs and PM-ready concepts.</section>`;
    }

    const summary = result.summary || {};
    const health = result.source_health || {};
    const signal = result.signal_summary || {};
    const unmet = (result.unmet_needs && result.unmet_needs.length ? result.unmet_needs : (result.pain_point_themes || []).slice(0, 3)) || [];

    const needCards = unmet
      .map((need) => {
        const title = need.need_title || need.theme || "Unmet Need";
        const statement = need.unmet_need_statement || truncate(((need.example_complaints || []).join(" ")), 180);
        return `
          <div class="need-item">
            <div class="need-head">
              <strong>${esc(title)}</strong>
              <span class="need-score">Gap: ${esc(need.gap_score ?? "-")}</span>
            </div>
            <p>${esc(statement)}</p>
            <div class="need-meta">
              <span>Evidence: ${esc(need.evidence_count || 0)}</span>
              <span>Confidence: ${esc(String(need.confidence || "-").toUpperCase())}</span>
            </div>
            ${renderCitationList(need.citations || [], 2)}
          </div>
        `;
      })
      .join("");

    const healthKeys = ["amazon", "flipkart", "nykaa", "reddit", "trends", "analysis"];
    const healthCards = healthKeys
      .map((k) => {
        const row = health[k] || {};
        const title = k.charAt(0).toUpperCase() + k.slice(1);
        const note = `${row.note || "No status"}${row.count ? ` (${row.count})` : ""}`;
        return `
          <div class="health-item">
            <span class="${healthClass(row.status)}"></span>
            <div>
              <strong>${esc(title)}</strong>
              <p>${esc(note)}</p>
            </div>
          </div>
        `;
      })
      .join("");

    const warnings = Array.isArray(result.warnings) && result.warnings.length
      ? `<div class="notice-box">${esc(result.warnings.join(" | "))}</div>`
      : "";

    return `
      <section class="grid-top">
        <article class="panel">
          <h2>Validated Unmet Needs (Top 3)</h2>
          <div class="need-list">${needCards}</div>
        </article>

        <article class="panel stats-panel">
          <h2>Signal Snapshot</h2>
          <ul>
            <li>Review Signals: ${esc(signal.review_signal_count || 0)}</li>
            <li>Amazon Reviews: ${esc(signal.amazon_review_count || 0)}</li>
            <li>Flipkart Reviews: ${esc(signal.flipkart_review_count || 0)}</li>
            <li>Nykaa Reviews: ${esc(signal.nykaa_review_count || 0)}</li>
            <li>Reddit Discussions: ${esc(signal.reddit_discussion_count || 0)}</li>
            <li>Trend Interest (Latest): ${esc(signal.trend_latest_interest || 0)}</li>
            <li>Trend Growth (3m): ${esc(signal.trend_growth_3m || 0)}%</li>
            <li>Coverage Score: ${esc(signal.coverage_score || 0)}/100 (${esc(signal.coverage_label || "Early")})</li>
            <li>Source Mix: ${esc(signal.source_mix || "Mixed")}</li>
            <li>Analysis Engine: ${esc(engineLabel(result.analysis_engine))}</li>
            <li>Run Time: ${esc(result.runtime_ms || 0)} ms</li>
          </ul>

          <div class="summary-box">
            <p><strong>Market Gap:</strong> ${esc(summary.high_level_gap || "-")}</p>
            <p><strong>Demand Signal:</strong> ${esc(summary.key_demand_signal || "-")}</p>
            <p><strong>Confidence:</strong> ${esc(String(summary.confidence || "-").toUpperCase())}</p>
            <p><strong>Recommended Focus:</strong> ${esc(summary.recommended_focus || "-")}</p>
          </div>

          <h3 class="subhead">Source Health</h3>
          <div class="health-grid">${healthCards}</div>
          ${warnings}
        </article>
      </section>
    `;
  }

  function renderOpportunities() {
    const result = state.result;
    if (!result) return "";

    const rows = Array.isArray(result.opportunities) ? result.opportunities : [];
    const cards = rows
      .map((item, idx) => {
        return `
          <button class="opportunity-card ${idx === state.selectedIndex ? "selected" : ""}" data-opportunity-index="${idx}">
            <div class="card-top">
              <h3>${esc(item.opportunity_title || "Opportunity")}</h3>
              <span class="score-pill ${scoreClass(Number(item.opportunity_score || 0))}">${esc(item.opportunity_score || 0)}/10</span>
            </div>
            <p><strong>Need:</strong> ${esc(item.unmet_need || "-")}</p>
            <p><strong>Problem:</strong> ${esc(truncate(item.consumer_problem || "", 140))}</p>
            <p><strong>Market:</strong> ${esc(item.market_size_estimate || "-")}</p>
            <p><strong>Competition:</strong> ${esc(item.competition_intensity || "-")}</p>
          </button>
        `;
      })
      .join("");

    return `
      <section class="panel">
        <h2>Opportunity Concepts (5-10)</h2>
        <div class="opportunity-grid">${cards}</div>
      </section>
    `;
  }

  function renderBottom() {
    const result = state.result;
    if (!result) return "";

    const rows = Array.isArray(result.opportunities) ? result.opportunities : [];
    const selected = rows[state.selectedIndex] || rows[0] || null;

    const pmHtml = selected
      ? `
        <h3>${esc(selected.opportunity_title || "-")}</h3>
        <p><strong>Target User:</strong> ${esc(selected.target_user || "-")}</p>
        <p><strong>Differentiation:</strong> ${esc(selected.differentiation || "-")}</p>
        <p><strong>Concept:</strong> ${esc(selected.proposed_product_concept || "-")}</p>
        <p><strong>Execution Risk:</strong> ${esc(selected.execution_risk || "-")}</p>
        <h4>First 90 Day Plan</h4>
        <ol>${(selected.first_90_day_plan || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
        <h4>Cited Evidence</h4>
        ${renderCitationList(selected.evidence_citations || [], 6)}
      `
      : `<div class="empty-state">Select an opportunity to view PM brief.</div>`;

    const trend = result.trend_signal || {};

    return `
      <section class="grid-bottom">
        <article class="panel evidence-panel">
          <h2>PM Action Brief</h2>
          ${pmHtml}
        </article>

        <article class="panel trend-panel">
          <div class="trend-header">
            <h2>Google Trends Signal</h2>
            <span class="trend-source">Source: ${esc(trendSourceLabel(trend.source))}</span>
          </div>
          ${trendChart(trend.points || [], trend.source)}
        </article>
      </section>
    `;
  }

  function renderFounder() {
    const result = state.result;
    if (!result) return "";

    const founder = result.founder_report || {};
    const highlights = Array.isArray(founder.evidence_highlights) ? founder.evidence_highlights.slice(0, 6) : [];

    const highlightItems = highlights
      .map((row) => {
        const label = row.need ? `${row.need} | ${prettySource(row.source)}` : prettySource(row.source);
        const quote = esc(truncate(row.quote || "", 145));
        if (row.url) {
          return `<li><span>${esc(label)}</span><a href="${esc(row.url)}" target="_blank" rel="noreferrer">${quote}</a></li>`;
        }
        return `<li><span>${esc(label)}</span><span>${quote}</span></li>`;
      })
      .join("");

    return `
      <section class="panel founder-panel">
        <h2>Founder Strategy Brief</h2>
        <p><strong>Investment Thesis:</strong> ${esc(founder.investment_thesis || "-")}</p>
        <p><strong>Why Now:</strong> ${esc(founder.why_now || "-")}</p>
        <p><strong>Top Opportunity:</strong> ${esc(founder.top_opportunity || "-")}</p>
        <p><strong>Wedge:</strong> ${esc(founder.opportunity_wedge || "-")}</p>

        <div class="founder-grid">
          <div>
            <h3>Validated Needs</h3>
            <ul>${bulletItems(founder.validated_unmet_needs, "-")}</ul>
          </div>
          <div>
            <h3>Go-to-Market Experiments</h3>
            <ul>${bulletItems(founder.go_to_market_experiments, "-")}</ul>
          </div>
          <div>
            <h3>Key Risks</h3>
            <ul>${bulletItems(founder.key_risks, "-")}</ul>
          </div>
          <div>
            <h3>Decision Gates</h3>
            <ul>${bulletItems(founder.decision_gates, "-")}</ul>
          </div>
        </div>

        <h3>Evidence Highlights</h3>
        <ul class="citation-list">${highlightItems}</ul>
      </section>
    `;
  }

  function renderWriteup() {
    const result = state.result;
    if (!result) return "";

    return `
      <section class="panel writeup-panel">
        <h2>Submission Write-up (&lt;=500 words)</h2>
        <p>${esc(result.submission_writeup || "Write-up unavailable for this run.")}</p>
      </section>
    `;
  }

  function render() {
    const errorBanner = state.error ? `<section class="error-banner">${esc(state.error)}</section>` : "";

    root.innerHTML = `
      <main class="app-shell">
        <header class="hero">
          <div>
            <h1>Consumer Gap Radar</h1>
            <p>Evidence-first AI product inventor: prove unmet demand from live conversations, then rank product bets.</p>
          </div>
          <form class="search-form" id="search-form">
            <input id="category-input" value="${esc(state.category)}" placeholder="Enter category (e.g., anti dandruff serum, magnesium gummies)" />
            <button type="submit" ${state.loading ? "disabled" : ""}>${state.loading ? "Analyzing..." : "Analyze"}</button>
          </form>
        </header>

        ${errorBanner}
        ${renderTop()}
        ${renderOpportunities()}
        ${renderBottom()}
        ${renderFounder()}
        ${renderWriteup()}
      </main>
    `;

    const input = document.getElementById("category-input");
    const form = document.getElementById("search-form");

    if (input) {
      input.addEventListener("input", function (e) {
        state.category = e.target.value;
      });
    }

    if (form) {
      form.addEventListener("submit", onAnalyze);
    }

    const buttons = root.querySelectorAll("[data-opportunity-index]");
    buttons.forEach((btn) => {
      btn.addEventListener("click", function () {
        const idx = Number(btn.getAttribute("data-opportunity-index") || 0);
        state.selectedIndex = Number.isFinite(idx) ? idx : 0;
        render();
      });
    });
  }

  async function onAnalyze(event) {
    event.preventDefault();
    const category = String(state.category || "").trim();
    if (!category) return;

    state.loading = true;
    state.error = "";
    render();

    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ category: category }),
      });

      if (!response.ok) {
        let detail = "Analysis request failed";
        try {
          const body = await response.json();
          detail = body.detail || detail;
        } catch (_) {
          // no-op
        }
        throw new Error(detail);
      }

      const body = await response.json();
      state.result = body;
      state.selectedIndex = 0;
    } catch (err) {
      state.error = err && err.message ? err.message : "Unknown error";
    } finally {
      state.loading = false;
      render();
    }
  }

  window.addEventListener("error", function (event) {
    const msg = event && event.message ? event.message : "Frontend runtime error";
    if (root && !root.innerText.trim()) {
      root.innerHTML = `<main class="app-shell"><section class="error-banner">${esc(msg)}</section></main>`;
    }
  });

  render();
})();
