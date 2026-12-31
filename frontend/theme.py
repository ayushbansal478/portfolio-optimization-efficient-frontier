"""Shared visual theme for the Streamlit UI.

`inject_theme()` drops a single CSS block into a page. It is called right
after `st.set_page_config()` in app.py and both pages, so the whole product
(portal landing, customer app, admin dashboard) shares one look: Inter for
text, Space Grotesk for headings, a soft gradient canvas, card-style metrics
and pill buttons.

Only presentation lives here — no business logic.
"""

from __future__ import annotations

import streamlit as st

# Brand palette — also used by frontend/charts.py so HTML and Plotly agree.
ACCENT = "#5A67D8"          # primary indigo
ACCENT_2 = "#9F7AEA"        # violet end of the gradient
POSITIVE = "#00A77E"        # gains / good deltas
NEGATIVE = "#E5484D"        # losses / bad deltas
INK = "#0F172A"             # near-black text
MUTED = "#5B6472"           # secondary text
CANVAS = "#F6F7FB"          # page background

CHART_PALETTE = [
    "#5A67D8", "#00A77E", "#F2A93B", "#E17055",
    "#9F7AEA", "#3E9BD8", "#E5484D", "#2AB7A9",
]

_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Space+Grotesk:wght@500;600;700&display=swap');

