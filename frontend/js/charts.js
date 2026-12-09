/**
 * Lightweight, accessible SVG charting utilities with hover tooltips.
 * Exposed on window.EduCharts for universal file:// and http:// compatibility.
 */
(function (global) {
  const SVG_NS = "http://www.w3.org/2000/svg";

  function createSvg(width, height) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("role", "img");
    return svg;
  }

  function el(tag, attrs = {}, text = null) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs)) {
      node.setAttribute(k, String(v));
    }
    if (text !== null) node.textContent = String(text);
    return node;
  }

  function attachTooltip(target, htmlText) {
    const tip = document.getElementById("chartTooltip");
    if (!tip) return;
    target.addEventListener("mouseenter", (e) => {
      tip.textContent = htmlText;
      tip.hidden = false;
      tip.style.left = `${e.clientX + 12}px`;
      tip.style.top = `${e.clientY - 28}px`;
    });
    target.addEventListener("mousemove", (e) => {
      tip.style.left = `${e.clientX + 12}px`;
      tip.style.top = `${e.clientY - 28}px`;
    });
    target.addEventListener("mouseleave", () => {
      tip.hidden = true;
    });
  }

  function renderBarChart(container, items) {
    container.replaceChildren();
    if (!items || items.length === 0) {
      container.textContent = "No chart data available.";
      return;
    }

    const w = 520;
    const h = 250;
    const pad = { top: 28, right: 20, bottom: 38, left: 40 };
    const plotW = w - pad.left - pad.right;
    const plotH = h - pad.top - pad.bottom;

    const svg = createSvg(w, h);
    const defs = el("defs");
    const grad = el("linearGradient", { id: "barGrad", x1: "0", y1: "0", x2: "0", y2: "1" });
    grad.appendChild(el("stop", { offset: "0%", "stop-color": "#3b82f6" }));
    grad.appendChild(el("stop", { offset: "100%", "stop-color": "#1d4ed8" }));
    defs.appendChild(grad);
    svg.appendChild(defs);

    for (const tick of [0, 25, 50, 75, 100]) {
      const y = pad.top + plotH - (tick / 100) * plotH;
      svg.appendChild(
        el("line", {
          x1: pad.left,
          x2: w - pad.right,
          y1: y,
          y2: y,
          stroke: "rgba(148,163,184,0.22)",
          "stroke-dasharray": "3 4",
        })
      );
      svg.appendChild(
        el(
          "text",
          {
            x: pad.left - 8,
            y: y + 4,
            "text-anchor": "end",
            fill: "currentColor",
            "font-size": 11,
            opacity: 0.65,
          },
          tick
        )
      );
    }

    const slotW = plotW / items.length;
    const barW = Math.min(64, slotW * 0.56);

    items.forEach((item, idx) => {
      const val = Math.max(0, Math.min(100, Number(item.avg_marks)));
      const barH = (val / 100) * plotH;
      const x = pad.left + idx * slotW + (slotW - barW) / 2;
      const y = pad.top + plotH - barH;

      const rect = el("rect", {
        x,
        y,
        width: barW,
        height: barH,
        rx: 9,
        fill: "url(#barGrad)",
      });
      rect.style.cursor = "pointer";
      attachTooltip(rect, `${item.subject}: ${val.toFixed(1)} / 100`);
      svg.appendChild(rect);

      svg.appendChild(
        el(
          "text",
          {
            x: x + barW / 2,
            y: y - 7,
            "text-anchor": "middle",
            fill: "currentColor",
            "font-size": 12,
            "font-weight": 700,
          },
          `${Math.round(val)}/100`
        )
      );

      svg.appendChild(
        el(
          "text",
          {
            x: x + barW / 2,
            y: h - 12,
            "text-anchor": "middle",
            fill: "currentColor",
            "font-size": 12,
            opacity: 0.85,
          },
          item.subject
        )
      );
    });

    container.appendChild(svg);
  }

  function renderDonutChart(container, legendContainer, counts) {
    container.replaceChildren();
    legendContainer.replaceChildren();

    const entries = [
      { key: "Low", label: "Low risk", color: "#3b82f6", count: counts.Low || 0 },
      { key: "Medium", label: "Medium risk", color: "#10b981", count: counts.Medium || 0 },
      { key: "High", label: "High risk", color: "#f59e0b", count: counts.High || 0 },
    ];
    const total = entries.reduce((acc, e) => acc + e.count, 0) || 1;

    const size = 200;
    const cx = size / 2;
    const cy = size / 2;
    const radius = 72;
    const strokeWidth = 28;
    const circumference = 2 * Math.PI * radius;

    const svg = createSvg(size, size);
    let offset = 0;

    entries.forEach((entry) => {
      const frac = entry.count / total;
      const dash = frac * circumference;
      const circle = el("circle", {
        cx,
        cy,
        r: radius,
        fill: "none",
        stroke: entry.color,
        "stroke-width": strokeWidth,
        "stroke-dasharray": `${dash} ${circumference - dash}`,
        "stroke-dashoffset": -offset,
        transform: `rotate(-90 ${cx} ${cy})`,
      });
      attachTooltip(circle, `${entry.label}: ${entry.count} (${Math.round(frac * 100)}%)`);
      svg.appendChild(circle);
      offset += dash;

      const row = document.createElement("div");
      row.className = "legend-item";
      const left = document.createElement("div");
      left.className = "legend-left";
      const swatch = document.createElement("span");
      swatch.className = "legend-swatch";
      swatch.style.background = entry.color;
      const nameSpan = document.createElement("span");
      nameSpan.textContent = entry.label;
      left.append(swatch, nameSpan);

      const valStrong = document.createElement("strong");
      valStrong.textContent = String(entry.count);
      row.append(left, valStrong);
      legendContainer.appendChild(row);
    });

    svg.appendChild(
      el(
        "text",
        {
          x: cx,
          y: cy - 2,
          "text-anchor": "middle",
          fill: "currentColor",
          "font-size": 22,
          "font-weight": 700,
        },
        total
      )
    );
    svg.appendChild(
      el(
        "text",
        {
          x: cx,
          y: cy + 16,
          "text-anchor": "middle",
          fill: "currentColor",
          "font-size": 11,
          opacity: 0.65,
        },
        "Students"
      )
    );

    container.appendChild(svg);
  }

  function renderLineChart(container, labels, seriesList, yMin = 30, yMax = 100) {
    container.replaceChildren();
    if (!labels || labels.length === 0) {
      container.textContent = "No trend data available.";
      return;
    }

    const w = 520;
    const h = 230;
    const pad = { top: 24, right: 24, bottom: 38, left: 40 };
    const plotW = w - pad.left - pad.right;
    const plotH = h - pad.top - pad.bottom;

    const svg = createSvg(w, h);

    for (let i = 0; i <= 4; i++) {
      const val = yMin + ((yMax - yMin) * i) / 4;
      const y = pad.top + plotH - (i / 4) * plotH;
      svg.appendChild(
        el("line", {
          x1: pad.left,
          x2: w - pad.right,
          y1: y,
          y2: y,
          stroke: "rgba(148,163,184,0.22)",
          "stroke-dasharray": "3 4",
        })
      );
      svg.appendChild(
        el(
          "text",
          {
            x: pad.left - 8,
            y: y + 4,
            "text-anchor": "end",
            fill: "currentColor",
            "font-size": 10,
            opacity: 0.65,
          },
          Math.round(val)
        )
      );
    }

    const getX = (idx) =>
      labels.length === 1
        ? pad.left + plotW / 2
        : pad.left + (idx / (labels.length - 1)) * plotW;
    const getY = (v) =>
      pad.top + plotH - ((Math.max(yMin, Math.min(yMax, v)) - yMin) / (yMax - yMin)) * plotH;

    labels.forEach((lbl, idx) => {
      svg.appendChild(
        el(
          "text",
          {
            x: getX(idx),
            y: h - 12,
            "text-anchor": "middle",
            fill: "currentColor",
            "font-size": 10.5,
            opacity: 0.78,
          },
          lbl
        )
      );
    });

    seriesList.forEach((series) => {
      const pts = series.values.map((v, i) => `${getX(i)},${getY(v)}`).join(" ");
      svg.appendChild(
        el("polyline", {
          points: pts,
          fill: "none",
          stroke: series.color,
          "stroke-width": 2.6,
          "stroke-linecap": "round",
          "stroke-linejoin": "round",
        })
      );

      series.values.forEach((v, i) => {
        const dot = el("circle", {
          cx: getX(i),
          cy: getY(v),
          r: 4.5,
          fill: series.color,
          stroke: "#0f172a",
          "stroke-width": 1.5,
        });
        attachTooltip(dot, `${series.name} (${labels[i]}): ${Number(v).toFixed(1)}`);
        svg.appendChild(dot);
      });
    });

    let lx = pad.left;
    seriesList.forEach((s) => {
      svg.appendChild(el("rect", { x: lx, y: 4, width: 10, height: 10, rx: 3, fill: s.color }));
      svg.appendChild(
        el(
          "text",
          { x: lx + 14, y: 13, fill: "currentColor", "font-size": 11, opacity: 0.85 },
          s.name
        )
      );
      lx += 130;
    });

    container.appendChild(svg);
  }

  function renderDivergingBarChart(container, explanations) {
    container.replaceChildren();
    if (!explanations || explanations.length === 0) return;

    const w = 460;
    const rowH = 34;
    const h = explanations.length * rowH + 34;
    const padLeft = 158;
    const padRight = 24;
    const plotW = w - padLeft - padRight;
    const zeroX = padLeft + plotW / 2;

    const maxAbs = Math.max(
      10,
      ...explanations.map((e) => Math.abs(Number(e.risk_impact_score)))
    );

    const svg = createSvg(w, h);
    svg.appendChild(
      el("line", {
        x1: zeroX,
        x2: zeroX,
        y1: 8,
        y2: h - 22,
        stroke: "rgba(148,163,184,0.45)",
        "stroke-width": 1.2,
      })
    );

    explanations.forEach((item, idx) => {
      const score = Number(item.risk_impact_score);
      const y = idx * rowH + 14;
      const barW = (Math.abs(score) / maxAbs) * (plotW / 2 - 8);
      const x = score >= 0 ? zeroX : zeroX - barW;
      const color = score >= 0 ? "#ef4444" : "#10b981";

      svg.appendChild(
        el(
          "text",
          {
            x: padLeft - 10,
            y: y + 14,
            "text-anchor": "end",
            fill: "currentColor",
            "font-size": 11,
            opacity: 0.88,
          },
          item.display_name
        )
      );

      const bar = el("rect", {
        x,
        y: y + 2,
        width: Math.max(3, barW),
        height: 18,
        rx: 4,
        fill: color,
      });
      attachTooltip(bar, `${item.display_name}: ${item.summary}`);
      svg.appendChild(bar);
    });

    svg.appendChild(
      el(
        "text",
        { x: zeroX - 8, y: h - 5, "text-anchor": "end", fill: "#10b981", "font-size": 10 },
        "← Reduces Risk"
      )
    );
    svg.appendChild(
      el(
        "text",
        { x: zeroX + 8, y: h - 5, "text-anchor": "start", fill: "#ef4444", "font-size": 10 },
        "Increases Risk →"
      )
    );

    container.appendChild(svg);
  }

  function renderHorizontalBarChart(container, items) {
    container.replaceChildren();
    if (!items || items.length === 0) return;

    const w = 480;
    const rowH = 34;
    const h = items.length * rowH + 20;
    const padLeft = 165;
    const padRight = 52;
    const plotW = w - padLeft - padRight;
    const maxVal = Math.max(10, ...items.map((i) => Number(i.value)));

    const svg = createSvg(w, h);
    items.forEach((item, idx) => {
      const y = idx * rowH + 12;
      const barW = (Number(item.value) / maxVal) * plotW;

      svg.appendChild(
        el(
          "text",
          {
            x: padLeft - 10,
            y: y + 14,
            "text-anchor": "end",
            fill: "currentColor",
            "font-size": 11,
            opacity: 0.88,
          },
          item.label
        )
      );

      const bar = el("rect", {
        x: padLeft,
        y: y + 2,
        width: Math.max(4, barW),
        height: 18,
        rx: 5,
        fill: "#38bdf8",
      });
      attachTooltip(bar, `${item.label}: ${item.value}% importance`);
      svg.appendChild(bar);

      svg.appendChild(
        el(
          "text",
          {
            x: padLeft + barW + 8,
            y: y + 15,
            fill: "currentColor",
            "font-size": 11,
            "font-weight": 600,
          },
          `${item.value}%`
        )
      );
    });

    container.appendChild(svg);
  }

  function renderScatterChart(container, points) {
    container.replaceChildren();
    if (!points || points.length === 0) return;

    const w = 520;
    const h = 270;
    const pad = { top: 24, right: 20, bottom: 40, left: 46 };
    const plotW = w - pad.left - pad.right;
    const plotH = h - pad.top - pad.bottom;

    const svg = createSvg(w, h);
    const colors = { Low: "#3b82f6", Medium: "#10b981", High: "#ef4444" };

    for (const t of [20, 40, 60, 80, 100]) {
      const y = pad.top + plotH - (t / 100) * plotH;
      svg.appendChild(
        el("line", {
          x1: pad.left,
          x2: w - pad.right,
          y1: y,
          y2: y,
          stroke: "rgba(148,163,184,0.2)",
          "stroke-dasharray": "3 4",
        })
      );
      svg.appendChild(
        el(
          "text",
          { x: pad.left - 8, y: y + 4, "text-anchor": "end", fill: "currentColor", "font-size": 10, opacity: 0.65 },
          t
        )
      );
    }

    svg.appendChild(
      el(
        "text",
        { x: pad.left + plotW / 2, y: h - 8, "text-anchor": "middle", fill: "currentColor", "font-size": 11, opacity: 0.75 },
        "Attendance (%)"
      )
    );

    const attX = pad.left + (65 / 100) * plotW;
    svg.appendChild(
      el("line", {
        x1: attX,
        x2: attX,
        y1: pad.top,
        y2: pad.top + plotH,
        stroke: "rgba(239,68,68,0.45)",
        "stroke-dasharray": "4 4",
      })
    );

    points.forEach((p) => {
      const cx = pad.left + (Math.max(0, Math.min(100, p.attendance)) / 100) * plotW;
      const cy = pad.top + plotH - (Math.max(0, Math.min(100, p.midterm_marks)) / 100) * plotH;
      const dot = el("circle", {
        cx,
        cy,
        r: 4.2,
        fill: colors[p.predicted_risk] || "#94a3b8",
        opacity: 0.85,
      });
      attachTooltip(
        dot,
        `${p.student_id} (${p.subject}) | Attend: ${p.attendance}% | Midterm: ${p.midterm_marks} | Risk: ${p.predicted_risk}`
      );
      svg.appendChild(dot);
    });

    container.appendChild(svg);
  }

  global.EduCharts = {
    renderBarChart,
    renderDonutChart,
    renderLineChart,
    renderDivergingBarChart,
    renderHorizontalBarChart,
    renderScatterChart,
  };
})(window);
