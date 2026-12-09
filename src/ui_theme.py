"""Shared UI styling and Matplotlib/Seaborn chart helpers for Streamlit pages."""

from __future__ import annotations

import matplotlib.pyplot as plt
import streamlit as st


RISK_COLORS = {
    "Low": "#2563EB",
    "Medium": "#10B981",
    "High": "#F59E0B",
}

RISK_BADGE_STYLES = {
    "Low": ("rgba(37, 99, 235, 0.16)", "#60A5FA"),
    "Medium": ("rgba(16, 185, 129, 0.16)", "#34D399"),
    "High": ("rgba(239, 68, 68, 0.18)", "#F87171"),
}


def apply_custom_css() -> None:
    """Inject clean card and badge styling."""
    st.markdown(
        """
        <style>
        .kpi-card {
            background: rgba(255, 255, 255, 0.04);
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 14px;
            padding: 16px 18px;
            margin-bottom: 10px;
        }
        .kpi-label {
            font-size: 0.85rem;
            color: #94A3B8;
            margin-bottom: 6px;
        }
        .kpi-value {
            font-size: 2rem;
            font-weight: 700;
            line-height: 1.15;
        }
        .kpi-value-danger {
            color: #EF4444;
        }
        .risk-badge {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.82rem;
            font-weight: 600;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, danger: bool = False) -> None:
    """Render a styled KPI card."""
    cls = "kpi-value kpi-value-danger" if danger else "kpi-value"
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="{cls}">{value}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_risk_badge(risk_level: str) -> str:
    """Return HTML badge for a risk category."""
    bg, fg = RISK_BADGE_STYLES.get(risk_level, ("rgba(148,163,184,0.16)", "#CBD5E1"))
    return (
        f'<span class="risk-badge" style="background:{bg};color:{fg};">'
        f"{risk_level} risk</span>"
    )


def style_matplotlib_figure(fig: plt.Figure, ax: plt.Axes) -> None:
    """Apply transparent background and readable dark/light-compatible styling."""
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")
    ax.tick_params(colors="#94A3B8", labelsize=9.5)
    ax.xaxis.label.set_color("#CBD5E1")
    ax.yaxis.label.set_color("#CBD5E1")
    ax.title.set_color("#E2E8F0")
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color((0.58, 0.64, 0.72, 0.3))
