/**
 * Frontend SPA controller for Smart Student Performance Predictor.
 * Works identically over http:// (live Python API) and file:// (standalone browser mode).
 */
(function (global) {
  const PAGE_META = {
    dashboard: {
      title: "Student Analytics Dashboard",
      subtitle: "Overall university academic performance, subject trends, and early-warning alerts.",
    },
    records: {
      title: "Student Records",
      subtitle: "Search, inspect, add, edit, or batch-import anonymized records.",
    },
    prediction: {
      title: "Performance Prediction",
      subtitle: "Predict final marks, pass probability, Explainable AI risk drivers, and forecast trajectory.",
    },
    risk: {
      title: "At-Risk Student Analysis",
      subtitle: "Identify students needing support before final examinations.",
    },
    plans: {
      title: "Personalized Improvement Plans",
      subtitle: "Actionable recommendations and AI Weekly Study Planner tailored to weak areas.",
    },
    reports: {
      title: "Reports & ML Model Evaluation",
      subtitle: "Export CSV/PDF reports and inspect separate regression & classification benchmarks.",
    },
  };

  const FEATURE_LABELS = {
    attendance: "Attendance (%)",
    assignment_score: "Assignment Score",
    midterm_marks: "Midterm Marks",
    study_hours: "Daily Study Hours",
    previous_gpa: "Previous CGPA",
    class_participation: "Class Participation",
    subject: "Subject",
  };

  const state = {
    activePage: "dashboard",
    students: [],
    activeStudyPlan: [],
    activePlanStudentId: "RK4P25PNA33",
  };

  function showToast(message, variant = "info") {
    const region = document.getElementById("toastRegion");
    const toast = document.createElement("div");
    toast.className = `toast toast-${variant}`;
    toast.textContent = message;
    region.appendChild(toast);
    setTimeout(() => toast.remove(), 3600);
  }

  function createRiskBadge(risk) {
    const span = document.createElement("span");
    const key = String(risk || "Medium").toLowerCase();
    span.className = `risk-badge risk-${key}`;
    span.textContent = `${risk || "Medium"} risk`;
    return span;
  }

  function cell(text) {
    const td = document.createElement("td");
    td.textContent = text;
    return td;
  }

  function formatStudentOptionLabel(stu) {
    const name = stu.student_name && stu.student_name !== "Student" ? `${stu.student_name} — ` : "";
    const course = stu.course_name ? `${stu.course_name} ` : `${stu.subject} `;
    return `${name}${course}(${stu.student_id})`;
  }

  function populateStudentSelect(selectEl, studentsList) {
    const current = selectEl.value;
    selectEl.replaceChildren();
    studentsList.forEach((stu) => {
      const opt = document.createElement("option");
      opt.value = stu.student_id;
      opt.textContent = formatStudentOptionLabel(stu);
      selectEl.appendChild(opt);
    });
    if ([...selectEl.options].some((o) => o.value === current)) {
      selectEl.value = current;
    }
  }

  function populateSelectOptions(selectEl, options, includeAllLabel = null) {
    const current = selectEl.value;
    selectEl.replaceChildren();
    if (includeAllLabel) {
      const optAll = document.createElement("option");
      optAll.value = "All";
      optAll.textContent = includeAllLabel;
      selectEl.appendChild(optAll);
    }
    options.forEach((optVal) => {
      const opt = document.createElement("option");
      opt.value = String(optVal);
      opt.textContent = String(optVal);
      selectEl.appendChild(opt);
    });
    if ([...selectEl.options].some((o) => o.value === current)) {
      selectEl.value = current;
    }
  }

  function switchPage(pageKey) {
    state.activePage = pageKey;

    document.querySelectorAll(".nav-item").forEach((btn) => {
      const active = btn.dataset.page === pageKey;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });

    document.querySelectorAll(".page-view").forEach((sec) => {
      sec.hidden = sec.id !== `page-${pageKey}`;
    });

    const meta = PAGE_META[pageKey];
    if (meta) {
      document.getElementById("pageTitle").textContent = meta.title;
      document.getElementById("pageSubtitle").textContent = meta.subtitle;
    }

    closeMobileSidebar();

    if (pageKey === "dashboard") loadDashboard();
    if (pageKey === "records") loadRecords();
    if (pageKey === "prediction") initPredictionPage();
    if (pageKey === "risk") loadRiskAnalysis();
    if (pageKey === "plans") loadImprovementPlan();
    if (pageKey === "reports") loadReportsPage();
  }

  function applyThemeUI(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    document.getElementById("themeIcon").textContent = theme === "dark" ? "☀️" : "🌙";
    document.getElementById("themeLabel").textContent = theme === "dark" ? "Light Mode" : "Dark Mode";
  }

  function initTheme() {
    const saved = localStorage.getItem("ssp-theme") || "dark";
    applyThemeUI(saved);

    document.getElementById("themeToggleBtn").addEventListener("click", () => {
      const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyThemeUI(next);
      localStorage.setItem("ssp-theme", next);
    });
  }

  function openMobileSidebar() {
    document.getElementById("sidebar").classList.add("is-open");
    document.getElementById("sidebarBackdrop").hidden = false;
  }

  function closeMobileSidebar() {
    document.getElementById("sidebar").classList.remove("is-open");
    document.getElementById("sidebarBackdrop").hidden = true;
  }

  /* ---------- Page 1: Dashboard ---------- */
  async function loadDashboard() {
    const subject = document.getElementById("dashSubjectFilter").value || "All";
    const semester = document.getElementById("dashSemesterFilter").value || "All";
    const data = await global.EduBackend.getOverview(subject, semester);

    populateSelectOptions(document.getElementById("dashSubjectFilter"), data.subjects, "All Subjects");
    populateSelectOptions(
      document.getElementById("dashSemesterFilter"),
      data.semesters.map((s) => String(s)),
      "All Semesters"
    );

    document.getElementById("kpiTotalStudents").textContent = data.kpis.total_students.toLocaleString();
    document.getElementById("kpiAvgAttendance").textContent = `${Math.round(data.kpis.avg_attendance)}%`;
    document.getElementById("kpiAvgMarks").textContent = `${Math.round(data.kpis.avg_marks)}`;
    document.getElementById("kpiAtRisk").textContent = `${data.kpis.at_risk_count}`;
    document.getElementById("topRiskAlertCount").textContent = `${data.kpis.at_risk_count} High Risk`;

    global.EduCharts.renderBarChart(document.getElementById("subjectBarChart"), data.subject_averages);
    global.EduCharts.renderDonutChart(
      document.getElementById("riskDonutChart"),
      document.getElementById("riskDonutLegend"),
      data.risk_distribution
    );

    const tbody = document.getElementById("topPerformersBody");
    tbody.replaceChildren();
    data.top_performers.forEach((row) => {
      const tr = document.createElement("tr");
      tr.className = "is-clickable";
      tr.append(
        cell(row.student_id),
        cell(row.subject),
        cell(`${Number(row.attendance).toFixed(0)}%`),
        cell(`${Number(row.midterm_marks).toFixed(0)}`),
        cell(`${Number(row.display_score).toFixed(1)}`),
        cell(row.expected_grade)
      );
      tr.addEventListener("click", () => openStudentInspector(row.student_id));
      tbody.appendChild(tr);
    });

    const trendLabels = data.semester_trend.map((r) => `Sem ${r.semester}`);
    global.EduCharts.renderLineChart(
      document.getElementById("semesterTrendChart"),
      trendLabels,
      [
        { name: "Avg Midterm", color: "#94a3b8", values: data.semester_trend.map((r) => r.midterm_marks) },
        { name: "Predicted Final", color: "#38bdf8", values: data.semester_trend.map((r) => r.predicted_marks) },
      ],
      40,
      100
    );

    const alertsEl = document.getElementById("dashboardAlerts");
    alertsEl.replaceChildren();
    if (!data.notifications.length) {
      const ok = document.createElement("p");
      ok.textContent = "No high-risk or performance-drop alerts for this filter.";
      alertsEl.appendChild(ok);
    } else {
      data.notifications.slice(0, 6).forEach((alert) => {
        const card = document.createElement("div");
        card.className = `alert-card ${alert.severity === "Critical" ? "alert-critical" : "alert-warning"}`;
        const title = document.createElement("span");
        title.className = "alert-title";
        title.textContent = `${alert.severity} · ${alert.student_id}`;
        const body = document.createElement("span");
        body.textContent = alert.message;
        card.append(title, body);
        card.style.cursor = "pointer";
        card.addEventListener("click", () => openStudentInspector(alert.student_id));
        alertsEl.appendChild(card);
      });
    }
  }

  /* ---------- Page 2: Student Records ---------- */
  async function loadRecords() {
    const q = document.getElementById("recordsSearch").value.trim();
    const subject = document.getElementById("recordsSubject").value || "All";
    const risk = document.getElementById("recordsRisk").value || "All";
    const semester = document.getElementById("recordsSemester").value || "All";

    const data = await global.EduBackend.getStudents({ q, subject, risk, semester });

    if (q === "" && subject === "All" && risk === "All" && semester === "All") {
      state.students = data.students;
      const subjects = [...new Set(data.students.map((s) => s.subject))].sort();
      const semesters = [...new Set(data.students.map((s) => s.semester))].sort((a, b) => a - b);
      populateSelectOptions(document.getElementById("recordsSubject"), subjects, "All Subjects");
      populateSelectOptions(
        document.getElementById("recordsSemester"),
        semesters.map(String),
        "All Semesters"
      );
    }

    document.getElementById("recordsCountLabel").textContent = `Showing ${data.total} student records`;
    const tbody = document.getElementById("recordsTableBody");
    tbody.replaceChildren();

    data.students.slice(0, 200).forEach((stu) => {
      const tr = document.createElement("tr");
      const riskTd = document.createElement("td");
      riskTd.appendChild(createRiskBadge(stu.risk_category));

      const actionTd = document.createElement("td");
      const inspectBtn = document.createElement("button");
      inspectBtn.type = "button";
      inspectBtn.className = "btn btn-secondary btn-sm";
      inspectBtn.textContent = "Inspect";
      inspectBtn.addEventListener("click", () => openStudentInspector(stu.student_id));

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "btn btn-danger btn-sm";
      delBtn.textContent = "Delete";
      delBtn.style.marginLeft = "6px";
      delBtn.addEventListener("click", async () => {
        await global.EduBackend.deleteStudent(stu.student_id);
        showToast(`Deleted ${stu.student_id}`, "info");
        loadRecords();
      });

      actionTd.append(inspectBtn, delBtn);

      tr.append(
        cell(stu.student_id),
        cell(stu.student_name || "Student"),
        cell(`Sem ${stu.semester}`),
        cell(stu.course_name ? `${stu.subject} · ${stu.course_name}` : stu.subject),
        cell(`${Number(stu.attendance).toFixed(1)}%`),
        cell(`${Number(stu.assignment_score).toFixed(1)}`),
        cell(`${Number(stu.midterm_marks).toFixed(1)}`),
        cell(`${Number(stu.study_hours).toFixed(1)}h`),
        cell(`${Number(stu.previous_gpa).toFixed(2)}`),
        cell(stu.final_marks !== null && stu.final_marks !== undefined ? `${Number(stu.final_marks).toFixed(1)}` : "Pending"),
        riskTd,
        actionTd
      );
      tbody.appendChild(tr);
    });
  }

  /* ---------- Page 3: Performance Prediction ---------- */
  function syncSliderReadouts() {
    document.getElementById("predAttendanceOut").textContent = `${document.getElementById("predAttendance").value}%`;
    document.getElementById("predAssignmentOut").textContent = document.getElementById("predAssignment").value;
    document.getElementById("predMidtermOut").textContent = document.getElementById("predMidterm").value;
    document.getElementById("predStudyHoursOut").textContent = `${Number(document.getElementById("predStudyHours").value).toFixed(1)} hrs`;
    document.getElementById("predGpaOut").textContent = Number(document.getElementById("predGpa").value).toFixed(2);
    document.getElementById("predParticipationOut").textContent = Number(document.getElementById("predParticipation").value).toFixed(1);
  }

  function fillPredictionInputs(stu) {
    document.getElementById("predStudentId").value = stu.student_id;
    document.getElementById("predSubject").value = stu.subject;
    document.getElementById("predAttendance").value = stu.attendance;
    document.getElementById("predAssignment").value = stu.assignment_score;
    document.getElementById("predMidterm").value = stu.midterm_marks;
    document.getElementById("predStudyHours").value = stu.study_hours;
    document.getElementById("predGpa").value = stu.previous_gpa;
    document.getElementById("predParticipation").value = stu.class_participation;
    syncSliderReadouts();
  }

  async function initPredictionPage() {
    if (state.students.length === 0) {
      const res = await global.EduBackend.getStudents({});
      state.students = res.students;
    }
    const select = document.getElementById("predStudentSelect");
    populateStudentSelect(select, state.students);
    const defaultId = state.students.some((s) => s.student_id === "RK4P25PNA33")
      ? "RK4P25PNA33"
      : state.students[0]?.student_id;
    if (defaultId && !select.dataset.initialized) {
      select.value = defaultId;
      const stu = state.students.find((s) => s.student_id === defaultId);
      if (stu) fillPredictionInputs(stu);
      select.dataset.initialized = "true";
    }
    await runPrediction(false);
  }

  async function runPrediction(saveHistory = false) {
    const payload = {
      student_id: document.getElementById("predStudentId").value.trim() || "CUSTOM",
      subject: document.getElementById("predSubject").value,
      attendance: Number(document.getElementById("predAttendance").value),
      assignment_score: Number(document.getElementById("predAssignment").value),
      midterm_marks: Number(document.getElementById("predMidterm").value),
      study_hours: Number(document.getElementById("predStudyHours").value),
      previous_gpa: Number(document.getElementById("predGpa").value),
      class_participation: Number(document.getElementById("predParticipation").value),
      save_history: saveHistory,
    };

    const data = await global.EduBackend.predict(payload);
    const pred = data.prediction;
    state.activePlanStudentId = data.student.student_id;

    document.getElementById("predResultTitle").textContent = `Predicted Outcome — ${data.student.student_id} (${data.student.subject})`;
    const badge = document.getElementById("predRiskBadge");
    badge.className = `risk-badge risk-${pred.risk_category.toLowerCase()}`;
    badge.textContent = `${pred.risk_category} risk`;

    document.getElementById("predExpectedMarks").textContent = `${pred.expected_marks.toFixed(1)} / 100`;
    document.getElementById("predExpectedGrade").textContent = pred.expected_grade;
    document.getElementById("predPassProb").textContent = `${pred.pass_probability.toFixed(1)}%`;
    const sign = pred.marks_delta_vs_midterm >= 0 ? "+" : "";
    document.getElementById("predTrend").textContent = `${pred.performance_trend} (${sign}${pred.marks_delta_vs_midterm.toFixed(1)})`;

    const probWrap = document.getElementById("predRiskProbs");
    probWrap.replaceChildren();
    [
      { key: "Low", color: "#3b82f6" },
      { key: "Medium", color: "#10b981" },
      { key: "High", color: "#ef4444" },
    ].forEach((tier) => {
      const pct = pred.risk_probabilities[tier.key] || 0;
      const box = document.createElement("div");
      box.className = "prob-box";
      const top = document.createElement("div");
      top.className = "prob-box-top";
      const lbl = document.createElement("span");
      lbl.textContent = `${tier.key} Risk`;
      const val = document.createElement("strong");
      val.textContent = `${pct.toFixed(1)}%`;
      top.append(lbl, val);

      const track = document.createElement("div");
      track.className = "prob-track";
      const fill = document.createElement("div");
      fill.className = "prob-fill";
      fill.style.width = `${pct}%`;
      fill.style.background = tier.color;
      track.appendChild(fill);
      box.append(top, track);
      probWrap.appendChild(box);
    });

    global.EduCharts.renderDivergingBarChart(document.getElementById("xaiChart"), pred.explanations);
    const bullets = document.getElementById("xaiBullets");
    bullets.replaceChildren();
    pred.explanations.slice(0, 4).forEach((item) => {
      const li = document.createElement("li");
      const icon = item.status === "Risk Driver" ? "🔴" : item.status === "Protective Factor" ? "🟢" : "⚪";
      li.textContent = `${icon} ${item.status}: ${item.summary}`;
      bullets.appendChild(li);
    });

    global.EduCharts.renderLineChart(
      document.getElementById("forecastChart"),
      ["Now", "Week 2", "Week 4", "Finals"],
      [{ name: "Projected Marks", color: "#38bdf8", values: pred.forecast.map((f) => f.projected_marks) }],
      0,
      100
    );

    const pills = document.getElementById("forecastPills");
    pills.replaceChildren();
    pred.forecast.forEach((f) => {
      const pill = document.createElement("div");
      pill.className = "forecast-pill";
      pill.textContent = `${f.milestone}: ${f.projected_marks}/100 (${f.projected_grade}, ${f.projected_risk})`;
      pills.appendChild(pill);
    });

    renderRecommendationsList(document.getElementById("predRecommendations"), data.recommendations);

    if (saveHistory) {
      showToast(`Prediction logged for ${data.student.student_id}`, "success");
    }
  }

  function renderRecommendationsList(container, recs) {
    container.replaceChildren();
    recs.forEach((rec) => {
      const item = document.createElement("div");
      item.className = "rec-item";
      const top = document.createElement("div");
      top.className = "rec-top";
      const badge = document.createElement("span");
      badge.className = `risk-badge risk-${rec.priority.toLowerCase()}`;
      badge.textContent = rec.priority;
      const prob = document.createElement("span");
      prob.textContent = rec.problem;
      top.append(badge, prob);

      const desc = document.createElement("p");
      desc.className = "rec-desc";
      desc.textContent = rec.recommendation;
      item.append(top, desc);
      container.appendChild(item);
    });
  }

  /* ---------- Page 4: Risk Analysis ---------- */
  async function loadRiskAnalysis() {
    const data = await global.EduBackend.getRiskAnalysis();
    document.getElementById("riskHighCount").textContent = data.summary.high;
    document.getElementById("riskMedCount").textContent = data.summary.medium;
    document.getElementById("riskLowCount").textContent = data.summary.low;
    document.getElementById("riskPassAvg").textContent = `${data.summary.avg_pass_prob.toFixed(1)}%`;

    global.EduCharts.renderScatterChart(document.getElementById("riskScatterChart"), data.scatter);

    const impItems = Object.entries(data.feature_importance).map(([k, v]) => ({
      label: FEATURE_LABELS[k] || k,
      value: Number((v * 100).toFixed(1)),
    }));
    global.EduCharts.renderHorizontalBarChart(document.getElementById("riskImportanceChart"), impItems);

    const renderTriage = () => {
      const filter = document.getElementById("riskTriageFilter").value;
      const rows = data.triage.filter((r) => {
        if (filter === "AtRisk") return r.predicted_risk === "High" || r.predicted_risk === "Medium";
        if (filter === "All") return true;
        return r.predicted_risk === filter;
      });

      const tbody = document.getElementById("riskTriageBody");
      tbody.replaceChildren();
      rows.slice(0, 100).forEach((r) => {
        const tr = document.createElement("tr");
        const riskTd = document.createElement("td");
        riskTd.appendChild(createRiskBadge(r.predicted_risk));

        const actTd = document.createElement("td");
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "btn btn-secondary btn-sm";
        btn.textContent = "Study Plan";
        btn.addEventListener("click", () => {
          state.activePlanStudentId = r.student_id;
          switchPage("plans");
        });
        actTd.appendChild(btn);

        tr.append(
          cell(r.student_id),
          cell(r.subject),
          cell(`${Number(r.attendance).toFixed(0)}%`),
          cell(`${Number(r.midterm_marks).toFixed(0)}`),
          cell(`${Number(r.predicted_marks).toFixed(1)} (${r.expected_grade})`),
          cell(`${Number(r.pass_probability).toFixed(1)}%`),
          riskTd,
          cell(`${Number(r.high_risk_probability).toFixed(1)}%`),
          actTd
        );
        tbody.appendChild(tr);
      });
    };

    document.getElementById("riskTriageFilter").onchange = renderTriage;
    renderTriage();
  }

  /* ---------- Page 5: Improvement Plans ---------- */
  async function loadImprovementPlan() {
    if (state.students.length === 0) {
      const res = await global.EduBackend.getStudents({});
      state.students = res.students;
    }
    const select = document.getElementById("planStudentSelect");
    populateStudentSelect(select, state.students);
    if (state.students.some((s) => s.student_id === state.activePlanStudentId)) {
      select.value = state.activePlanStudentId;
    }

    const studentId = select.value || "RK4P25PNA33";
    const targetHours = document.getElementById("planTargetHours").value;
    document.getElementById("planTargetHoursOut").textContent = `${Number(targetHours).toFixed(1)} hrs`;

    const data = await global.EduBackend.getImprovementPlan(studentId, targetHours);
    const stu = data.student;
    const pred = data.prediction;
    state.activeStudyPlan = data.study_plan;

    const displayName = stu.student_name && stu.student_name !== "Student" ? `${stu.student_name} (${stu.student_id})` : stu.student_id;
    document.getElementById("planStudentTitle").textContent = `${displayName} — ${stu.course_name || stu.subject}`;
    const badge = document.getElementById("planRiskBadge");
    badge.className = `risk-badge risk-${pred.risk_category.toLowerCase()}`;
    badge.textContent = `${pred.risk_category} risk`;

    document.getElementById("planAttMetric").textContent = `${Number(stu.attendance).toFixed(1)}%`;
    document.getElementById("planMidMetric").textContent = `${Number(stu.midterm_marks).toFixed(1)}/100`;
    document.getElementById("planPredMetric").textContent = `${pred.expected_marks.toFixed(1)}/100 (${pred.expected_grade})`;

    renderRecommendationsList(document.getElementById("planRecList"), data.recommendations);

    const tbody = document.getElementById("studyPlanBody");
    tbody.replaceChildren();
    let totalHrs = 0;
    data.study_plan.forEach((row) => {
      totalHrs += Number(row["Duration (hrs)"]);
      const tr = document.createElement("tr");
      tr.append(
        cell(row.Day),
        cell(row["Focus Area"]),
        cell(`${Number(row["Duration (hrs)"]).toFixed(1)}h`),
        cell(row["Action Plan"])
      );
      tbody.appendChild(tr);
    });
    document.getElementById("planWeeklyTotalLabel").textContent =
      `Total planned: ${totalHrs.toFixed(1)} hrs/week (baseline: ${(Number(stu.study_hours) * 7).toFixed(1)} hrs/week)`;
  }

  /* ---------- Page 6: Reports & Models ---------- */
  async function loadReportsPage() {
    if (state.students.length === 0) {
      const res = await global.EduBackend.getStudents({});
      state.students = res.students;
    }
    const sel = document.getElementById("reportStudentSelect");
    populateStudentSelect(sel, state.students);
    if (state.students.some((s) => s.student_id === "RK4P25PNA33") && !sel.dataset.init) {
      sel.value = "RK4P25PNA33";
      sel.dataset.init = "true";
    }

    const meta = await global.EduBackend.getModelMetrics();
    document.getElementById("bestRegLabel").textContent = `Best model: ${meta.best_marks_model}`;
    document.getElementById("bestClfLabel").textContent = `Best model: ${meta.best_risk_model}`;
    document.getElementById("modelMetaSummary").textContent =
      `Trained on ${meta.train_rows} students, evaluated on ${meta.test_rows} held-out test records`;

    const regBody = document.getElementById("regMetricsBody");
    regBody.replaceChildren();
    (meta.regression_comparison || []).forEach((r) => {
      const tr = document.createElement("tr");
      tr.append(
        cell(r.model === meta.best_marks_model ? `${r.model} ★` : r.model),
        cell(r.mae.toFixed(3)),
        cell(r.rmse.toFixed(3)),
        cell(r.r2.toFixed(4))
      );
      regBody.appendChild(tr);
    });

    const clfBody = document.getElementById("clfMetricsBody");
    clfBody.replaceChildren();
    (meta.classification_comparison || []).forEach((c) => {
      const tr = document.createElement("tr");
      tr.append(
        cell(c.model === meta.best_risk_model ? `${c.model} ★` : c.model),
        cell(`${(c.accuracy * 100).toFixed(1)}%`),
        cell(`${(c.precision * 100).toFixed(1)}%`),
        cell(`${(c.recall * 100).toFixed(1)}%`),
        cell(`${(c.f1_score * 100).toFixed(1)}%`)
      );
      clfBody.appendChild(tr);
    });

    const cmWrap = document.getElementById("confusionMatrixContainer");
    cmWrap.replaceChildren();
    const labels = meta.confusion_matrix_labels || ["Low", "Medium", "High"];
    const cm = meta.best_risk_confusion_matrix || [];
    const maxCell = Math.max(1, ...cm.flat());

    const grid = document.createElement("div");
    grid.className = "cm-grid";
    grid.style.gridTemplateColumns = `90px repeat(${labels.length}, 80px)`;

    const corner = document.createElement("div");
    corner.className = "cm-header";
    corner.textContent = "Actual \\ Pred";
    grid.appendChild(corner);

    labels.forEach((lbl) => {
      const h = document.createElement("div");
      h.className = "cm-header";
      h.textContent = lbl;
      grid.appendChild(h);
    });

    cm.forEach((rowVals, i) => {
      const rowLbl = document.createElement("div");
      rowLbl.className = "cm-header";
      rowLbl.textContent = labels[i];
      grid.appendChild(rowLbl);

      rowVals.forEach((val) => {
        const c = document.createElement("div");
        c.className = "cm-cell";
        const intensity = 0.14 + (val / maxCell) * 0.65;
        c.style.background = `rgba(59, 130, 246, ${intensity.toFixed(2)})`;
        c.textContent = String(val);
        grid.appendChild(c);
      });
    });

    cmWrap.appendChild(grid);
  }

  /* ---------- Native Modals ---------- */
  async function openStudentInspector(studentId) {
    const dialog = document.getElementById("inspectorDialog");
    const data = await global.EduBackend.getImprovementPlan(studentId);
    const stu = data.student;
    const pred = data.prediction;

    const displayWho = stu.student_name && stu.student_name !== "Student" ? `${stu.student_name} · ${stu.student_id}` : `Student ${stu.student_id}`;
    document.getElementById("inspectorTitle").textContent = `${displayWho} (${stu.subject})`;
    document.getElementById("inspectorSubtitle").textContent = `${stu.course_name ? stu.course_name + " · " : ""}Semester ${stu.semester} · Risk: ${pred.risk_category}`;

    const body = document.getElementById("inspectorBody");
    body.replaceChildren();

    const stats = document.createElement("div");
    stats.className = "kpi-grid kpi-grid-compact";
    [
      ["Attendance", `${Number(stu.attendance).toFixed(0)}%`],
      ["Midterm", `${Number(stu.midterm_marks).toFixed(0)}/100`],
      ["Pred Final", `${pred.expected_marks.toFixed(1)} (${pred.expected_grade})`],
      ["Pass Prob", `${pred.pass_probability.toFixed(1)}%`],
    ].forEach(([k, v]) => {
      const box = document.createElement("div");
      box.className = "kpi-mini";
      const lbl = document.createElement("span");
      lbl.className = "kpi-label";
      lbl.textContent = k;
      const val = document.createElement("strong");
      val.textContent = v;
      box.append(lbl, val);
      stats.appendChild(box);
    });

    const recWrap = document.createElement("div");
    renderRecommendationsList(recWrap, data.recommendations.slice(0, 3));
    body.append(stats, recWrap);

    document.getElementById("inspectorPlanBtn").onclick = () => {
      dialog.close();
      state.activePlanStudentId = stu.student_id;
      switchPage("plans");
    };
    document.getElementById("inspectorPredictBtn").onclick = () => {
      dialog.close();
      fillPredictionInputs(stu);
      const sel = document.getElementById("predStudentSelect");
      if ([...sel.options].some((o) => o.value === stu.student_id)) {
        sel.value = stu.student_id;
      }
      switchPage("prediction");
    };

    dialog.showModal();
  }

  function wireDialogLightDismiss(dialog) {
    dialog.addEventListener("click", (e) => {
      if (e.target === dialog) dialog.close();
    });
  }

  /* ---------- Event Wiring ---------- */
  function initEvents() {
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchPage(btn.dataset.page));
    });

    document.getElementById("openSidebarBtn").addEventListener("click", openMobileSidebar);
    document.getElementById("closeSidebarBtn").addEventListener("click", closeMobileSidebar);
    document.getElementById("sidebarBackdrop").addEventListener("click", closeMobileSidebar);

    document.getElementById("topRiskAlertBtn").addEventListener("click", () => switchPage("risk"));
    document.getElementById("viewAllRiskBtn").addEventListener("click", () => switchPage("risk"));
    document.getElementById("dashQuickPredictBtn").addEventListener("click", () => switchPage("prediction"));

    document.getElementById("dashSubjectFilter").addEventListener("change", loadDashboard);
    document.getElementById("dashSemesterFilter").addEventListener("change", loadDashboard);

    ["recordsSearch", "recordsSubject", "recordsRisk", "recordsSemester"].forEach((id) => {
      const node = document.getElementById(id);
      node.addEventListener(id === "recordsSearch" ? "input" : "change", loadRecords);
    });

    const studentDialog = document.getElementById("studentFormDialog");
    wireDialogLightDismiss(studentDialog);
    wireDialogLightDismiss(document.getElementById("inspectorDialog"));

    document.getElementById("openAddStudentBtn").addEventListener("click", () => {
      document.getElementById("mStudentId").value = `STU${101 + state.students.length}`;
      studentDialog.showModal();
    });
    document.getElementById("closeStudentDialogBtn").addEventListener("click", () => studentDialog.close());
    document.getElementById("cancelStudentDialogBtn").addEventListener("click", () => studentDialog.close());
    document.getElementById("closeInspectorBtn").addEventListener("click", () => {
      document.getElementById("inspectorDialog").close();
    });

    document.getElementById("studentModalForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const rawFinal = document.getElementById("mFinalMarks").value.trim();
      const payload = {
        student_id: document.getElementById("mStudentId").value.trim(),
        student_name: document.getElementById("mStudentName").value.trim() || "Student",
        course_name: document.getElementById("mCourseName").value.trim(),
        semester: Number(document.getElementById("mSemester").value),
        subject: document.getElementById("mSubject").value,
        attendance: Number(document.getElementById("mAttendance").value),
        assignment_score: Number(document.getElementById("mAssignment").value),
        midterm_marks: Number(document.getElementById("mMidterm").value),
        study_hours: Number(document.getElementById("mStudyHours").value),
        previous_gpa: Number(document.getElementById("mGpa").value),
        class_participation: Number(document.getElementById("mParticipation").value),
        final_marks: rawFinal === "" ? null : Number(rawFinal),
      };
      await global.EduBackend.saveStudent(payload);
      studentDialog.close();
      showToast(`Saved ${payload.student_id}`, "success");
      loadRecords();
    });

    document.getElementById("csvImportInput").addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      if (global.EduBackend.isFileProtocol) {
        showToast("Batch CSV import requires running python server.py", "info");
        e.target.value = "";
        return;
      }
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch("/api/students/import", { method: "POST", body: formData });
      const json = await res.json();
      showToast(`Imported ${json.count} student records`, "success");
      e.target.value = "";
      loadRecords();
    });

    [
      "predAttendance",
      "predAssignment",
      "predMidterm",
      "predStudyHours",
      "predGpa",
      "predParticipation",
    ].forEach((id) => {
      document.getElementById(id).addEventListener("input", syncSliderReadouts);
    });

    document.getElementById("predStudentSelect").addEventListener("change", async (e) => {
      const stu = state.students.find((s) => s.student_id === e.target.value);
      if (stu) {
        fillPredictionInputs(stu);
        await runPrediction(false);
      }
    });

    document.getElementById("predictionForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const saveHist = document.getElementById("predSaveHistory").checked;
      await runPrediction(saveHist);
    });

    document.getElementById("predToPlanBtn").addEventListener("click", () => switchPage("plans"));

    document.getElementById("planStudentSelect").addEventListener("change", (e) => {
      state.activePlanStudentId = e.target.value;
      loadImprovementPlan();
    });
    document.getElementById("planTargetHours").addEventListener("input", loadImprovementPlan);

    document.getElementById("downloadPlanCsvBtn").addEventListener("click", () => {
      if (!state.activeStudyPlan.length) return;
      const cols = ["Day", "Focus Area", "Duration (hrs)", "Action Plan"];
      const lines = [cols.join(",")];
      state.activeStudyPlan.forEach((row) => {
        lines.push(cols.map((c) => `"${String(row[c] ?? "").replace(/"/g, '""')}"`).join(","));
      });
      const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = `${state.activePlanStudentId}_study_plan.csv`;
      link.click();
      URL.revokeObjectURL(link.href);
    });

    document.getElementById("downloadPlanPdfBtn").addEventListener("click", () => {
      if (global.EduBackend.isFileProtocol) {
        global.print();
        return;
      }
      const sid = document.getElementById("planStudentSelect").value || "STU102";
      global.location.href = `/api/reports/student/${encodeURIComponent(sid)}.pdf`;
    });

    document.getElementById("downloadCohortCsvBtn").addEventListener("click", () => {
      if (global.EduBackend.isFileProtocol) {
        global.EduBackend.downloadCohortCsvFallback();
        return;
      }
      global.location.href = "/api/reports/cohort.csv";
    });

    document.getElementById("downloadCohortPdfBtn").addEventListener("click", () => {
      if (global.EduBackend.isFileProtocol) {
        global.print();
        return;
      }
      global.location.href = "/api/reports/cohort.pdf";
    });

    document.getElementById("downloadStudentPdfBtn").addEventListener("click", () => {
      if (global.EduBackend.isFileProtocol) {
        global.print();
        return;
      }
      const sid = document.getElementById("reportStudentSelect").value || "STU102";
      global.location.href = `/api/reports/student/${encodeURIComponent(sid)}.pdf`;
    });

    document.getElementById("retrainModelsBtn").addEventListener("click", async () => {
      if (global.EduBackend.isFileProtocol) {
        showToast("Model retraining runs via python server.py", "info");
        return;
      }
      const btn = document.getElementById("retrainModelsBtn");
      btn.disabled = true;
      btn.textContent = "Retraining...";
      try {
        const meta = await global.EduBackend.retrainModels();
        showToast(
          `Retrained! Marks: ${meta.best_marks_model} | Risk: ${meta.best_risk_model}`,
          "success"
        );
        await loadReportsPage();
      } finally {
        btn.disabled = false;
        btn.textContent = "Retrain Models on Database";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initTheme();
    initEvents();
    syncSliderReadouts();
    if (global.EduBackend.isFileProtocol) {
      document.getElementById("runtimeModeText").textContent = "Standalone Mode";
    }
    loadDashboard().catch((err) => showToast(`Failed to load dashboard: ${err.message}`, "error"));
  });
})(window);
