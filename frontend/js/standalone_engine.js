/**
 * Dual-mode API adapter: uses live FastAPI/Starlette backend over HTTP,
 * and seamlessly falls back to embedded dataset + JS inference over file://.
 */
(function (global) {
  const SUBJECTS = ["Maths", "Physics", "Programming", "AI/ML"];
  const SUBJECT_OFFSET = { Maths: -4.0, Physics: 0.0, Programming: 5.5, "AI/ML": 2.5 };
  const STORAGE_KEY = "edupredict_local_students_v1";
  const HISTORY_KEY = "edupredict_local_history_v1";

  const isFileProtocol = global.location.protocol === "file:";
  const isStaticHost =
    isFileProtocol ||
    global.location.hostname.endsWith("github.io") ||
    global.location.hostname.endsWith("pages.dev");
  let useLocalMode = isStaticHost;

  function getLocalStudents() {
    const saved = global.localStorage.getItem(STORAGE_KEY);
    if (saved) {
      try {
        return JSON.parse(saved);
      } catch (_) {}
    }
    const base = (global.STANDALONE_BUNDLE && global.STANDALONE_BUNDLE.students) || [];
    return base.map((r) => ({ ...r }));
  }

  function saveLocalStudents(list) {
    global.localStorage.setItem(STORAGE_KEY, JSON.stringify(list));
  }

  function marksToGrade(m) {
    if (m >= 90) return "A+";
    if (m >= 80) return "A";
    if (m >= 70) return "B+";
    if (m >= 60) return "B";
    if (m >= 50) return "C";
    if (m >= 40) return "D";
    return "F";
  }

  function assignRisk(finalMarks, attendance, midterm) {
    const composite = 0.55 * finalMarks + 0.25 * attendance + 0.2 * midterm;
    if (finalMarks < 48 || attendance < 62 || composite < 54) return "High";
    if (finalMarks < 68 || attendance < 76 || composite < 71) return "Medium";
    return "Low";
  }

  function erf(x) {
    const sign = x >= 0 ? 1 : -1;
    const ax = Math.abs(x);
    const t = 1 / (1 + 0.3275911 * ax);
    const y =
      1 -
      (((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t +
        0.254829592) *
        t) *
        Math.exp(-ax * ax);
    return sign * y;
  }

  function computePassProb(marks) {
    const z = (marks - 40.0) / 3.1;
    const prob = 0.5 * (1 + erf(z / Math.SQRT2));
    return Math.round(Math.max(0.001, Math.min(0.999, prob)) * 1000) / 10;
  }

  function predictRowLocal(stu) {
    const att = Number(stu.attendance);
    const assign = Number(stu.assignment_score);
    const mid = Number(stu.midterm_marks);
    const hrs = Number(stu.study_hours);
    const gpa = Number(stu.previous_gpa);
    const part = Number(stu.class_participation);
    const offset = SUBJECT_OFFSET[stu.subject] || 0;

    const rawMarks =
      0.22 * att +
      0.24 * assign +
      0.34 * mid +
      2.3 * hrs +
      1.4 * gpa +
      0.7 * part +
      0.35 * offset -
      5.0;
    const expectedMarks = Math.round(Math.max(0, Math.min(100, rawMarks)) * 10) / 10;
    const risk = assignRisk(expectedMarks, att, mid);
    const delta = Math.round((expectedMarks - mid) * 10) / 10;
    const trend = delta >= 3 ? "Improving" : delta <= -3 ? "Declining" : "Stable";

    // Smooth risk probabilities
    const highScore = Math.max(0, 62 - expectedMarks) * 2.2 + Math.max(0, 65 - att) * 1.4;
    const lowScore = Math.max(0, expectedMarks - 64) * 2.0 + Math.max(0, att - 72) * 1.2;
    const medScore = 25;
    const sumS = highScore + lowScore + medScore || 1;
    const pHigh = Math.round((highScore / sumS) * 1000) / 10;
    const pLow = Math.round((lowScore / sumS) * 1000) / 10;
    const pMed = Math.max(0, Math.round((100 - pHigh - pLow) * 10) / 10);

    const meta = (global.STANDALONE_BUNDLE && global.STANDALONE_BUNDLE.metadata) || {};
    const stats = meta.feature_stats || {};
    const imps = meta.risk_feature_importance || {};
    const names = {
      attendance: "Attendance (%)",
      assignment_score: "Assignment Score",
      midterm_marks: "Midterm Marks",
      study_hours: "Daily Study Hours",
      previous_gpa: "Previous CGPA (0-10)",
      class_participation: "Class Participation (1-10)",
    };

    const explanations = Object.keys(names).map((feat) => {
      const val = Number(stu[feat]);
      const st = stats[feat] || { low_risk_mean: val, std: 1.0 };
      const bm = Number(st.low_risk_mean);
      const sd = Math.max(Number(st.std) || 1.0, 0.01);
      const w = Number(imps[feat] || 0.16);
      const deficit = (bm - val) / sd;
      const impact = Math.round(deficit * w * 10000) / 100;
      let status = "Neutral";
      let summary = `${names[feat]} (${val.toFixed(1)}) is near the low-risk average (${bm.toFixed(1)}).`;
      if (deficit > 0.35) {
        status = "Risk Driver";
        summary = `${names[feat]} (${val.toFixed(1)}) is below the low-risk average (${bm.toFixed(1)}).`;
      } else if (deficit < -0.25) {
        status = "Protective Factor";
        summary = `${names[feat]} (${val.toFixed(1)}) exceeds the low-risk average (${bm.toFixed(1)}).`;
      }
      return {
        feature: feat,
        display_name: names[feat],
        value: val,
        benchmark: bm,
        importance: Math.round(w * 1000) / 10,
        risk_impact_score: impact,
        status,
        summary,
      };
    });
    explanations.sort((a, b) => Math.abs(b.risk_impact_score) - Math.abs(a.risk_impact_score));

    const scenarios = [
      ["Current Trajectory", 0, 0, 0, 0],
      ["Week 2 (+Study & Assignments)", 4, 8, 1.0, 0.8],
      ["Week 4 (+Attendance & Practice)", 10, 15, 1.5, 1.5],
      ["Finals Target (Full Plan)", 16, 22, 2.0, 2.0],
    ];
    const forecast = scenarios.map(([label, dA, dAs, dH, dP]) => {
      const mAtt = Math.min(100, att + dA);
      const mAs = Math.min(100, assign + dAs);
      const mH = Math.min(10, hrs + dH);
      const mP = Math.min(10, part + dP);
      const mRaw =
        0.22 * mAtt + 0.24 * mAs + 0.34 * mid + 2.3 * mH + 1.4 * gpa + 0.7 * mP + 0.35 * offset - 5.0;
      const pm = Math.round(Math.max(0, Math.min(100, mRaw)) * 10) / 10;
      return {
        milestone: label,
        projected_marks: pm,
        projected_grade: marksToGrade(pm),
        projected_risk: assignRisk(pm, mAtt, mid),
      };
    });

    return {
      expected_marks: expectedMarks,
      expected_grade: marksToGrade(expectedMarks),
      pass_probability: computePassProb(expectedMarks),
      marks_delta_vs_midterm: delta,
      performance_trend: trend,
      risk_category: risk,
      risk_probabilities: { Low: pLow, Medium: pMed, High: pHigh },
      explanations,
      forecast,
    };
  }

  function buildRecommendationsLocal(stu, pred) {
    const recs = [];
    const att = Number(stu.attendance);
    const mid = Number(stu.midterm_marks);
    const assign = Number(stu.assignment_score);
    const hrs = Number(stu.study_hours);
    const part = Number(stu.class_participation);
    const gpa = Number(stu.previous_gpa);
    const tips = {
      Maths: "Practice 15-20 daily problem sets and review core formulas before timed drills.",
      Physics: "Focus on conceptual derivations, circuit/free-body diagrams, and numericals.",
      Programming: "Write and debug code daily; build small test scripts for weak topics.",
      "AI/ML": "Work through step-by-step model math and implement small datasets in Python.",
    };
    if (att < 75) {
      recs.push({
        priority: att < 62 ? "High" : "Medium",
        problem: `Low attendance (${att.toFixed(1)}%)`,
        recommendation: "Attend regular classes and labs; target at least 85% attendance over the next 4 weeks.",
      });
    }
    if (mid < 60) {
      recs.push({
        priority: mid < 45 ? "High" : "Medium",
        problem: `Poor ${stu.subject} midterm marks (${mid.toFixed(1)}/100)`,
        recommendation: tips[stu.subject] || "Practice daily past-paper questions.",
      });
    }
    if (assign < 65) {
      recs.push({
        priority: assign < 50 ? "High" : "Medium",
        problem: `Low assignment scores (${assign.toFixed(1)}/100)`,
        recommendation: "Complete pending assignments early and review rubric feedback with instructors.",
      });
    }
    if (hrs < 2.5 || (pred && pred.marks_delta_vs_midterm < 0)) {
      recs.push({
        priority: "Medium",
        problem: `Insufficient exam preparation (${hrs.toFixed(1)} hrs/day)`,
        recommendation: "Follow a structured weekly study plan with 45-minute focused study blocks.",
      });
    }
    if (part < 5.0) {
      recs.push({
        priority: "Low",
        problem: `Low class participation (${part.toFixed(1)}/10)`,
        recommendation: "Join tutorial discussions and attend weekly instructor office hours.",
      });
    }
    if (gpa < 5.75) {
      recs.push({
        priority: "Medium",
        problem: `Low previous CGPA (${gpa.toFixed(2)}/10.0)`,
        recommendation: "Pair with an academic mentor or peer tutor to close prerequisite gaps.",
      });
    }
    if (pred && pred.risk_category === "High") {
      recs.push({
        priority: "High",
        problem: "Classified as High Academic Risk",
        recommendation: "Schedule immediate academic counselling and bi-weekly progress checkpoints.",
      });
    }
    if (!recs.length) {
      recs.push({
        priority: "Low",
        problem: "On track for strong performance",
        recommendation: `Maintain consistency in ${stu.subject}; attempt advanced practice problems.`,
      });
    }
    const order = { High: 0, Medium: 1, Low: 2 };
    recs.sort((a, b) => (order[a.priority] ?? 3) - (order[b.priority] ?? 3));
    return recs;
  }

  function buildStudyPlanLocal(stu, targetHours) {
    const hrs = Number(targetHours || Math.min(5.5, Math.max(2.5, Number(stu.study_hours) + 1.5)));
    const subj = stu.subject || "Core Subject";
    const primary = Number(stu.midterm_marks) < 65 ? `${subj} Core Concepts & Drills` : `${subj} Advanced Practice`;
    const secondary = Number(stu.assignment_score) < 70 ? "Pending Assignments & Lab Work" : `${subj} Mock Practice`;
    return [
      { Day: "Monday", "Focus Area": primary, "Duration (hrs)": hrs, "Action Plan": `Review lecture notes and solve 10 ${subj} problems.` },
      { Day: "Tuesday", "Focus Area": secondary, "Duration (hrs)": hrs, "Action Plan": "Complete assignment tasks and note questions for office hours." },
      { Day: "Wednesday", "Focus Area": `${subj} Active Recall`, "Duration (hrs)": Math.max(2, hrs - 0.5), "Action Plan": "Summarize key formulas and concepts from memory." },
      { Day: "Thursday", "Focus Area": primary, "Duration (hrs)": hrs, "Action Plan": "Attend instructor office hours or peer study group." },
      { Day: "Friday", "Focus Area": "Timed Practice Quiz", "Duration (hrs)": Math.max(2, hrs - 0.5), "Action Plan": `Take a 45-minute timed mini-test on ${subj}.` },
      { Day: "Saturday", "Focus Area": "Full-Length Revision", "Duration (hrs)": hrs + 0.5, "Action Plan": "Solve one full past-exam paper under exam conditions." },
      { Day: "Sunday", "Focus Area": "Light Review & Planning", "Duration (hrs)": 1.5, "Action Plan": "Review error log and set targets for next week." },
    ];
  }

  function buildNotificationsLocal(rows) {
    const alerts = [];
    rows.forEach((r) => {
      if (r.predicted_risk === "High") {
        alerts.push({
          severity: "Critical",
          student_id: r.student_id,
          subject: r.subject,
          message: `${r.student_id} (${r.subject}) flagged HIGH RISK — predicted ${r.predicted_marks}/100, attendance ${Math.round(r.attendance)}%, midterm ${Math.round(r.midterm_marks)}/100.`,
        });
      } else if (r.predicted_change <= -5 || r.attendance < 65) {
        alerts.push({
          severity: "Warning",
          student_id: r.student_id,
          subject: r.subject,
          message: `${r.student_id} (${r.subject}) shows drop risk — attendance ${Math.round(r.attendance)}%, expected change ${r.predicted_change >= 0 ? "+" : ""}${r.predicted_change} pts.`,
        });
      }
    });
    alerts.sort((a, b) => (a.severity === "Critical" ? 0 : 1) - (b.severity === "Critical" ? 0 : 1));
    return alerts;
  }

  function enrichBatch(rows) {
    return rows.map((s) => {
      const p = predictRowLocal(s);
      return {
        ...s,
        predicted_marks: p.expected_marks,
        expected_grade: p.expected_grade,
        pass_probability: p.pass_probability,
        predicted_risk: p.risk_category,
        high_risk_probability: p.risk_probabilities.High,
        predicted_change: p.marks_delta_vs_midterm,
        display_score: s.final_marks !== null && s.final_marks !== undefined ? Number(s.final_marks) : p.expected_marks,
      };
    });
  }

  async function request(url, options = {}, fallbackFn) {
    if (useLocalMode) {
      return fallbackFn();
    }
    try {
      const res = await fetch(url, options);
      if (!res.ok) throw new Error(await res.text());
      return await res.json();
    } catch (_) {
      useLocalMode = true;
      return fallbackFn();
    }
  }

  global.EduBackend = {
    get isStaticMode() {
      return useLocalMode;
    },
    isFileProtocol,
    async getOverview(subject, semester) {
      return request(
        `/api/overview?subject=${encodeURIComponent(subject)}&semester=${encodeURIComponent(semester)}`,
        {},
        () => {
          const all = getLocalStudents();
          let filtered = all;
          if (subject !== "All") filtered = filtered.filter((s) => s.subject === subject);
          if (semester !== "All") filtered = filtered.filter((s) => Number(s.semester) === Number(semester));
          const enriched = enrichBatch(filtered);
          const counts = { Low: 0, Medium: 0, High: 0 };
          enriched.forEach((r) => {
            counts[r.predicted_risk] = (counts[r.predicted_risk] || 0) + 1;
          });
          const subjAvg = SUBJECTS.map((sub) => {
            const rows = enriched.filter((r) => r.subject === sub);
            if (!rows.length) return null;
            const mean = rows.reduce((a, b) => a + b.display_score, 0) / rows.length;
            return { subject: sub, avg_marks: Math.round(mean * 10) / 10 };
          }).filter(Boolean);

          const sems = [...new Set(enriched.map((r) => Number(r.semester)))].sort((a, b) => a - b);
          const semTrend = sems.map((sem) => {
            const rows = enriched.filter((r) => Number(r.semester) === sem);
            return {
              semester: sem,
              attendance: Math.round((rows.reduce((a, b) => a + Number(b.attendance), 0) / rows.length) * 10) / 10,
              midterm_marks: Math.round((rows.reduce((a, b) => a + Number(b.midterm_marks), 0) / rows.length) * 10) / 10,
              predicted_marks: Math.round((rows.reduce((a, b) => a + b.predicted_marks, 0) / rows.length) * 10) / 10,
            };
          });

          const top = [...enriched].sort((a, b) => b.display_score - a.display_score).slice(0, 8);
          return {
            kpis: {
              total_students: enriched.length,
              avg_attendance: enriched.length
                ? Math.round((enriched.reduce((a, b) => a + Number(b.attendance), 0) / enriched.length) * 10) / 10
                : 0,
              avg_marks: enriched.length
                ? Math.round((enriched.reduce((a, b) => a + b.display_score, 0) / enriched.length) * 10) / 10
                : 0,
              at_risk_count: counts.High,
            },
            subject_averages: subjAvg,
            risk_distribution: counts,
            top_performers: top,
            semester_trend: semTrend,
            notifications: buildNotificationsLocal(enriched).slice(0, 8),
            subjects: [...new Set(all.map((s) => s.subject))].sort(),
            semesters: [...new Set(all.map((s) => Number(s.semester)))].sort((a, b) => a - b),
          };
        }
      );
    },

    async getStudents(params) {
      const qs = new URLSearchParams(params).toString();
      return request(`/api/students?${qs}`, {}, () => {
        let rows = getLocalStudents();
        if (params.q) {
          const ql = params.q.toLowerCase();
          rows = rows.filter(
            (s) =>
              s.student_id.toLowerCase().includes(ql) ||
              String(s.student_name || "").toLowerCase().includes(ql) ||
              String(s.course_name || "").toLowerCase().includes(ql)
          );
        }
        if (params.subject && params.subject !== "All") rows = rows.filter((s) => s.subject === params.subject);
        if (params.risk && params.risk !== "All") rows = rows.filter((s) => s.risk_category === params.risk);
        if (params.semester && params.semester !== "All") rows = rows.filter((s) => Number(s.semester) === Number(params.semester));
        return { total: rows.length, students: rows };
      });
    },

    async saveStudent(payload) {
      return request(
        "/api/students",
        { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) },
        () => {
          const list = getLocalStudents();
          const finalM = payload.final_marks !== null && payload.final_marks !== "" ? Number(payload.final_marks) : null;
          const record = {
            ...payload,
            student_id: payload.student_id.toUpperCase(),
            final_marks: finalM,
            risk_category: assignRisk(finalM ?? payload.midterm_marks, payload.attendance, payload.midterm_marks),
          };
          const idx = list.findIndex((s) => s.student_id === record.student_id);
          if (idx >= 0) list[idx] = record;
          else list.unshift(record);
          saveLocalStudents(list);
          return { status: "saved", student: record };
        }
      );
    },

    async deleteStudent(studentId) {
      return request(`/api/students/${encodeURIComponent(studentId)}`, { method: "DELETE" }, () => {
        const list = getLocalStudents().filter((s) => s.student_id !== studentId);
        saveLocalStudents(list);
        return { status: "deleted" };
      });
    },

    async predict(payload) {
      return request(
        "/api/predict",
        { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) },
        () => {
          const pred = predictRowLocal(payload);
          const recs = buildRecommendationsLocal(payload, pred);
          const plan = buildStudyPlanLocal(payload);
          if (payload.save_history) {
            const hist = JSON.parse(global.localStorage.getItem(HISTORY_KEY) || "[]");
            hist.unshift({ student_id: payload.student_id, predicted_marks: pred.expected_marks, predicted_risk: pred.risk_category });
            global.localStorage.setItem(HISTORY_KEY, JSON.stringify(hist.slice(0, 20)));
          }
          return { student: payload, prediction: pred, recommendations: recs, study_plan: plan };
        }
      );
    },

    async getRiskAnalysis() {
      return request("/api/risk-analysis", {}, () => {
        const enriched = enrichBatch(getLocalStudents()).sort(
          (a, b) => b.high_risk_probability - a.high_risk_probability || a.predicted_marks - b.predicted_marks
        );
        const counts = { Low: 0, Medium: 0, High: 0 };
        enriched.forEach((r) => (counts[r.predicted_risk] += 1));
        const meta = (global.STANDALONE_BUNDLE && global.STANDALONE_BUNDLE.metadata) || {};
        return {
          summary: {
            high: counts.High,
            medium: counts.Medium,
            low: counts.Low,
            avg_pass_prob: enriched.length
              ? Math.round((enriched.reduce((a, b) => a + b.pass_probability, 0) / enriched.length) * 10) / 10
              : 0,
          },
          feature_importance: meta.risk_feature_importance || {},
          scatter: enriched,
          triage: enriched,
          notifications: buildNotificationsLocal(enriched).slice(0, 15),
        };
      });
    },

    async getImprovementPlan(studentId, targetHours) {
      const qs = targetHours ? `?target_hours=${encodeURIComponent(targetHours)}` : "";
      return request(`/api/improvement-plan/${encodeURIComponent(studentId)}${qs}`, {}, () => {
        const list = getLocalStudents();
        const stu = list.find((s) => s.student_id === studentId) || list[0];
        const pred = predictRowLocal(stu);
        return {
          student: stu,
          prediction: pred,
          recommendations: buildRecommendationsLocal(stu, pred),
          study_plan: buildStudyPlanLocal(stu, targetHours),
        };
      });
    },

    async getModelMetrics() {
      return request("/api/models/metrics", {}, () => {
        return (global.STANDALONE_BUNDLE && global.STANDALONE_BUNDLE.metadata) || {};
      });
    },

    async retrainModels() {
      return request("/api/models/retrain", { method: "POST" }, () => {
        return (global.STANDALONE_BUNDLE && global.STANDALONE_BUNDLE.metadata) || {};
      });
    },

    downloadCohortCsvFallback() {
      const rows = enrichBatch(getLocalStudents());
      const cols = ["student_id", "semester", "subject", "attendance", "assignment_score", "midterm_marks", "study_hours", "previous_gpa", "class_participation", "predicted_marks", "expected_grade", "pass_probability", "predicted_risk"];
      const csv = [cols.join(","), ...rows.map((r) => cols.map((c) => JSON.stringify(r[c] ?? "")).join(","))].join("\n");
      const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "student_performance_cohort.csv";
      a.click();
      URL.revokeObjectURL(a.href);
    },
  };
})(window);