/* ---- Canvas ---------------------------------------------------------- */
.stApp {
    background:
        radial-gradient(900px 480px at 8% -8%, rgba(90, 103, 216, 0.10), transparent 60%),
        radial-gradient(760px 420px at 100% 0%, rgba(159, 122, 234, 0.10), transparent 55%),
        radial-gradient(680px 420px at 50% 110%, rgba(0, 167, 126, 0.07), transparent 60%),
        #F6F7FB;
    color: #0F172A;
    font-family: 'Inter', -apple-system, 'Segoe UI', sans-serif;
}
html, body, p, span, li, label, input, textarea { font-family: 'Inter', sans-serif; }
h1, h2, h3 { font-family: 'Space Grotesk', 'Inter', sans-serif; letter-spacing: -0.02em; }
#MainMenu, footer { visibility: hidden; }
section[data-testid="stSidebar"] { background: #FFFFFF; border-right: 1px solid #E8EAF1; }

/* ---- Typography accents ---------------------------------------------- */
.hero-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 2.6rem; font-weight: 700; line-height: 1.12;
    letter-spacing: -0.02em; margin: 0 0 8px 0; color: #0F172A;
}
.hero-title .grad {
    background: linear-gradient(120deg, #5A67D8 10%, #9F7AEA 55%, #00A77E 100%);
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent;
}
.hero-sub { font-size: 1.05rem; color: #5B6472; margin: 0; line-height: 1.55; }
.page-banner h1 {
    font-size: 1.9rem; font-weight: 700; margin: 0;
}
.page-banner p { color: #5B6472; margin: 4px 0 0 0; font-size: 0.98rem; }

/* ---- Hero / feature cards -------------------------------------------- */
.hero-card {
    background: linear-gradient(150deg, rgba(90,103,216,0.10), rgba(255,255,255,0.85) 45%, rgba(0,167,126,0.08));
    border: 1px solid #E8EAF1; border-radius: 24px;
    padding: 42px 44px 36px 44px; margin-bottom: 22px;
    box-shadow: 0 22px 60px rgba(31, 41, 55, 0.10);
    text-align: center;
}
.feature-card {
    background: #FFFFFF; border: 1px solid #E8EAF1; border-radius: 18px;
    padding: 22px 20px; height: 100%;
    box-shadow: 0 8px 26px rgba(31, 41, 55, 0.06);
    transition: transform 0.18s ease, box-shadow 0.18s ease;
}
.feature-card:hover { transform: translateY(-3px); box-shadow: 0 14px 36px rgba(90,103,216,0.16); }
.feature-card .fc-icon {
    width: 46px; height: 46px; border-radius: 13px; display: flex; align-items: center;
    justify-content: center; font-size: 22px; margin-bottom: 12px;
    background: linear-gradient(135deg, rgba(90,103,216,0.14), rgba(159,122,234,0.14));
}
.feature-card .fc-title { font-family: 'Space Grotesk', sans-serif; font-weight: 700; font-size: 1.05rem; color: #0F172A; }
.feature-card .fc-body { font-size: 0.9rem; color: #5B6472; line-height: 1.5; margin-top: 6px; }

/* ---- Section headers -------------------------------------------------- */
.section-head { display: flex; align-items: center; gap: 12px; margin: 6px 0 4px 0; }
.section-head .sh-icon {
    font-size: 20px; width: 44px; height: 44px; flex: 0 0 44px; border-radius: 12px;
    display: flex; align-items: center; justify-content: center;
    background: linear-gradient(135deg, rgba(90,103,216,0.14), rgba(159,122,234,0.14));
    box-shadow: inset 0 0 0 1px rgba(90,103,216,0.18);
}
.section-head .sh-title { font-family: 'Space Grotesk', sans-serif; font-size: 1.28rem; font-weight: 700; color: #0F172A; }
.section-head .sh-sub { font-size: 0.88rem; color: #5B6472; margin-top: 1px; }
.section-rule { height: 3px; border: 0; border-radius: 2px;
    background: linear-gradient(90deg, #5A67D8, #9F7AEA 45%, transparent);
    margin: 2px 0 16px 0; }

/* ---- Buttons ----------------------------------------------------------- */
div.stButton > button {
    border-radius: 12px; font-weight: 600; border: 1px solid #DDE0EC;
    background: #FFFFFF; color: #0F172A;
    box-shadow: 0 4px 14px rgba(31, 41, 55, 0.06);
    transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
}
div.stButton > button:hover { transform: translateY(-1px); border-color: #B9BEE8; }
div.stButton > button[kind="primary"], div.stButton > button[data-testid="stFormSubmitButton"] {
    background: linear-gradient(120deg, #5A67D8, #9F7AEA);
    border: none; color: #FFFFFF;
    box-shadow: 0 10px 26px rgba(90, 103, 216, 0.35);
}

/* ---- Metric cards ------------------------------------------------------ */
div[data-testid="stMetric"] {
    background: #FFFFFF; border: 1px solid #E8EAF1; border-radius: 16px;
    padding: 16px 18px 12px 18px;
    box-shadow: 0 8px 24px rgba(31, 41, 55, 0.05);
}
div[data-testid="stMetric"] label {
    text-transform: uppercase; letter-spacing: 0.08em;
    font-size: 0.68rem !important; color: #5B6472 !important; font-weight: 600;
}
div[data-testid="stMetric"] div[class*="value"] { color: #0F172A; font-weight: 800; }
div[data-testid="stMetric"] div[data-testid="stMetricDelta"] span:first-child { font-weight: 600; }

/* ---- Tabs ---------------------------------------------------------------- */
.stTabs button { border-radius: 12px 12px 0 0; font-weight: 600; color: #5B6472; padding: 8px 18px; }
.stTabs button:hover { color: #5A67D8 !important; background: rgba(90,103,216,0.05); }
.stTabs div[role="tablist"] { gap: 6px; border-bottom: 2px solid #E8EAF1; }
.stTabs button[data-baseweb="tab"] div { color: inherit; }
.stTabs button[aria-selected="true"] { color: #5A67D8 !important; }
.stTabs button[aria-selected="true"] div { color: #5A67D8 !important; font-weight: 700; }
.stTabs div[data-baseweb="tab-highlight"] { background: linear-gradient(90deg, #5A67D8, #9F7AEA); height: 3px; }

/* ---- Inputs, expanders, dataframes --------------------------------------- */
div[data-testid="stExpander"] {
    background: #FFFFFF; border: 1px solid #E8EAF1 !important; border-radius: 16px;
}
section[data-testid="stFileUploader"], .stTabs div[data-testid="stDataFrame"] {
    border-radius: 14px;
}
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(255,255,255,0.75); border: 1px solid #E8EAF1; border-radius: 20px;
    box-shadow: 0 10px 34px rgba(31, 41, 55, 0.06);
}

/* Small polish: success/error/warning/info chips get rounded corners. */
div[data-testid="stAlertContainer"], div[data-testid="stAlert"] { border-radius: 14px; }

/* ---- Readability improvements ----------------------------------------- */
/* Captions: bump contrast from Streamlit's default ~#A0A0A0 to a legible muted ink */
div[data-testid="stCaptionContainer"] p,
small, .st-emotion-cache-* small { color: #4A5568 !important; font-size: 0.84rem !important; }

/* Text-area placeholder: ensure readable contrast */
textarea::placeholder { color: #718096 !important; opacity: 1; }

/* Hide Streamlit page nav everywhere (moved here from each page). */
[data-testid='stSidebarNav'] { display: none; }
</style>
"""


def inject_theme() -> None:
    """Inject the shared CSS. Call once per page, right after set_page_config."""
    st.markdown(_CSS, unsafe_allow_html=True)


def hero(title_parts: list[str], subtitle: str) -> None:
    """Render the landing hero card.

    title_parts alternates plain / gradient spans: e.g. ["Diagnose. ", "Restructure.", " Grow."]
    """
    html = "".join(
        f'<span class="grad">{part}</span>' if i % 2 else part
        for i, part in enumerate(title_parts)
    )
    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-title">{html}</div>
            <p class="hero-sub">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def feature_card(icon: str, title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="feature-card">
            <div class="fc-icon">{icon}</div>
            <div class="fc-title">{title}</div>
            <div class="fc-body">{body}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def page_banner(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="page-banner">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_header(icon: str, title: str, subtitle: str = "") -> None:
    sub = f'<div class="sh-sub">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="section-head">
            <div class="sh-icon">{icon}</div>
            <div>
                <div class="sh-title">{title}</div>
                {sub}
            </div>
        </div>
        <hr class="section-rule">
        """,
        unsafe_allow_html=True,
    )


def chart_layout(fig):
    """Apply the shared Plotly look: white template, Inter font, tight margins."""
    fig.update_layout(
        template="plotly_white",
        font=dict(family="Inter, sans-serif", color="#0F172A", size=13),
        title=dict(font=dict(family="Space Grotesk, Inter, sans-serif", size=17, color="#0F172A")),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(font=dict(family="Inter, sans-serif")),
        margin=dict(t=52, b=28, l=40, r=20),
    )
    fig.update_xaxes(gridcolor="#EEF0F6", zerolinecolor="#EEF0F6", tickfont=dict(size=12, color="#0F172A"))
    fig.update_yaxes(gridcolor="#EEF0F6", zerolinecolor="#EEF0F6", tickfont=dict(size=12, color="#0F172A"))
    return fig
