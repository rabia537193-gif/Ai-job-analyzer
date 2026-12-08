(() => {
  const SESSION_STORAGE_KEY = "jd_analyzer_session_id";
  const MIN_JD_LENGTH = 50;

  function getSessionId() {
    let sid = sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!sid) {
      sid =
        typeof crypto !== "undefined" && crypto.randomUUID
          ? crypto.randomUUID()
          : `sess-${Date.now()}-${Math.random().toString(16).slice(2)}`;
      sessionStorage.setItem(SESSION_STORAGE_KEY, sid);
    }
    return sid;
  }

  const sessionId = getSessionId();

  // State
  let samples = [];
  let activeSample = null;
  let currentAnalysis = null;
  let activeHistoryId = null;

  // DOM Elements
  const apiStatusBadge = document.getElementById("api-status-badge");
  const apiStatusText = document.getElementById("api-status-text");
  const errorBanner = document.getElementById("error-banner");
  const errorMessageEl = document.getElementById("error-message");
  const dismissErrorBtn = document.getElementById("dismiss-error-btn");

  const sampleButtonsEl = document.getElementById("sample-buttons");
  const analyzeForm = document.getElementById("analyze-form");
  const jdInput = document.getElementById("jd-input");
  const jdCharCount = document.getElementById("jd-char-count");
  const targetRoleInput = document.getElementById("target-role-input");
  const experienceLevelInput = document.getElementById("experience-level-input");
  const resumeInput = document.getElementById("resume-input");
  const fillSampleResumeBtn = document.getElementById("fill-sample-resume-btn");

  const analyzeBtn = document.getElementById("analyze-btn");
  const analyzeSpinner = document.getElementById("analyze-spinner");
  const analyzeBtnText = document.getElementById("analyze-btn-text");
  const resetBtn = document.getElementById("reset-btn");

  const loadingPanel = document.getElementById("loading-panel");
  const resultsSection = document.getElementById("results-section");

  const resultModelPill = document.getElementById("result-model-pill");
  const resultTimePill = document.getElementById("result-time-pill");
  const copySummaryBtn = document.getElementById("copy-summary-btn");
  const exportMdBtn = document.getElementById("export-md-btn");
  const exportJsonBtn = document.getElementById("export-json-btn");

  const resRoleTitle = document.getElementById("res-role-title");
  const resSeniority = document.getElementById("res-seniority");
  const resRoleSummary = document.getElementById("res-role-summary");
  const resEmploymentDetails = document.getElementById("res-employment-details");

  const matchCard = document.getElementById("match-card");
  const resMatchScore = document.getElementById("res-match-score");
  const resMatchBar = document.getElementById("res-match-bar");
  const resMatchVerdict = document.getElementById("res-match-verdict");
  const resMatchingSkills = document.getElementById("res-matching-skills");
  const resSkillGaps = document.getElementById("res-skill-gaps");
  const resTailoringTips = document.getElementById("res-tailoring-tips");

  const resTechSkills = document.getElementById("res-tech-skills");
  const resSoftSkills = document.getElementById("res-soft-skills");
  const resNiceToHave = document.getElementById("res-nice-to-have");
  const resResponsibilities = document.getElementById("res-responsibilities");
  const resAtsKeywords = document.getElementById("res-ats-keywords");
  const resRedFlags = document.getElementById("res-red-flags");

  const historyListEl = document.getElementById("history-list");
  const clearHistoryBtn = document.getElementById("clear-history-btn");

  function apiHeaders(extra = {}) {
    return {
      "Content-Type": "application/json",
      "X-Session-ID": sessionId,
      ...extra,
    };
  }

  function showError(message) {
    errorMessageEl.textContent = message;
    errorBanner.classList.remove("hidden");
    errorBanner.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function clearError() {
    errorBanner.classList.add("hidden");
    errorMessageEl.textContent = "";
  }

  function updateCharCounter() {
    const len = jdInput.value.trim().length;
    jdCharCount.textContent = `${len.toLocaleString()} characters`;
  }

  function setLoading(isLoading) {
    analyzeBtn.disabled = isLoading;
    if (isLoading) {
      analyzeSpinner.classList.remove("hidden");
      analyzeBtnText.textContent = "Analyzing...";
      loadingPanel.classList.remove("hidden");
    } else {
      analyzeSpinner.classList.add("hidden");
      analyzeBtnText.textContent = "Analyze Job Description";
      loadingPanel.classList.add("hidden");
    }
  }

  function renderPills(container, items, emptyText) {
    container.innerHTML = "";
    if (!items || items.length === 0) {
      const span = document.createElement("span");
      span.className = "empty-state";
      span.textContent = emptyText;
      container.appendChild(span);
      return;
    }
    items.forEach((item) => {
      const pill = document.createElement("span");
      pill.className = "pill";
      pill.textContent = item;
      container.appendChild(pill);
    });
  }

  function renderBulletList(container, items, emptyText) {
    container.innerHTML = "";
    if (!items || items.length === 0) {
      const li = document.createElement("li");
      li.className = "empty-state";
      li.textContent = emptyText;
      container.appendChild(li);
      return;
    }
    items.forEach((item) => {
      const li = document.createElement("li");
      li.textContent = item;
      container.appendChild(li);
    });
  }

  function renderRedFlags(container, flags) {
    container.innerHTML = "";
    if (!flags || flags.length === 0) {
      const p = document.createElement("p");
      p.className = "empty-state";
      p.textContent = "No major red flags or vague requirements detected.";
      container.appendChild(p);
      return;
    }

    flags.forEach((item) => {
      const card = document.createElement("div");
      card.className = "flag-item";

      const top = document.createElement("div");
      top.className = "flag-item-top";

      const title = document.createElement("span");
      title.className = "flag-title";
      title.textContent = item.flag;

      const sev = (item.severity || "medium").toLowerCase();
      const badge = document.createElement("span");
      badge.className = `severity-tag severity-${["low", "medium", "high"].includes(sev) ? sev : "medium"}`;
      badge.textContent = sev;

      const reason = document.createElement("p");
      reason.className = "flag-reason";
      reason.textContent = item.reason;

      top.appendChild(title);
      top.appendChild(badge);
      card.appendChild(top);
      card.appendChild(reason);
      container.appendChild(card);
    });
  }

  function formatTimestamp(isoString) {
    try {
      const date = new Date(isoString);
      return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    } catch {
      return isoString;
    }
  }

  function renderResults(analysisPayload) {
    currentAnalysis = analysisPayload;
    const { result, model_used, created_at } = analysisPayload;

    resultModelPill.textContent = `Model: ${model_used}`;
    resultTimePill.textContent = `Analyzed: ${formatTimestamp(created_at)}`;

    resRoleTitle.textContent = result.role_title || "Unspecified Role";
    resSeniority.textContent = result.seniority_level || "Not specified";
    resRoleSummary.textContent = result.role_summary || "";
    resEmploymentDetails.textContent = result.employment_details || "Not specified in job description";

    renderPills(resTechSkills, result.required_technical_skills, "No specific technical skills listed.");
    renderPills(resSoftSkills, result.required_soft_skills, "No specific soft skills listed.");
    renderBulletList(resNiceToHave, result.nice_to_have_qualifications, "None explicitly specified.");
    renderBulletList(resResponsibilities, result.key_responsibilities, "No specific responsibilities listed.");
    renderPills(resAtsKeywords, result.ats_keyword_tips, "No additional ATS keywords extracted.");
    renderRedFlags(resRedFlags, result.red_flags_and_vague_requirements);

    if (result.match_analysis) {
      const match = result.match_analysis;
      const score = Math.max(0, Math.min(100, Number(match.match_score) || 0));
      resMatchScore.textContent = String(score);
      resMatchBar.style.width = `${score}%`;
      resMatchBar.classList.remove("high", "medium", "low");
      if (score >= 75) {
        resMatchBar.classList.add("high");
      } else if (score >= 50) {
        resMatchBar.classList.add("medium");
      } else {
        resMatchBar.classList.add("low");
      }
      resMatchVerdict.textContent = match.match_verdict || "";
      renderBulletList(resMatchingSkills, match.matching_skills, "No direct skill matches identified.");
      renderBulletList(resSkillGaps, match.skill_gaps, "No major skill gaps detected.");
      renderBulletList(resTailoringTips, match.tailoring_recommendations, "No extra recommendations.");
      matchCard.classList.remove("hidden");
    } else {
      matchCard.classList.add("hidden");
    }

    resultsSection.classList.remove("hidden");
  }

  function buildMarkdownSummary(analysisPayload) {
    const r = analysisPayload.result;
    const lines = [
      `# ${r.role_title} (${r.seniority_level})`,
      "",
      `**Employment Details:** ${r.employment_details}`,
      `**Model:** ${analysisPayload.model_used} | **Analyzed:** ${analysisPayload.created_at}`,
      "",
      "## Role Summary",
      r.role_summary,
      "",
      "## Required Technical Skills",
      ...(r.required_technical_skills.length ? r.required_technical_skills.map((s) => `- ${s}`) : ["- None specified"]),
      "",
      "## Required Soft Skills",
      ...(r.required_soft_skills.length ? r.required_soft_skills.map((s) => `- ${s}`) : ["- None specified"]),
      "",
      "## Nice-to-Have Qualifications",
      ...(r.nice_to_have_qualifications.length ? r.nice_to_have_qualifications.map((s) => `- ${s}`) : ["- None specified"]),
      "",
      "## Key Responsibilities & Deliverables",
      ...(r.key_responsibilities.length ? r.key_responsibilities.map((s) => `- ${s}`) : ["- None specified"]),
      "",
      "## Red Flags & Vague Requirements",
      ...(r.red_flags_and_vague_requirements.length
        ? r.red_flags_and_vague_requirements.map(
            (f) => `- **[${f.severity.toUpperCase()}] ${f.flag}:** ${f.reason}`
          )
        : ["- None detected"]),
      "",
      "## ATS Keyword Tips",
      ...(r.ats_keyword_tips.length ? r.ats_keyword_tips.map((k) => `- ${k}`) : ["- None"]),
    ];

    if (r.match_analysis) {
      const m = r.match_analysis;
      lines.push(
        "",
        `## Resume Match Analysis (${m.match_score}/100)`,
        m.match_verdict,
        "",
        "### Matching Skills",
        ...(m.matching_skills.length ? m.matching_skills.map((s) => `- ${s}`) : ["- None"]),
        "",
        "### Skill Gaps",
        ...(m.skill_gaps.length ? m.skill_gaps.map((s) => `- ${s}`) : ["- None"]),
        "",
        "### Tailoring Recommendations",
        ...(m.tailoring_recommendations.length
          ? m.tailoring_recommendations.map((s) => `- ${s}`)
          : ["- None"])
      );
    }

    return lines.join("\n");
  }

  function downloadFile(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  async function fetchHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) return;
      const data = await res.json();
      apiStatusBadge.classList.remove("ready", "missing");
      if (data.api_configured) {
        apiStatusBadge.classList.add("ready");
        apiStatusText.textContent = `Ready (${data.model})`;
      } else {
        apiStatusBadge.classList.add("missing");
        apiStatusText.textContent = "API Key Not Set (.env)";
      }
    } catch {
      apiStatusText.textContent = "Server Unreachable";
    }
  }

  async function fetchSamples() {
    try {
      const res = await fetch("/api/samples");
      if (!res.ok) return;
      samples = await res.json();
      sampleButtonsEl.innerHTML = "";
      samples.forEach((sample) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "sample-chip";
        btn.textContent = `Sample: ${sample.label}`;
        btn.addEventListener("click", () => {
          clearError();
          activeSample = sample;
          jdInput.value = sample.job_description;
          targetRoleInput.value = sample.target_role || "";
          // Match select option if available
          const matchedOption = Array.from(experienceLevelInput.options).find((opt) =>
            opt.value.toLowerCase().includes((sample.experience_level || "").split(" ")[0].toLowerCase())
          );
          experienceLevelInput.value = matchedOption ? matchedOption.value : "";
          fillSampleResumeBtn.classList.remove("hidden");
          updateCharCounter();
        });
        sampleButtonsEl.appendChild(btn);
      });
    } catch {
      // Non-critical if samples fail to load
    }
  }

  async function fetchHistory() {
    try {
      const res = await fetch("/api/history", { headers: apiHeaders() });
      if (!res.ok) return;
      const data = await res.json();
      renderHistory(data.items || []);
    } catch {
      // Ignore transient history load failure
    }
  }

  function renderHistory(items) {
    historyListEl.innerHTML = "";
    clearHistoryBtn.disabled = items.length === 0;

    if (items.length === 0) {
      const p = document.createElement("p");
      p.className = "empty-state";
      p.textContent = "No analyses yet in this session.";
      historyListEl.appendChild(p);
      return;
    }

    items.forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "history-item";
      if (item.analysis_id === activeHistoryId) {
        btn.classList.add("active");
      }

      const title = document.createElement("div");
      title.className = "history-item-title";
      title.textContent = item.role_title || "Untitled Role";

      const meta = document.createElement("div");
      meta.className = "history-item-meta";
      const matchTag = item.has_resume_match && item.result?.match_analysis
        ? `Match ${item.result.match_analysis.match_score}%`
        : item.seniority_level;
      meta.innerHTML = `<span></span><span></span>`;
      meta.children[0].textContent = matchTag || "Analyzed";
      meta.children[1].textContent = formatTimestamp(item.created_at);

      const preview = document.createElement("p");
      preview.className = "history-item-preview";
      preview.textContent = item.jd_preview;

      btn.appendChild(title);
      btn.appendChild(meta);
      btn.appendChild(preview);

      btn.addEventListener("click", () => {
        clearError();
        activeHistoryId = item.analysis_id;
        jdInput.value = item.job_description || "";
        resumeInput.value = item.resume_text || "";
        targetRoleInput.value = item.target_role || "";
        experienceLevelInput.value = item.experience_level || "";
        updateCharCounter();
        renderResults(item);
        renderHistory(items);
      });

      historyListEl.appendChild(btn);
    });
  }

  // Event Listeners
  jdInput.addEventListener("input", updateCharCounter);

  dismissErrorBtn.addEventListener("click", clearError);

  fillSampleResumeBtn.addEventListener("click", () => {
    if (activeSample && activeSample.sample_resume) {
      resumeInput.value = activeSample.sample_resume;
    }
  });

  analyzeForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearError();

    const jdText = jdInput.value.trim();
    if (!jdText) {
      showError("Please paste a job description before running the analysis.");
      jdInput.focus();
      return;
    }

    if (jdText.length < MIN_JD_LENGTH) {
      showError(
        `Job description is too short (${jdText.length} characters). Please provide at least ${MIN_JD_LENGTH} characters.`
      );
      jdInput.focus();
      return;
    }

    setLoading(true);
    try {
      const response = await fetch("/api/analyze", {
        method: "POST",
        headers: apiHeaders(),
        body: JSON.stringify({
          job_description: jdText,
          resume_text: resumeInput.value.trim() || null,
          target_role: targetRoleInput.value.trim() || null,
          experience_level: experienceLevelInput.value || null,
        }),
      });

      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        showError(data.detail || `Request failed with status ${response.status}.`);
        return;
      }

      activeHistoryId = data.analysis_id;
      renderResults(data);
      await fetchHistory();
      resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch {
      showError("Network error while contacting the backend server. Is FastAPI running?");
    } finally {
      setLoading(false);
    }
  });

  resetBtn.addEventListener("click", () => {
    analyzeForm.reset();
    activeSample = null;
    activeHistoryId = null;
    currentAnalysis = null;
    fillSampleResumeBtn.classList.add("hidden");
    resultsSection.classList.add("hidden");
    clearError();
    updateCharCounter();
    fetchHistory();
  });

  clearHistoryBtn.addEventListener("click", async () => {
    try {
      const res = await fetch("/api/history", {
        method: "DELETE",
        headers: apiHeaders(),
      });
      if (res.ok) {
        activeHistoryId = null;
        await fetchHistory();
      }
    } catch {
      showError("Failed to clear session history.");
    }
  });

  copySummaryBtn.addEventListener("click", async () => {
    if (!currentAnalysis) return;
    const md = buildMarkdownSummary(currentAnalysis);
    try {
      await navigator.clipboard.writeText(md);
      const original = copySummaryBtn.textContent;
      copySummaryBtn.textContent = "Copied!";
      setTimeout(() => {
        copySummaryBtn.textContent = original;
      }, 1800);
    } catch {
      showError("Unable to copy to clipboard. Use Export .md instead.");
    }
  });

  exportMdBtn.addEventListener("click", () => {
    if (!currentAnalysis) return;
    const slug = (currentAnalysis.result.role_title || "job-analysis")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
    downloadFile(`${slug || "job-analysis"}.md`, buildMarkdownSummary(currentAnalysis), "text/markdown");
  });

  exportJsonBtn.addEventListener("click", () => {
    if (!currentAnalysis) return;
    const slug = (currentAnalysis.result.role_title || "job-analysis")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
    downloadFile(
      `${slug || "job-analysis"}.json`,
      JSON.stringify(currentAnalysis, null, 2),
      "application/json"
    );
  });

  // Init
  updateCharCounter();
  fetchHealth();
  fetchSamples();
  fetchHistory();
})();
