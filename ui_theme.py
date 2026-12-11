"""Design tokens, CSS injection, and reusable UI components for the Midnight Navy & Emerald/Teal theme."""

import html
import streamlit as st

PALETTE = {
    "bg": "#0B1220",
    "surface": "#131C2E",
    "surface_alt": "#182338",
    "border": "#1E293B",
    "border_strong": "#334155",
    "primary": "#10B981",
    "cyan": "#06B6D4",
    "amber": "#F59E0B",
    "rose": "#F43F5E",
    "text": "#F1F5F9",
    "muted": "#94A3B8",
}

_CUSTOM_CSS = """
<style>
    /* Hide default Streamlit deploy button and main menu chrome */
    #MainMenu {visibility: hidden;}
    header [data-testid="stToolbar"] {visibility: hidden;}
    footer {visibility: hidden;}

    /* App background and typography */
    .stApp {
        background: radial-gradient(circle at 12% 0%, #111D35 0%, #0B1220 55%);
        color: #F1F5F9;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1360px;
    }

    /* Header banner */
    .brand-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 1rem 1.35rem;
        margin-bottom: 1.25rem;
        background: linear-gradient(135deg, #131C2E 0%, #0F172A 100%);
        border: 1px solid #1E293B;
        border-radius: 14px;
        box-shadow: 0 10px 30px rgba(2, 6, 23, 0.45);
    }

    .brand-title-wrap {
        display: flex;
        align-items: center;
        gap: 0.85rem;
    }

    .brand-mark {
        width: 40px;
        height: 40px;
        border-radius: 10px;
        background: linear-gradient(135deg, #10B981 0%, #06B6D4 100%);
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        font-size: 1.05rem;
        color: #06121E;
        letter-spacing: -0.03em;
    }

    .brand-title {
        font-size: 1.35rem;
        font-weight: 700;
        color: #F8FAFC;
        margin: 0;
        line-height: 1.2;
    }

    .brand-subtitle {
        font-size: 0.82rem;
        color: #94A3B8;
        margin: 0.1rem 0 0 0;
    }

    /* Status pills */
    .status-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        padding: 0.35rem 0.78rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.03em;
        text-transform: uppercase;
        border: 1px solid transparent;
    }

    .status-dot {
        width: 8px;
        height: 8px;
        border-radius: 50%;
    }

    .pill-live {
        background: rgba(16, 185, 129, 0.14);
        color: #34D399;
        border-color: rgba(16, 185, 129, 0.35);
    }
    .pill-live .status-dot {
        background: #10B981;
        box-shadow: 0 0 8px #10B981;
    }

    .pill-idle {
        background: rgba(148, 163, 184, 0.12);
        color: #CBD5E1;
        border-color: rgba(148, 163, 184, 0.25);
    }
    .pill-idle .status-dot { background: #94A3B8; }

    .pill-warn {
        background: rgba(245, 158, 11, 0.14);
        color: #FBBF24;
        border-color: rgba(245, 158, 11, 0.35);
    }
    .pill-warn .status-dot { background: #F59E0B; }

    /* Cards */
    .pro-card {
        background: #131C2E;
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        margin-bottom: 0.85rem;
    }

    .card-label {
        font-size: 0.74rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #94A3B8;
        margin-bottom: 0.35rem;
    }

    .card-value {
        font-size: 1.65rem;
        font-weight: 700;
        color: #F8FAFC;
        line-height: 1.15;
    }

    .card-sub {
        font-size: 0.8rem;
        color: #94A3B8;
        margin-top: 0.25rem;
    }

    /* Rep Grid */
    .rep-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 0.65rem;
        margin-bottom: 0.85rem;
    }

    .rep-tile {
        background: #131C2E;
        border: 1px solid #1E293B;
        border-radius: 12px;
        padding: 0.85rem 0.75rem;
        text-align: center;
    }

    .rep-tile.active {
        border-color: #10B981;
        background: linear-gradient(180deg, rgba(16, 185, 129, 0.12) 0%, #131C2E 100%);
    }

    .rep-name {
        font-size: 0.74rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #94A3B8;
        font-weight: 600;
    }

    .rep-count {
        font-size: 1.85rem;
        font-weight: 800;
        color: #F8FAFC;
        margin-top: 0.2rem;
    }

    /* Form cue banner */
    .cue-banner {
        border-radius: 10px;
        padding: 0.75rem 1rem;
        font-size: 0.9rem;
        font-weight: 600;
        border: 1px solid;
        margin-bottom: 0.85rem;
    }

    .cue-good {
        background: rgba(16, 185, 129, 0.12);
        border-color: rgba(16, 185, 129, 0.35);
        color: #34D399;
    }

    .cue-adjust {
        background: rgba(245, 158, 11, 0.13);
        border-color: rgba(245, 158, 11, 0.4);
        color: #FBBF24;
    }

    .cue-neutral {
        background: rgba(6, 182, 212, 0.10);
        border-color: rgba(6, 182, 212, 0.3);
        color: #22D3EE;
    }

    /* Tabs styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
        border-bottom: 1px solid #1E293B;
        padding-bottom: 0.25rem;
    }

    .stTabs [data-baseweb="tab"] {
        background-color: transparent;
        border-radius: 8px;
        padding: 0.5rem 1rem;
        color: #94A3B8;
        font-weight: 600;
    }

    .stTabs [aria-selected="true"] {
        background-color: rgba(16, 185, 129, 0.14) !important;
        color: #34D399 !important;
        border-bottom: 2px solid #10B981 !important;
    }

    /* Buttons */
    .stButton > button {
        border-radius: 10px;
        font-weight: 600;
        border: 1px solid #334155;
        transition: all 0.15s ease;
    }

    .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #10B981 0%, #059669 100%);
        color: #05131E;
        border: none;
    }

    /* Video placeholder */
    .video-placeholder {
        background: linear-gradient(145deg, #111A2C 0%, #0D1525 100%);
        border: 1px dashed #334155;
        border-radius: 14px;
        padding: 4.5rem 2rem;
        text-align: center;
        color: #94A3B8;
    }

    .video-placeholder h3 {
        color: #E2E8F0;
        margin-bottom: 0.4rem;
        font-size: 1.15rem;
    }
</style>
"""


def inject_theme() -> None:
    """Inject custom CSS for the Midnight Navy & Emerald/Teal theme."""
    st.markdown(_CUSTOM_CSS, unsafe_allow_html=True)


def render_header(is_running: bool, status_text: str) -> None:
    """Render the top application header with live status pill."""
    pill_class = "pill-live" if is_running else "pill-idle"
    safe_status = html.escape(status_text)
    st.markdown(
        f"""
        <div class="brand-header">
            <div class="brand-title-wrap">
                <div class="brand-mark">GA</div>
                <div>
                    <p class="brand-title">Gym Analyse</p>
                    <p class="brand-subtitle">Real-time Pose Classification, Rep Counting &amp; Form Telemetry</p>
                </div>
            </div>
            <span class="status-pill {pill_class}">
                <span class="status-dot"></span>
                {safe_status}
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, subtext: str = "") -> None:
    """Render a styled KPI metric card."""
    safe_label = html.escape(label)
    safe_value = html.escape(value)
    safe_sub = html.escape(subtext)
    sub_html = f'<div class="card-sub">{safe_sub}</div>' if safe_sub else ""
    st.markdown(
        f"""
        <div class="pro-card">
            <div class="card-label">{safe_label}</div>
            <div class="card-value">{safe_value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_rep_grid(reps: dict[str, int], active_exercise: str) -> None:
    """Render the 3-column live repetition counter grid."""
    tiles = []
    for key, title in (("squat", "Squats"), ("pushup", "Pushups"), ("pullup", "Pullups")):
        active_cls = "active" if active_exercise == key else ""
        count = int(reps.get(key, 0))
        tiles.append(
            f'<div class="rep-tile {active_cls}">'
            f'<div class="rep-name">{title}</div>'
            f'<div class="rep-count">{count}</div>'
            f"</div>"
        )
    st.markdown(f'<div class="rep-grid">{"".join(tiles)}</div>', unsafe_allow_html=True)


def render_form_cue(feedback: str, quality: str) -> None:
    """Render the real-time form coaching banner."""
    if quality == "bad":
        cls = "cue-adjust"
        prefix = "Form Cue"
    elif quality == "good" and feedback:
        cls = "cue-good"
        prefix = "Form Check"
    else:
        cls = "cue-neutral"
        prefix = "Status"

    safe_msg = html.escape(feedback or "Ready — position yourself in frame")
    st.markdown(
        f'<div class="cue-banner {cls}"><strong>{prefix}:</strong> {safe_msg}</div>',
        unsafe_allow_html=True,
    )

