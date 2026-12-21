"""
Web App Streamlit - Calcolatore Automatico Fantacalcio 2026/2027
Supporta:
  1. Caricamento diretto del PDF delle formazioni da fmsReVo (tutte le partite, senza API key)
  2. Caricamento da screenshot (con Gemini API Key)
  3. Diretta Giornata live con distinzione automatica tra squadre gia' scese in campo e da giocare
  4. Interfaccia grafica Stile Gazzetta / Fantacalcio ottimizzata per mobile e desktop
Avvio: python -m streamlit run app.py
"""
from datetime import datetime
import html
import io
import os
import re
import pandas as pd
import streamlit as st
from rules import PlayerPerformance, TeamLineup, calculate_match
from scraper import (
    FANTAPIU3_URL,
    fetch_fantapiu3_votes,
    match_player_vote,
    parse_fantapiu3_csv,
    parse_fantapiu3_html,
    parse_pasted_text,
)

try:
    from screenshot_parser import parse_lineup_screenshot
except Exception:
    parse_lineup_screenshot = None

st.set_page_config(
    page_title="Fantacalcio Live 2026/2027",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="auto",
)

# ==============================================================================
# STILE GAZZETTA / FANTACALCIO (CSS PERSONALIZZATO)
# ==============================================================================
CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

:root {
    --gz-pink: #E91E63;
    --gz-pink-soft: #FCE4EC;
    --fc-navy: #0F2342;
    --fc-green: #00A651;
    --fc-green-soft: #E8F8EF;
    --fc-red: #D32F2F;
    --fc-red-soft: #FFEBEE;
    --fc-bg: #FCEAF0;
    --fc-card: #FFFFFF;
    --fc-border: #E2E8F0;
    --fc-muted: #64748B;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* Sfondo generale Rosa Gazzetta chiarissimo */
.stApp {
    background-color: var(--fc-bg);
}
header[data-testid="stHeader"] {
    background-color: rgba(252, 234, 240, 0.92) !important;
}

/* Riduce padding superiore per mobile e desktop */
.block-container {
    padding-top: 4.2rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1180px;
}

/* Sidebar Blu Notte scuro (Stile Gazzetta Vera) */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0F2342 0%, #162E54 100%) !important;
    border-right: 3px solid var(--gz-pink) !important;
}
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3,
section[data-testid="stSidebar"] h4,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stMarkdown,
section[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {
    color: #F8FAFC !important;
}
section[data-testid="stSidebar"] small,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
    color: #CBD5E1 !important;
}
section[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.16) !important;
}
/* Tabs dentro la sidebar scura */
section[data-testid="stSidebar"] .stTabs [data-baseweb="tab-list"] {
    background-color: #172F57 !important;
    border: 1px solid rgba(255, 255, 255, 0.14) !important;
    padding: 4px !important;
}
section[data-testid="stSidebar"] .stTabs [data-baseweb="tab"] {
    color: #CBD5E1 !important;
    font-size: 0.80rem !important;
    padding: 6px 10px !important;
}
section[data-testid="stSidebar"] .stTabs [aria-selected="true"] {
    background-color: var(--gz-pink) !important;
    color: #FFFFFF !important;
}
/* Campi input, textarea e selectbox nella sidebar (sfondo bianco e testo blu notte ben leggibile) */
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea {
    background-color: #FFFFFF !important;
    color: #0F2342 !important;
    border-radius: 8px !important;
}
section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    color: #0F2342 !important;
    border-radius: 8px !important;
}
section[data-testid="stSidebar"] div[data-baseweb="select"] span,
section[data-testid="stSidebar"] div[data-baseweb="select"] div {
    color: #0F2342 !important;
}
/* File uploader dentro la sidebar scura */
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {
    background-color: #18315A !important;
    border: 1px dashed #F48FB1 !important;
    border-radius: 10px !important;
    color: #F8FAFC !important;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] small,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] span,
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] div {
    color: #E2E8F0 !important;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {
    background-color: var(--gz-pink) !important;
    color: #FFFFFF !important;
    border: none !important;
    font-weight: 700 !important;
}
/* Pulsanti nella sidebar */
section[data-testid="stSidebar"] div.stButton > button {
    background-color: var(--gz-pink) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 8px !important;
    font-weight: 700 !important;
}
section[data-testid="stSidebar"] div.stButton > button:hover {
    background-color: #C2185B !important;
}

/* Banner intestazione stile Gazzetta/Fantacalcio */
.fc-header {
    background: linear-gradient(135deg, #0F2342 0%, #1B3B6F 100%);
    border-top: 5px solid var(--gz-pink);
    border-radius: 14px;
    padding: 18px 22px;
    color: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 18px;
    box-shadow: 0 6px 18px rgba(15, 35, 66, 0.14);
}
.fc-header-left {
    display: flex;
    align-items: center;
    gap: 12px;
}
.fc-header-title {
    font-size: 1.45rem;
    font-weight: 900;
    letter-spacing: -0.02em;
    line-height: 1.15;
    margin: 0;
    color: #FFFFFF;
}
.fc-header-sub {
    font-size: 0.82rem;
    color: #CBD5E1;
    font-weight: 500;
    margin-top: 2px;
}
.fc-live-pill {
    background-color: var(--gz-pink);
    color: #FFFFFF;
    font-size: 0.72rem;
    font-weight: 800;
    letter-spacing: 0.08em;
    padding: 5px 11px;
    border-radius: 999px;
    text-transform: uppercase;
    box-shadow: 0 2px 8px rgba(233, 30, 99, 0.35);
}

/* Tabs in stile sportivo */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background-color: #FFFFFF;
    padding: 6px;
    border-radius: 12px;
    border: 1px solid var(--fc-border);
    margin-bottom: 14px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px;
    padding: 8px 18px;
    font-weight: 700;
    color: var(--fc-navy);
    background-color: transparent;
}
.stTabs [aria-selected="true"] {
    background-color: var(--gz-pink-soft) !important;
    color: var(--gz-pink) !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    display: none;
}

/* Pulsanti primari in verde Fantacalcio */
div.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #00A651 0%, #008A43 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    padding: 0.55rem 1.1rem !important;
    box-shadow: 0 4px 12px rgba(0, 166, 81, 0.25) !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease !important;
}
div.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 6px 16px rgba(0, 166, 81, 0.32) !important;
}

/* Info bar aggiornamento live */
.fc-status-bar {
    background-color: #FFFFFF;
    border: 1px solid var(--fc-border);
    border-left: 4px solid var(--gz-pink);
    border-radius: 10px;
    padding: 9px 14px;
    font-size: 0.84rem;
    color: #334155;
    margin: 8px 0 14px 0;
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
    align-items: center;
}

/* Card Partita stile Tabellone TV */
.fc-match-card {
    background-color: var(--fc-card);
    border: 1px solid var(--fc-border);
    border-top: 3px solid var(--fc-navy);
    border-radius: 14px;
    padding: 16px 18px 14px 18px;
    margin-bottom: 8px;
    box-shadow: 0 3px 10px rgba(15, 35, 66, 0.05);
    overflow: hidden;
}
.fc-match-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
    align-items: center;
    gap: 12px;
}
.fc-team-home {
    display: flex;
    align-items: center;
    justify-content: flex-start;
    gap: 12px;
    text-align: left;
}
.fc-team-away {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 12px;
    text-align: right;
}
.fc-team-info {
    display: flex;
    flex-direction: column;
}
.fc-team-home .fc-team-info {
    align-items: flex-start;
}
.fc-team-away .fc-team-info {
    align-items: flex-end;
}
.fc-team-logo {
    width: 56px;
    height: 56px;
    object-fit: contain;
    flex-shrink: 0;
    filter: drop-shadow(0 2px 4px rgba(15, 35, 66, 0.14));
}
.fc-team-name {
    font-size: 1.32rem;
    font-weight: 900;
    color: var(--fc-navy);
    line-height: 1.18;
}
.fc-team-pts {
    display: inline-block;
    margin-top: 6px;
    font-size: 0.92rem;
    font-weight: 700;
    color: #334155;
    background: #F1F5F9;
    padding: 3px 10px;
    border-radius: 999px;
    white-space: nowrap;
}
.fc-score-box {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
}
.fc-score-pill {
    background: linear-gradient(135deg, #0F2342 0%, #1E3A6D 100%);
    color: #FFFFFF;
    font-size: 1.85rem;
    font-weight: 900;
    letter-spacing: 0.06em;
    padding: 8px 20px;
    border-radius: 12px;
    border-bottom: 3px solid var(--gz-pink);
    min-width: 96px;
    text-align: center;
    white-space: nowrap;
}
.fc-rule-tag {
    font-size: 0.70rem;
    color: var(--fc-muted);
    margin-top: 5px;
    font-weight: 600;
    text-align: center;
}

/* Barra avanzamento giocati */
.fc-progress-row {
    display: grid;
    grid-template-columns: 1fr 20px 1fr;
    align-items: center;
    gap: 8px;
    margin-top: 12px;
    padding-top: 10px;
    border-top: 1px dashed #E2E8F0;
}
.fc-prog-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
}
.fc-prog-wrap.home {
    flex-direction: row-reverse;
}
.fc-prog-track {
    flex: 1;
    height: 7px;
    background-color: #E2E8F0;
    border-radius: 999px;
    overflow: hidden;
}
.fc-prog-fill {
    height: 100%;
    background: linear-gradient(90deg, #00A651, #10B981);
    border-radius: 999px;
}
.fc-prog-wrap.home .fc-prog-fill {
    margin-left: auto;
}
.fc-prog-label {
    font-size: 0.74rem;
    font-weight: 700;
    color: var(--fc-muted);
    white-space: nowrap;
}

/* Tabellino Pagelle stile Gazzetta / Fantacalcio */
.fc-table-wrap {
    background: #FFFFFF;
    border: 1px solid var(--fc-border);
    border-radius: 12px;
    overflow: hidden;
    margin-bottom: 10px;
}
.fc-table-hdr {
    background: #0F2342;
    color: #FFFFFF;
    font-size: 0.86rem;
    font-weight: 800;
    padding: 8px 12px;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.fc-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.84rem;
}
.fc-table th {
    background: #F8FAFC;
    color: var(--fc-muted);
    font-size: 0.72rem;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    font-weight: 700;
    padding: 7px 8px;
    text-align: left;
    border-bottom: 1px solid var(--fc-border);
}
.fc-table th.num, .fc-table td.num {
    text-align: center;
}
.fc-table td {
    padding: 7px 8px;
    border-bottom: 1px solid #F1F5F9;
    color: #1E293B;
    vertical-align: middle;
}
.fc-table tr:last-child td {
    border-bottom: none;
}
.fc-table tr:nth-child(even) td {
    background-color: #FAFBFC;
}

/* Badge Ruoli Fantacalcio */
.fc-role {
    display: inline-block;
    width: 24px;
    height: 24px;
    line-height: 24px;
    text-align: center;
    border-radius: 6px;
    font-weight: 800;
    font-size: 0.74rem;
    color: #FFFFFF;
}
.fc-role-P { background-color: #F59E0B; }
.fc-role-D { background-color: #10B981; }
.fc-role-C { background-color: #2563EB; }
.fc-role-A { background-color: #EF4444; }

.fc-player-name {
    font-weight: 700;
    color: var(--fc-navy);
}
.fc-player-note {
    display: block;
    font-size: 0.71rem;
    color: var(--fc-muted);
    font-weight: 500;
    margin-top: 1px;
}

/* Voti & Bonus colorati */
.fc-voto-ok { color: #059669; font-weight: 700; }
.fc-voto-bad { color: #DC2626; font-weight: 700; }
.fc-voto-na { color: #94A3B8; font-weight: 600; }

.fc-bm-pos {
    background: var(--fc-green-soft);
    color: #047857;
    font-weight: 800;
    font-size: 0.76rem;
    padding: 2px 6px;
    border-radius: 6px;
}
.fc-bm-neg {
    background: var(--fc-red-soft);
    color: #B91C1C;
    font-weight: 800;
    font-size: 0.76rem;
    padding: 2px 6px;
    border-radius: 6px;
}
.fc-tot-cell {
    font-weight: 900;
    color: var(--fc-navy);
    font-size: 0.88rem;
}

/* Tabella Riepilogo Modificatori */
.fc-summary-table {
    width: 100%;
    border-collapse: collapse;
    background: #FFFFFF;
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid var(--fc-border);
    font-size: 0.88rem;
}
.fc-summary-table th {
    background: #0F2342;
    color: #FFFFFF;
    padding: 9px 12px;
    text-align: left;
    font-weight: 700;
}
.fc-summary-table th.num, .fc-summary-table td.num {
    text-align: right;
}
.fc-summary-table td {
    padding: 8px 12px;
    border-bottom: 1px solid #F1F5F9;
    color: #1E293B;
}
.fc-summary-table tr.fc-total-row td {
    background: var(--gz-pink-soft);
    color: var(--fc-navy);
    font-weight: 900;
    font-size: 0.96rem;
    border-top: 2px solid var(--gz-pink);
}

/* Expander più puliti */
details {
    background-color: #FFFFFF !important;
    border: 1px solid var(--fc-border) !important;
    border-radius: 10px !important;
}

/* Ottimizzazione smartphone */
@media (max-width: 640px) {
    .fc-header {
        padding: 14px 16px;
    }
    .fc-header-title {
        font-size: 1.18rem;
    }
    .fc-match-card {
        padding: 12px 10px;
    }
    .fc-match-grid {
        grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
        gap: 6px;
        align-items: center;
    }
    .fc-team-home {
        flex-direction: column;
        align-items: center;
        justify-content: flex-start;
        text-align: center;
        gap: 5px;
        min-width: 0;
    }
    .fc-team-away {
        flex-direction: column-reverse;
        align-items: center;
        justify-content: flex-start;
        text-align: center;
        gap: 5px;
        min-width: 0;
    }
    .fc-team-home .fc-team-info,
    .fc-team-away .fc-team-info {
        align-items: center;
        width: 100%;
        min-width: 0;
    }
    .fc-team-logo {
        width: 48px;
        height: 48px;
    }
    .fc-team-name {
        font-size: 0.94rem;
        line-height: 1.15;
        word-break: break-word;
    }
    .fc-team-pts {
        font-size: 0.76rem;
        padding: 2px 7px;
        margin-top: 3px;
    }
    .fc-score-pill {
        font-size: 1.35rem;
        padding: 6px 12px;
        min-width: 68px;
        letter-spacing: 0.04em;
        white-space: nowrap;
    }
    .fc-rule-tag {
        font-size: 0.64rem;
        max-width: 88px;
        line-height: 1.2;
    }
    .fc-table {
        font-size: 0.78rem;
    }
    .fc-table td, .fc-table th {
        padding: 6px 5px;
    }
}

/* Striscia mascotte ufficiale sotto al titolo */
.fc-mascot-strip {
    background: #FFFFFF;
    border: 1px dashed #F48FB1;
    border-radius: 10px;
    padding: 6px 12px;
    text-align: center;
    font-size: 1.18rem;
    letter-spacing: 0.35rem;
    margin-top: -10px;
    margin-bottom: 14px;
    box-shadow: 0 2px 6px rgba(15, 35, 66, 0.05);
}
@media (max-width: 640px) {
    .fc-mascot-strip {
        font-size: 0.98rem;
        letter-spacing: 0.2rem;
    }
}

</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

st.markdown(
    """
    <div class="fc-header">
        <div class="fc-header-left">
            <div style="font-size: 1.8rem; line-height: 1;">⚽</div>
            <div>
                <div class="fc-header-title">FANTACALCIO 2026/2027</div>
                <div class="fc-header-sub">Diretta Live &amp; Calcolatore della Lega</div>
            </div>
        </div>
        <div class="fc-live-pill">● MATCHDAY LIVE</div>
    </div>
    """,
    unsafe_allow_html=True,
)

DEFAULT_DATA = {
    "home_name": "Mainagionni FC",
    "away_name": "AS Trippy",
    "home_starters": [
        {"name": "Svilar", "role": "P", "team": "ROM"},
        {"name": "Akanji", "role": "D", "team": "INT"},
        {"name": "Oyono", "role": "D", "team": "FRO"},
        {"name": "Provstgaard", "role": "D", "team": "LAZ"},
        {"name": "Leite", "role": "D", "team": "LAZ"},
        {"name": "Kone", "role": "C", "team": "ROM"},
        {"name": "Rovella", "role": "C", "team": "LAZ"},
        {"name": "Kessie", "role": "C", "team": "ATA"},
        {"name": "De Ketelaere", "role": "A", "team": "ATA"},
        {"name": "Esposito F", "role": "A", "team": "INT"},
        {"name": "Lang", "role": "A", "team": "NAP"},
    ],
    "home_bench": [],
    "away_starters": [
        {"name": "Butez", "role": "P", "team": "COM"},
        {"name": "Coco", "role": "D", "team": "TOR"},
        {"name": "Pavlovic", "role": "D", "team": "MIL"},
        {"name": "Theate", "role": "D", "team": "BOL"},
        {"name": "Cristante", "role": "C", "team": "ROM"},
        {"name": "Da Cunha", "role": "C", "team": "COM"},
        {"name": "Rabiot", "role": "C", "team": "JUV"},
        {"name": "Moreira", "role": "C", "team": "GEN"},
        {"name": "Ghedjemis", "role": "A", "team": "FRO"},
        {"name": "Thuram", "role": "A", "team": "INT"},
        {"name": "Diao", "role": "A", "team": "COM"},
    ],
    "away_bench": [],
}


def _clean_player_name(raw_name: str) -> str:
    """Normalizza i nomi del PDF fmsReVo (es. 'Esposito F. P.' -> 'Esposito F')."""
    name = re.sub(r"\s+", " ", raw_name).strip()
    name = re.split(r"\s{2,}|\s+\d+(?:[.,]\d+)?\b", name)[0].strip()
    name = re.sub(r"\s+([A-Za-z])\.(?:\s+[A-Za-z]\.)*$", r" \1", name)
    name = name.replace("'", " ").strip()
    name = re.sub(r"\s+", " ", name)
    return name


def parse_fmsrevo_pdf(pdf_bytes: bytes):
    """Estrae tutte le partite (casa, trasferta, titolari e panchine) dal PDF fmsReVo."""
    try:
        import pypdf
    except ImportError as exc:
        raise RuntimeError(
            "Libreria 'pypdf' non installata. Apri il terminale ed esegui: pip install pypdf"
        ) from exc

    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    matches = []
    player_re = re.compile(r"^\s*([PDCA])\*?\s+([A-Z]{2,4})\s+(.+?)\s*$")

    for page_idx, page in enumerate(reader.pages):
        text = page.extract_text(extraction_mode="layout") or ""
        lines = text.splitlines()

        split_idx = None
        for line in lines:
            m_bench = [m.start() for m in re.finditer(r"\bpanchina\b", line, flags=re.IGNORECASE)]
            if len(m_bench) >= 2:
                split_idx = m_bench[1] - 2
                break
        if split_idx is None:
            for line in lines:
                m_hdr = [m.start() for m in re.finditer(r"\bGiocatore\b", line, flags=re.IGNORECASE)]
                if len(m_hdr) >= 2:
                    sub = line[:m_hdr[1]]
                    m_r = list(re.finditer(r"\bR\b", sub))
                    if len(m_r) >= 2:
                        split_idx = m_r[-1].start() - 2
                        break
        if split_idx is None:
            max_len = max((len(l) for l in lines), default=120)
            split_idx = max_len // 2

        home_name = f"Casa {page_idx + 1}"
        away_name = f"Trasferta {page_idx + 1}"

        fm_line_idx = None
        for idx, line in enumerate(lines):
            if "FantaMister:" in line:
                fm_line_idx = idx
                break
        if fm_line_idx is not None:
            for idx in range(fm_line_idx - 1, -1, -1):
                raw_line = lines[idx]
                if raw_line.strip():
                    left_part = raw_line[:split_idx].strip()
                    right_part = raw_line[split_idx:].strip()
                    if left_part:
                        home_name = left_part
                    if right_part:
                        away_name = right_part
                    break

        home_starters, home_bench = [], []
        away_starters, away_bench = [], []
        in_bench = False
        in_players = False

        for line in lines:
            if "Giocatore" in line and "Media" in line:
                in_players = True
                continue
            if not in_players:
                continue
            if "Parziale squadra" in line:
                break
            if re.search(r"\bpanchina\b", line, flags=re.IGNORECASE):
                in_bench = True
                continue

            left_chunk = line[:split_idx]
            right_chunk = line[split_idx:]

            m_left = player_re.match(left_chunk)
            if m_left:
                p_obj = {
                    "name": _clean_player_name(m_left.group(3)),
                    "role": m_left.group(1).strip(),
                    "team": m_left.group(2).strip(),
                }
                if in_bench:
                    home_bench.append(p_obj)
                else:
                    home_starters.append(p_obj)

            m_right = player_re.match(right_chunk)
            if m_right:
                p_obj = {
                    "name": _clean_player_name(m_right.group(3)),
                    "role": m_right.group(1).strip(),
                    "team": m_right.group(2).strip(),
                }
                if in_bench:
                    away_bench.append(p_obj)
                else:
                    away_starters.append(p_obj)

        if home_starters or away_starters:
            matches.append({
                "page": page_idx + 1,
                "label": f"{page_idx + 1}. {home_name} vs {away_name}",
                "home_name": home_name,
                "away_name": away_name,
                "home_starters": home_starters,
                "home_bench": home_bench,
                "away_starters": away_starters,
                "away_bench": away_bench,
            })

    return matches


if "match_data" not in st.session_state:
    st.session_state.match_data = DEFAULT_DATA
if "votes_db" not in st.session_state:
    st.session_state.votes_db = {}
if "pdf_matches" not in st.session_state:
    st.session_state.pdf_matches = []
if "pdf_file_id" not in st.session_state:
    st.session_state.pdf_file_id = None
if "selected_match_label" not in st.session_state:
    st.session_state.selected_match_label = None
if "editor_version" not in st.session_state:
    st.session_state.editor_version = 0
if "last_live_update" not in st.session_state:
    st.session_state.last_live_update = None

with st.sidebar:
    st.markdown("### 1. Carica Formazioni")

    tab_pdf, tab_screen = st.tabs(["📄 Da PDF (fmsReVo)", "🖼️ Screenshot"])

    with tab_pdf:
        st.caption("Carica il PDF delle formazioni consegnate da fmsReVo (senza API key).")
        uploaded_pdf = st.file_uploader("Carica PDF giornata (.pdf)", type=["pdf"], key="pdf_uploader")

        if uploaded_pdf is not None:
            current_file_id = f"{uploaded_pdf.name}_{uploaded_pdf.size}"
            if st.session_state.pdf_file_id != current_file_id:
                try:
                    extracted = parse_fmsrevo_pdf(uploaded_pdf.getvalue())
                    if not extracted:
                        st.error("Nessuna partita trovata nel PDF. Verifica che sia il PDF di fmsReVo.")
                    else:
                        st.session_state.pdf_matches = extracted
                        st.session_state.pdf_file_id = current_file_id
                        st.session_state.selected_match_label = extracted[0]["label"]
                        st.session_state.match_data = extracted[0]
                        st.session_state.editor_version += 1
                        st.success(f"Trovate {len(extracted)} partite nel PDF!")
                except Exception as e:
                    st.error(f"Errore lettura PDF: {e}")

        if st.session_state.pdf_matches:
            labels = [m["label"] for m in st.session_state.pdf_matches]
            default_idx = (
                labels.index(st.session_state.selected_match_label)
                if st.session_state.selected_match_label in labels
                else 0
            )
            chosen_label = st.selectbox(
                "Scegli la partita (scheda Dettaglio)",
                options=labels,
                index=default_idx,
                key="pdf_match_selector",
            )
            if chosen_label != st.session_state.selected_match_label:
                chosen_match = next(m for m in st.session_state.pdf_matches if m["label"] == chosen_label)
                st.session_state.selected_match_label = chosen_label
                st.session_state.match_data = chosen_match
                st.session_state.editor_version += 1
                st.rerun()

    with tab_screen:
        api_key = st.text_input(
            "Gemini API Key (per screenshot)",
            type="password",
            value=os.getenv("GEMINI_API_KEY", ""),
        )
        uploaded_img = st.file_uploader("Screenshot partita (fmsReVo)", type=["png", "jpg", "jpeg"])
        if uploaded_img and st.button("Estrai formazioni da screenshot"):
            if parse_lineup_screenshot is None:
                st.error("File screenshot_parser.py non trovato nella cartella dell'app.")
            else:
                try:
                    with st.spinner("Lettura screenshot in corso..."):
                        st.session_state.match_data = parse_lineup_screenshot(uploaded_img, api_key)
                        st.session_state.editor_version += 1
                    st.success("Formazioni estratte dallo screenshot!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Errore lettura screenshot: {e}")

    st.divider()
    st.markdown("### 2. Carica Voti Fantapiu3")

    tab_url, tab_file, tab_paste = st.tabs(["Da URL", "File HTML/CSV", "Incolla"])

    with tab_url:
        url = st.text_input("URL Fantapiu3", value=FANTAPIU3_URL)
        if st.button("Scarica voti dal sito"):
            try:
                with st.spinner("Scaricamento voti..."):
                    st.session_state.votes_db = fetch_fantapiu3_votes(url)
                    st.session_state.last_live_update = datetime.now().strftime("%H:%M:%S")
                    st.session_state.editor_version += 1
                if len(st.session_state.votes_db) == 0:
                    st.warning("0 giocatori trovati. Prova la scheda 'File HTML/CSV'.")
                else:
                    st.success(f"Caricati {len(st.session_state.votes_db)} giocatori!")
            except Exception as e:
                st.error(f"Errore scraping: {e}")

    with tab_file:
        st.caption(
            "Apri la pagina Fantapiu3 nel browser, premi **Ctrl+S** (Pagina Web, solo HTML) "
            "e caricala qui, oppure carica il **CSV** dalla sezione Download."
        )
        uploaded_votes = st.file_uploader("Carica file .html o .csv", type=["html", "htm", "csv", "txt"])
        if uploaded_votes and st.button("Importa voti dal file"):
            try:
                raw_bytes = uploaded_votes.read()
                if uploaded_votes.name.lower().endswith((".html", ".htm")):
                    st.session_state.votes_db = parse_fantapiu3_html(raw_bytes.decode("utf-8", errors="replace"))
                else:
                    st.session_state.votes_db = parse_fantapiu3_csv(raw_bytes)
                st.session_state.last_live_update = datetime.now().strftime("%H:%M:%S")
                st.session_state.editor_version += 1
                st.success(f"Caricati {len(st.session_state.votes_db)} giocatori!")
            except Exception as e:
                st.error(f"Errore lettura file: {e}")

    with tab_paste:
        pasted_txt = st.text_area("Incolla qui i voti copiati dal sito (Ctrl+C / Ctrl+V)", height=120)
        if st.button("Importa voti incollati"):
            st.session_state.votes_db = parse_pasted_text(pasted_txt)
            st.session_state.last_live_update = datetime.now().strftime("%H:%M:%S")
            st.session_state.editor_version += 1
            st.success(f"Caricati {len(st.session_state.votes_db)} giocatori!")

    st.divider()
    st.markdown("### 3. Opzioni")
    campo_neutro = st.checkbox("Campo neutro (senza +2 casa)", value=False)
    default_six = st.checkbox("6 d'ufficio ai giocatori non trovati (Dettaglio)", value=False)
    show_mascots = st.checkbox("🐗 Striscia mascotte sotto al titolo", value=True)


# Mappa nomi tra fmsReVo (PDF/screenshot) e Fantapiu3.
# Se in futuro un altro giocatore non aggancia il voto, aggiungilo qui in minuscolo.
PLAYER_NAME_ALIASES = {
    "paz n": "Nico Paz",
    "paz": "Nico Paz",
    "ramon j": "Jacobo R",
    "ramon": "Jacobo R",
    "goncalves p": "Pedro Goncalves",
    "couto y": "Yan Couto",
    "zambo anguissa a": "Anguissa",
    "leite d": "Diogo Leite",
    "mangas r": "Chaby Mangas",
    "juan jesus g": "Jesus",
    "juan jesus": "Jesus",
}


def _resolve_vote_lookup_name(name: str) -> str:
    """Converte il nome fmsReVo nel nome usato su Fantapiu3 se presente negli alias."""
    norm = re.sub(r"[.']", "", name or "").strip().lower()
    norm = re.sub(r"\s+", " ", norm)
    return PLAYER_NAME_ALIASES.get(norm, name)


def _get_teams_with_votes(pdf_matches, votes_db) -> set:
    """Restituisce le sigle delle squadre di Serie A gia' scese in campo.
    Conta solo i voti numerici reali (escludendo i semplici S.V.) e richiede
    almeno 3 giocatori distinti con voto (o almeno 2 se la squadra ha <=3 giocatori nel PDF)
    per evitare falsi positivi da omonimie o S.V. fasulli.
    """
    if not votes_db:
        return set()
    team_players = {}
    team_voted = {}
    for m in pdf_matches:
        for group_key in ("home_starters", "home_bench", "away_starters", "away_bench"):
            for p in m.get(group_key, []):
                team = (p.get("team") or "").strip().upper()
                if not team:
                    continue
                pname = (p.get("name") or "").strip().lower()
                team_players.setdefault(team, set()).add(pname)
                lookup_name = _resolve_vote_lookup_name(p["name"])
                perf = match_player_vote(lookup_name, p["role"], votes_db, default_six_if_missing=False)
                if perf.voto is not None:
                    team_voted.setdefault(team, set()).add(pname)
    played_teams = set()
    for team, voted_set in team_voted.items():
        total_in_pdf = len(team_players.get(team, set()))
        if total_in_pdf <= 1:
            min_needed = 1
        elif total_in_pdf <= 3:
            min_needed = 2
        else:
            min_needed = 3
        if len(voted_set) >= min_needed:
            played_teams.add(team)
    return played_teams


def build_editor_df(players_list, votes_db, default_six_flag, played_teams=None):
    rows = []
    for p in players_list:
        lookup_name = _resolve_vote_lookup_name(p["name"])
        team = (p.get("team") or "").strip().upper()
        if p["name"].strip().lower() == "diouf a" and team == "INT":
            perf = PlayerPerformance(name=p["name"], role=p["role"], voto=None, sv=True)
        elif default_six_flag and played_teams is not None and team and team not in played_teams:
            # Squadra di Serie A non ancora scesa in campo: assegna 6 politico diretto
            # evitando falsi agganci S.V. o omonimie con altre squadre
            perf = PlayerPerformance(name=p["name"], role=p["role"], voto=6.0)
        else:
            use_six = default_six_flag and not (played_teams is not None and team in played_teams)
            perf = match_player_vote(lookup_name, p["role"], votes_db, default_six_if_missing=use_six)
        rows.append({
            "Giocatore": p["name"],
            "Ruolo": p["role"],
            "Voto": perf.voto,
            "S.V.": perf.sv,
            "GF": perf.gol_fatti,
            "GSR": perf.rigori_segnati,
            "ASS": perf.assist,
            "GS": perf.gol_subiti,
            "RP": perf.rigori_parati,
            "RS": perf.rigori_sbagliati,
            "AUT": perf.autogol,
            "AMM": perf.ammonito,
            "ESP": perf.espulso,
        })
    return pd.DataFrame(rows)


def df_to_performances(df: pd.DataFrame):
    perfs = []
    for _, r in df.iterrows():
        v = None if pd.isna(r["Voto"]) else float(r["Voto"])
        perfs.append(PlayerPerformance(
            name=str(r["Giocatore"]),
            role=str(r["Ruolo"]),
            voto=v,
            sv=bool(r["S.V."]),
            gol_fatti=int(r["GF"]),
            rigori_segnati=int(r["GSR"]),
            assist=int(r["ASS"]),
            gol_subiti=int(r["GS"]),
            rigori_parati=int(r["RP"]),
            rigori_sbagliati=int(r["RS"]),
            autogol=int(r["AUT"]),
            ammonito=bool(r["AMM"]),
            espulso=bool(r["ESP"]),
        ))
    return perfs


def _count_played(final_players, squad_players, votes_db, played_teams=None):
    """Conta quanti degli 11 effettivi della formazione finale (inclusi i subentrati)
    appartengono a squadre gia' scese in campo.
    """
    if not votes_db or not played_teams:
        return 0
    team_by_name = {}
    for p in squad_players:
        pname = (p.get("name") or "").strip().lower()
        t = (p.get("team") or "").strip().upper()
        if pname and t:
            team_by_name[pname] = t

    played = 0
    for p in final_players:
        raw_name = (p.name or "").strip()
        if p.is_riserva_ufficio or p.is_mancante:
            m_orig = re.search(r"\((.+?)\)", raw_name)
            orig_key = m_orig.group(1).strip().lower() if m_orig else ""
            team = team_by_name.get(orig_key, "")
            if not team or team in played_teams:
                played += 1
            continue

        key = raw_name.lower()
        team = team_by_name.get(key, "")
        if team:
            if team in played_teams:
                played += 1
        else:
            lookup_name = _resolve_vote_lookup_name(raw_name)
            perf = match_player_vote(lookup_name, p.role, votes_db, default_six_if_missing=False)
            if perf.voto is not None or perf.sv:
                played += 1
    return played


# ==============================================================================
# COMPONENTI GRAFICI HTML (STILE GAZZETTA / FANTACALCIO)
# ==============================================================================
def _compact_html(raw: str) -> str:
    """Rimuove l'indentazione a inizio riga per evitare che Markdown la tratti come blocco di codice."""
    return "\n".join(line.strip() for line in raw.splitlines() if line.strip())

TEAM_LOGOS_B64 = {
    "thyrus lm": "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",
    "real reali cf": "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",
    "w lotito": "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",
    "predator fc": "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",
    "w lotito": "iVBORw0KGgoAAAANSUhEUgAAAEUAAABSCAYAAAACXhkKAAAs60lEQVR42s28d5xc1ZXv+90nVU6du9XKSCAhiSBEzogkwB7jMA5jA8b22GZmbI/tcZp3Zxzuew7XfuM71znBjBOYAYwBkyQhYSSSAgq0YkutjtXd1ZXr1El7vz+qu5AAyWBzfd/Spz9qlapOnbP2Wr+11m+tvcWsBSv4S4gQAtM0CAKJrusYhk5L2lSFoiMcx8fzA5LJBK0ZXXlewNBwSWi6hmmYeL6HlIq/lGhvyEUEGIZOJh0D6ZJOxmjNJJXnVAg8G8tQdLcH6uqLDDWn01Wl3Cid8WH119dVSUbKaukc1IUrNVWcGODDN06xYmmWWjlPZ0ZX5y0XasUpSoUthaFJnFoZy4C2lpRKp+KkklFi0QiaJtC0N+RxMF7vB0Ihi2QirlTgMzWVE5FIiKncBE7dVtWiJWqVqrLLeYRQVMplJTSDqmHQlVBcdUmS7h7F2BGX97wrxJUXF/nZf7oUvQqphE9uIqvOXlJl++EAXUbVqlMkZ51hs6WvyMaNVaWkwvVc6tUpKvkIwbT5KMBxXDp7ukUkGkPTdEwzpMrVqnDdgEDKN04puq4Ti0bQNQUyoFotUcnnKEz4BL6L53nK0HVqtRpB4FMpoQBqVRvwZxyHOuDVdRJxyeK5gsVzdLVioaQ1XKMnI7jsAo9VZ3ex9TkwdJu0ZRG1QFWKSFuBD+VSDQgAievUqZSLgA4IhAhQSjE25CrDMBEIDNNEggpHIiKVzBCNJZXQDArFsnBc98Su/nJMsSwDoQJQPqYGExNZVa/XQSmCwMf3faSUKKUQQqCUjhA68ahOMg6z2k1SHWE6Yhm62+ukMgXCYYuezigXnF7EMH2GR3TmdlrEUmX2jmboSuWwrDb2HelkxeJdjOYS7D1oolfrdHUoqq5G30FJpS4olgTjhRiT4zqFSZfhUpmRrKRUDgBQKkAIHQgQQqLpOqZpYehG43crJFpa20mlWlXN8USpXH4FXolZC1ag6zo9nW2qVi2KoYFBypWiQvkgNAIfpPSmVwkgRGdLiHlzJAvnW5w6N0lbj8XinhLzu3OYbSZ6UseIpjEMha4HCCHQpcC0K4iQjVJR1ISOU6vhR0LoqoxeNsmanSSTPsmog0qWkYFEUwKUwDcMpDSRgcBXIYKChp8L8Owi5VrAi/3zOTzgc3CiwIEjGkNHHA4NShxHIYSLUj5CiGnAt9D0EEJTtHW0iTlzF6lcvixKpUpDKcvPPI/9fS8q37dBSYIgOm0FAagQhuEzv9vkglNDLFvmcvLJIRb1Ctp7y1itHoYlEI5Aq8TwygIvUadSd5gsRxnNJpgajpIb8xjJVzgy6ZAJO5y/IsXq1YLWyBSVuodmSGIhg0/9Pz1seDZPT7tOTbn0tCraWzTSLWESqQihSIJELEzU8JgzZ4zFs4vUCxYtnRHotghKPoFfxPM1pgbjDA9k2LOvTF9/wHPbw2zfW6FcLwEeIACFYRgIoaGUYumy00TZDjBq5SIysAm8OAgbpcqErBYuPCfg0rN1LjvT5ZRlisw8DxGzQSsiJGBrUIHamESraBg98OCjHp/5esBYIUy9WgJKQByhDBSgSKCJFN/7RZnrLwvzb1826I151GsWYhYcyjls3WWxTUgaXyKAEIL4dKAcQVEnHovwg2+GWb5K5+57evnXf89z9XkxvnBbiVkpFxOIZVzmnVHkglCAcsPURhQDeyTPb5vNY5s01j+fY2wig++bCDGEUlX27dmtTl52NkYDuwFR46LTWnjXm1tYfUmRk5aMo5JRPK2T4kiOzY9F6OuPkx20kdKlrStJSAux6rQap8ydQDPLRLvb6B8MCFuKK89r5+xzA+JJj84uk7ktaZIp2N5X5Vvf0bh/rcPZp4W47YNRrEADladWqGBZgpvfbvCtz89nKAsTEz52xaPqO4zXBcNDaar5MPO7c2h1SWePR6FY5Cf3lPjkLQJjtkm93MbIaJg7fzhBe0uUc1YKFi2cZOkSWLpS8d5PhimOJ9jyZImH1lX59QNxRrMahqEwzOnoo1CELMVPvpnkpAsnYKSI64Q4tDXC3b+x+eXDkkMDdSzLQdMVUnrU62OcuiDBf5wXRdOAqs+stiiW6RGPTXDz++K889Yw0h0nkBIppwgIE84Y9NyjseeARs0RKEMizSmYEigFul6hqz1BMKtOd/cEs/Q6miYQgOEJdBSyHlDLeWhFyaxkFl0TABSrOsLwkS1VHno0wn/7doyopfHBvxH889/HwC1TKToMvKAwNYOV59a54q8zjL4twq/vy+NLqxGSA2ZQW1ErD8GYR0V18MjjKb70jSxD4xUWzglx09t0li2PkUxb1CqwefMUZ58u6Z4zgVNUhBHMShaZ1VVmMi/YuVdx6haN4v4WJspR8vkKhakC655WPPtCwLzZFpeebRD1yvgSPJmmVnJxPXhgfYDr5FGeJBkPE0tqpBI6Z55sMn9eBaHKCNdAWIJUXGIYAqVciiUTGTE41B/hjrtyBLKIE0Souimk0IgkNIpTnXzjWxoPrK/wxX/Q+ejno3hetpFCqBBKgaGjIxA4rktNxPGTJr+7I8I/fuUwqZTBZz82m3e+qUxPdw6lFSEQoELcer2OW/EplnR8I8Dw4iQjCdKZMgPDOj+4o86P/sPHc3w0o0KtZlJ3DOIRj9NPj3LbTRqrTi/h2pKwaTHpW0xMBUipyGZtHtzg4tQhCHRcVyeeiPPxD0eYvbBKyAUhFVIJEmmD9ozGZL7GZKmNmlXlVz/V2L3bo6crRL4A+UlBtaaR7DJ55Lc5nt8tmTc3xKpLBVat1EQQ39fx/Zclb22hKmOjPfz3fy8TyAh/9/4UH/lbh8AuUJnwQTbMVCoPSwuhixCGYRAWdQIbrEiR9lYDITzSScVFZ2v0dOkYEcnTTwU89XyMjpTOR9/r8ua3+MiixK36RE1JuaRRqVhEwhrv/5swb32LxfiYwKlGKBQSFIpw6uwyuusTSB2pgesZRNI6c7si7DlUoOT57N3Xxn/cP8BpSy2uXp3hZ78axq6NYyuL/qEYd/3OI1cM+MrfClaeJtE9hfTF8TPalg6Px5+s0HfI56wVUd58vYsojuFPKpQhUOKlJMfDQUof0zAwjBC6XUYYMVpaQhi6y/lntvHDbyoMbRilTJ4/N8xX/leddU9p/Ph2k3hUcskFJqGQRIQE5YpGoe6i6wYLTjJZsaKGWmwgCEDz8H0Nv2ajBxaeGxC4DoZfJ2xFSGXCAOwZiLH1+1D3bN79lhjLz3K4404NxxFUy1E2P2mw7YUK565s4cpLIFqqoOIhPMc4vlJ0UzE2KtDQsEwbQ8RQLtOhUTBjZzpgpQwO94e5994IF62KcOa8QYxwndktKaQskc/VsPMOMaFw/YDTT6vymb+30HRY+6Tky1/TGL8pwVtXm0QzNqViQK0GoRCsfVRSGFWYyiCeFERjdcxYjFA4jaGbxEM1FvbkiQgXoUMm3Vjp3z5YoFyrc8ZpEf7qepeRqQLpmInjW7y4K8zja8tomsG73hqmq71IUA/QffVSAEaglDpWKY5t0Ts3gi+LHB4KeH5HiOuvSWJqRYSnQAgIaxjKZCIf45f3B3zn9hB9F1t864sQCYdJWnECmWU0V2J8Qmduj4XrBmgVh/OWSz75ARNTuBwYUDz2eJSzTtJI9IRxbMEZS8IEqsRTWzwefVJDygBdtwhbYSzDIGRJDL3MhecoPv53YRJRH2FAZ0cNgIEjNm1tNre8q5M5HVOUpgRdHTr7Dof4yd0+e/YHXHNZmkvPd7BEGTSF55n41BtK0RRKKWGUK2WkbJTcY2MhVl4Q5YwlLn39eb770wqEQ6xcGCakAkquwcRYlJ0vKJ76g8YjT0oWzJZccVmVWFhDlnR6OjwuOivBvPkOZc/AEy66CNBdE6W5nL1C8fnPKibKEkt36eiREBgsWTrF175uEgBVW1CthHCmDKoFHbuqqAZVbCdEIaczp9PF0gMCqSF9QVuLjyCMZgiuurSday43CEo+oXiCZNpkeMRmeNRh/pwwN/yVQUtiEsoS3RJUMXCm3UfTGkWsUbOrSqqGe4wXDE7trvGljyf5129LnthUZmhUsqBXYBgatudRqngMHtFAeNywOs7b3ia5aEUJw1E4U3VWX1Vj2RUhYjHoaa1i6hpYMTw7SsHWkUrSlfZIpevYNUFuok5uxAMDuhIu4bCBJgRRSxLVIYyGsiRuNMAVNWrVOEZgkAlV0WomXrXKJeeG+conWxgcd7nx6jAps4JTB80MY5gK16sQjei85RqLi06rYnl1CCSBAT4K6Z0AUzypoRcmufICk0S3xv2Pxti9q87gcIDwQ8RjLvN6bN50YZRl57gsX1GgOxlGqE5EdBDKLqapiBfDTB6p0fccTOUkparL+HiYyfEwNdeh5gZUbIlT91BB0MQqAMOQCCzCIZ1MUicVNollBMlOnbaWMh2pMpl4is50Fy1tDpnQJKcsjTBvhUaxYpLWKgi7gKkHpGSBi07VGDwQIh5NsfrigKRRISgL0AVKV9TtAMfzT8ynSBkicKuctVhwyoI0xWqYek0BAWbSJ5a0SEdiRDzITdR4eleU0dEoAyNdHBjKMTJaY3hEx64r6o6P4/p4AbhOHc/VCZRs/AQN+uHVxUcIDUPXMDTQDTAtRcgKCJuKkGkSicRpbVPMaU/R0xpi7vIIc3tK9HZL2mIpWmMGmVmTvONWyaXXhxEFn/ZknaBqIaVGIOrEEBiqRK2SOur55bRS1FGrZTlUhUbcjtOR8ensslHCoDKZZPCIyTNb6uzcJzhwoIW+vYpCeQzXnaTueNRdH9+v4XqVaZLKJJFM0dXZRjweJxKJkE6nSCSS6IaBaVpN3tYwdNo72snlcpRLDdqgWq1QLpcolUpUq1WKhTxjkzZ1xwEq6LrEMiBk6oTuC2OZEI3WmNebZN6sFKctCXHG8hILZydoXV4Fqw5VDc8JUGUNZYcwpYEM9KZSFApj3vzZYv+Le5XjTPOtrQYtIQ8vp9G3x2RrX5jnd+R5bqfD4SMBdbeG41bxfAPPUyjlAg7JRIY5c9uZO28+s2b10tnVSUd7B6l0mpaWdqLROLphYpoGuqEjA0k4ZBCNRkinkkzl86xdu5YrrlnDorlzcFyXyVyOcqVGICVOvUatWGAqX2RyaorRkRHGsmMMHhlgcPAIY6PZ6bRBcvBwHsMoEzLDhCydjkyF0051OHNFmNOWmyxd5NPeY6AnAkIjCWS0EdItc7r2iUZjStMEQoQplFvZtknw0J151m912XHApVqNNNJfOYWUL1lUOpNg0aLFLF26lIULFzJ3wSJ6erqJRZOYlonv+TiOjed7eL6P7Tsoz0HYikQsTmdHO1OTWb71P75Oz6xeDh8+xEMPPsAFF17IO97+Dg4eOsTFF19MLJ6mUi0h9BCp9l7ae+awzDAIhSJIJI5dZ2Jigmx2lIFDB9mxYwd7+/YwOHSEer0MwMQU7DkEd//eRNclc7sMLlwV5rpLisxdEkbSoCcdN5gmmU5fxb6+nSoIfBKxCIWiBaKKUvVj2hO6rtPd08Oqs1Zx9jnnsOTUZXR29mKGTALfo1wq4roegVIEvt9IggwDJRVKKdR0Jp1MJCjmc2zcsIFNTz3Jtm3bcKbNVNM05DTJHIvFeMuNb+PDt/091VoV2643mDMFUjXeo2sNszctk1gsRiweR6AxNTXBwX17eOGFHTz/7NP07emjXK6gVAgh9OlnCxAihCZasaw8dt3HtEL0LlgsxPLTz2Vv33alZIDvG6AiKErousI0LVpbOzj/gnO44MKLOGXpMtraOpBKUq2UqVZqBDJAm2au1LQVNQr9V0oqnWBw4DDf+NrXeOGF7X+UVU+nM7zr3e/hne95L7Zt4zpuc5FmKnspG30kpRSBDNB1Hcs0icZjxGIxnLrN/v0H2PLcM/zhyY0cPLCfWs3G932UigIamlZDyhimJemes1AYQhMIBIEEpTwsKyCZyrD45MVcftkVnH3u+XR1z8YPXCrlMiNjY8ggQKAQ03+kks3fj9saCYeoVGrcc++97N275zW1GgqFPL9/6AHmzp3NuedfhOd6DeUfFbU0TWv+W9caFb/rerj5AvmpPIZhMHfufJacsoS3vPVy+l7cx7rHnuG5555lcnICx7HxfYEQLppmNjAlHDaV0CAITDTN4bLLr+CGN72ZU5etIBKLU67VGMlmUdJH17SGLYjpv5WcrorEH++lGAY7X9jO9q1bqNfrr7kHc/jwYR743QMsXLSYlkwb1Zp9wvfPKKhhueAGPn6pSLFUJBxJc/qZV3D6GZczePggTz31B+6689dks1mU8olGowgh0CwrgiY0oEY8HucTn/w0l152GY7rMZbNUi2XQQbojSCOkBJNNX7Ea20uGTqOXWXXju2Mjoy87o5dLpdjcmISTddfX6sW0FUDhwQC1/GYmMwxNZWjp6eH2/7+Hzj//AvQprEpFIoIoQkMpWDGGsMhE8+xGR3N4jj112wFf0wsy6KQzzEwMIBt26/789ValWq5hK69HoWIl5sQBB7adLMmX6wQitam2fxpzEumqXgBWrlcEo1QO8M++Yhp3/xzFaKUQmiCaDRGuVxhYmKi2Xt5tQa8ruvN/xOi0RsWQuB7Ho7ropsWVshCaH/afalpJJyRwJf4gZy5AcKxaMOyJyYmmmEwCIJmuHsjRDcMLCvExESWZ5/ZzMi067xaeq9pGpqm0dnZSTKZZP+BAzDdhayUyzz22GMoobFs+Qoi4QiO6x5dMh1zHSEEQRD8UStSKkDKYBofFUJoChBGLBZjarpb73k+fiBfdSWPXtGG/4WwQhbVSrWhVAFquv2oUOiajq5pbNvyPI888hAv7tpBPj913Hpnpg27YMECenp6qFSqGIbO8PAw1VqNjRueYN++vVx51dVcd8ObSSSS+F4jH9I0DdMyMU0TJSVSKQzdxPc9HNdpKEhxjBUC+IGH53lN5RtGo+oxYvGYmnGquuNg23X0V3FehcIKWVhWCEPXyU1OUhjK09s7h2gshuM61Ko1fN/D0A10XePggX387Cc/ZM+ePc2rHE+klLzvfTfhui6bn97MosWLuOXmW/jFL37BI488jKZpjI6Ocv9999LbO5uLL7kMpQnCVghDA9d1ODI8xLPPPI1CccYZK+ns6iIai+N5jYefUbxUEl3TUVLiuk5zUWzbFgCGQm/eq+d51O0ahm4cowwhBMlEglKxwIZ1a6lVq+w/sI+hwSFWX3kViUQS0zRYfdW15At5fM9DaBpj2SyHDx86is48sWuec+65xOIx7rnnv3jTDTfw9re/Hc/z2Lx5E+VKo8h0HAenXiMIAlKpFMXcBL/77W85fOgg4xOTje8Tgg3r19PZ1cX5F17MJZddjmma1Gq1l9xM1wikxHNnEkKNQqEARhwjCJSYYSmVUriu+1LGSMM04/E42bFR7r7r1zy5cQOu62HXbTzPIzs2iqZpGIaB7/tc/6Y3USiWsW2bxSefzHkXnM8T69ajXgNWDQ0N89GPfpivf/3rXHb55ZiWyZlnnslbbnwrDz34ANVqlWuuu46Vq84lkUhQr9f50Q9+xMaN66mUS8hp1xRCsKdUYu/ePRw8cJBqpcq1111HKBTCddxGCBEC3/dxXHfapRWGbuADenfvApWbGCbwG0TLFVdcydx586nWquiaTiQcYfDIEX78w++z4Yn1FAoF6vU6gd/o4leqVSqVCqVSiRdf3E1ucpIVp52BZVmEwxFOO/0MIpEI2bERKpXKcaMPwGWXXcaaa69h6dKldHV2oQlBKp3Cc10OHjzIVddcx9ve8U46u7qoVsp8/7v/k8cff4xyufSqWCWlpFQqMToyRFtbG/PmzWuOXWh6o876/YO/Y3x8HKUUcxec9EW77mMUinkRBEHzinWnjqYZ09FDx3EcHrj/XjY99Qf8oDFWcXS0Ohr1c5OT3HfvvRiGya0f/FtcxyWdyvC+m9/Ptddcw/p1j3P//fczOjr6qkqp1xtFXywWeynHMU1OO+10/vFT/0QilcEwDaTvctevfsW6teuoVivHzWpnAGB4ZJi1jz3C4pNPoaOzi1qthq4bVGtVCiW7WbzqRkiBLTTfbxRRM1IuVQCBJhqhre/FXfzhD0/ieV4DGY5a6aNXXEqJlJJyucQjD/+eQwf3E0/Eses2Tr3OgoUnceONb2XRokXHdZ+NG9Yf82BKKVzPRyqIx+O4foBhhti6dSvrn3h1hbw8SgohUFKyfdtWNm96qlHAahqaJvA8FwK3ucDxeKKxwIauE4tEmhex7SqartB0DQH0vbiL7NhYowoNAoIgaK7ETBibwRTTsjAMg3K5xK7dO4nHIkgFTqAYm5xCD0W56ZYPcNbKs9Cn85KjZcuWrWx88klK5QqFQqGRb/g+pUqFql1HoHBsm+efe57x8XF83/+j9dYMHVGuVDnc308yGmbxSfOZ1d2JXS5Sqbzketp0UqgJTSeWSIkZpYyPj6MECENDKY+hwSPHzS2klNMluOKnt9/OO97xDnzfx/M8Bg4foVSrNesVXwY4nseyFctZcfrphCORV1wvCAKef34L0Uj4qNd8XNfFlxLdNKiWC/T376dm105oJbphvFQ9T2fKzzzzNJ/5zGf47Gc/y8YNGwhFYhiG2fzM3j17GiHZ931i0Rg0LcVG+gGm1ph1Va9hfDWTTtHZ2cWB/Qcaygok+akpvLqDoWsEMmhkkUqRnypQKpWbuHS0xOMJzj73PAzDIJ1Oo5SiWrOp2XVCVghD07Btm7pto04w8aiUQtc0zjv/fN72jr+mWq3w2/vu4/nnn2fjhicAePihh/jhj3/MlVddxZ2//hWmaZJIJqnV/QZxbRiNXosE6nUbXTcIWQa7du5kcPDIMaTOq0mpXOHDH/wQQyNDDcJHgNAFoVAIL7Cb4b3BwAlm6KgZfJq5brVaITsyxOTkQuLxOFIphkfHsO06VjiM0gRmyELXjWM+96qEVirFmuuu428/9EF0Xee8887nc5/9LJs3b0IpxZy5c5iYGGfXrp0NosowicUSqlbPCw1gcHhUzRRGF154MS/ueZHPf/az/NMnP01fX98J0/6ZIvLQ4f4GNWgYzVTN9xwsy8KYxidN15EywHUclJTH4NNM8viRj36En//i5xSKxSazBg2KUyhIpTIkkskTDhJrmoZds3nkkUfY/PQzDA4N0dfXR6VSQdMEPT09fOxjH6NcKnOov7/R1jB17LojAPRkphNdyC/a1eK/KqXIZDIsXbKUcqmIYRokkymUlNRqtebKHh2BQqEQLS0tCE3D9xocre95jI6MkB3LkkmnScTjDSA2TQgCnnpqEwcPHnjFqGZ3dzdvufFGrluzhiWnnIIMJIVSiUKpjBWykIFky7PPsGH9eqampl4dTzSNWDTKeeddQKlUZPPmTUiluPs3d5EdG+XkU07hgx/6MFesXs3jjz/O1q1b8H2fVCojfKyXmmGdXZ3kxoeQUrLhiSe45dYP8vF//BRjY2Pk81Pcd8893HVnw+8WLFxIuVRmdGQEP/BZtnwFf/VXb6a/v5+f/fSnzOrtJZVKUS6V2PHCdqZyOd71nvdy6vIV6JpGrlymVqtMdwb0aXajoZwrVl/J97773VeAOQJ0TePJ9ev4z/+4naGhoRNyN2eeuZKP3vYRXti+nZ/+7GcEgeQLX/hn9u3fR3tnD61tHRRLVaampprYZhyVlhgN5jyhRMOTqDt1stkxUukMmqYza9YsOru70TSNlpYWbr75ZpSEu+++m3x+ivfddBMfeP8tHD4yyNObn+bWD3yAWT097D9wgHDIIhqLs2DBfGrVMn27+9i1ayf901YihDoGyGfypZnCTZte9Uw6zfDQIOvXr2VoaOgYPHk53pmmydXXXMO555zDunXrGB0dYd++Pdz0vvdy9jlns3PXi0xOFdCQlIpFpGywAppuNCszA6BWs5s34nsehXweXdfxfB+n5FDM5/F9n/b2dk5bsZxFi04mEo0wPj7Om990A5FIhLbWVv7hYx9j2bJlxGJR5i9YQDQaJQgCDh8e4MEHH+CRhx9mbGwM3/eOKhBf0sroyDB2vU52bIxYPE5rayudHW3kC3lcx+WkRSczns2SzWablS8zWDWNT57rsnXrFq6++mpCoTCe6zE0NMxYNkt7Rwd2vYZlGtiOQ3FaKQCtbe1MFJyXlDKWzQpNEyoIQCmN/NRUI4q8jNZzXZf+Q4fZv/8AruuyZs21dHZ0oJQiHovy1htvZCw7hm07lEpl9h84wIu7d7N50ya2v7CdYrGI1gRt+Ypwv3ffPj7zT5/B0DX+7mMfJx6Ps2XLFh597DFWrlzFbbd9lOXLlzE4MEDdqVMoFHhy40Ymczl0XUdKied5rH38cVKJBJWaTSaTYf78+VimSalUxnV9TDNEoVgil5tsjtSn0y1qojAqjnKfGEVdR7kuSklyuUmEpqGkRNN04skkoZDFwMAAO3fs4JJLLiGVaWHpkiUNYkcpwuEw0WiUyckJNmzYyMYNGxgeHmRoaGjadxvpNceJZEIIhgYH+f73v8cNN9xAW2sL27e/wDe+8Q2klFy35jr279tLuVLmsitWo2kwu7cXwzD4r7vvJgga1w+CgHKpxN13341pWXR0dNDd3c3Q8CihSBSpwLQsatUylWq16XaO4x6LKaFwDH0aU5QKmJiYRE4Xe0JAZ2cnqVSabDbL7t27WbXqbE5d3ksoHG4kStMZ45133sV3v/sdDh06TCFfwAqZpFIpCoU8SjVw4ETBXUpJPB7nbW97O9lslq985cts37aNiy++GBn43H///RimSTqVoaUlQ7VS5tZbb2XevHl8+9++Tb1uNzBmunqX5TIdnZ1kWlrItLRSKlfwpcQKmZSKU01mQDcMxrJjAsyjNkEJCKanmaSUjI9nqdedab5TI5NpbRZLAwMD7Ni5g8mJCYIgaCrkP3/+Sz73+c+xceNGhoYGkUrS2dXN8uWnMX/BAjo6Olm0aBGJROJVk66Z13pnz2bVqrP41je/ybPPPENraysdnR0Mj4zQ9+KLjGezbN++lW1bt/DUU5s5delS/vETn+DOu+5kyZKlxwBwMpnk4osvZvUVq+nsbEeqRu2maxq5XK6JSVJK2to61TE7w1zXxQoZzZubGM9Rs2sYpgEoWltbmdXbC8BZZ63ixhtvZMWK5UTCYYQQ3H33Pfy3/+ufOdTf31SSENDW2ko4EmbevHksPGkhV1x5JXPnzTtuMmgYBp/81GdYt24dv/3tb5k1qxddN+jo6GR4aJgjg4P09fUxcOgQqMb7645DW1sb1157Lb/85S+48MILmzhRq9XYu3cv4+NZfD+gXncxdAPPC8jl8s2CUhMCJfRjt8s5jkdbW7uYUUqxmKNWLqLrOo7nk25p48qrrqJ39mwq1SqRSBRNCIZHRvmf//6/+NSnP8nAwOFjKATDMJjV20s6lcK2bRKJBN3d3bS3t2NZFu0dHViWdYxS1qxZQ1tLms997nO4rksyncIwDebNX8Dg0CDVSoXxbBapFBdceCHLly8nHoux+8U+nnn6aVasWMF3vvMdFixYgJSSSCSClJJ169ezY8dOfBmg6Tqu5zI2NnKMpSC0YzFFKUUinW6+aNt1xrPjdM+aTyCrBNLnitVXEvgeP/7Rj7jqqisJWRaO42DX63jTFObRfd56vc6+fXvp7u5p7LExDKLhMJZp4roul156GdVqlSfWr2typ9deey0//smPqdVqnH7GGdQqVcKhMINHjvDkxieb4TM/lccKWew/cICvfOW/c/Z5F3D9mmsQQrBw4UI+8pHb+MEPv8+3vvUtLr7oIgqlCgODwxRKJTRNw3FcCoVikySLRqPYdlm8YmNlJBJRM/xIEATkpnLoBmhKErbMRmyv2tRqNlO5HKOjo0xNTeHU683dYkcnYclkgsmJccZGR/A9n5pdo1qzcaeb5JVyiWuuvopUqjFadfLiJWzZuo3f3X8/lmWRTqUYGjpCJBrhhR0vsGv3LnRdR9M0fN/jwQce5D/vuIODBw+QjEVIxGMzz8GtH7iVRx99lOvWrKFer/P4o4/w7DObyaQSLDv5JAwNhoeGcKdJ62gsJuy698qZt6Pd3Pd9RkeGScajCNVOpVLm2//2be65+y5qtn1MRvlqFIBSivHxCUIhC8u06J09m6lcnk1PbWJ0dIRYNMHateu44KKL+M73vseHP/QhvMBl+/Zt6LrO7Dlzptl7QXd3N9nsWMPvZyJUIskT69cya1YPdt3hvt/ex3XXrWkCbDqVJJ1KopTC932ee+5Zbv/ZT1m0aBHXXX8DqXQGu1Y9qqLOYDuvohTXE82qNAh8+vv72bJ1G5Pj4zzy8IM8+sgjjf3Euo5/gu7b0TVIKpVmfGKC9o4OPM/lifWPI6UikBJN0/Bcl8svvZRbb72Vr3/961Qqjckjp+5yqL+fSrnCpqc2kUqnufmW97Nr1062b3sBXdMpFIpkx3JcedUVfOlLX0LTNFzXw7LMmR4Otm0zODhEdnycuuOyc9dudu1+EdMwjnmGaCyKXQpeqZR4It4kpV3PY926tWx4Yj2O47zURJpG9RPxGLquE4+lqNZKeK6LpjVmZ2OxGM606wAsWnQSS5YuwwqFmLdgIULTyE3mGmXBwKEmtXD48CGuvXYNn/jEJ/jpT37C05s3s2vXbjzPwfc9Zs+eTSaTabCAgY+FSc22efDBh7jjjjvYvWsXAwOHj6mRXM875n5NI6SgJl6hFM/zMXQTz3dhuobwXuYS6jXQcErRzF/qjoMQgsnxccxQuJlxAsydO5+zVp5BJBxucjAzq+cfddNKKey6zejoCKVSadoKGq2S3t7ZZFpbyWaz9HR3I4OAyVwOFFRKRZ5/7lnGx8dPSJAFQUAilWFsqvbKHey5qaJIp1v+7LkLKQNqdpnW1hbOOfdcenp6ONh/iD179hyDP7VatZlR/jE5MjDAL37+c7Zu3dp8zTRNrl1zLZqm8/DDDxNIyc5du/j9ww+zdt1azlx5Fu9697tf0/U9/zjDxZVqlXAk9IZMGzQ6jR7nX3AhnR0dfPOb/4PBwUGi0SimaVKtVnEct6kkeQK+VQjBoUOH6O/vfwVmHdi/H7tW4/xzbyISDhOPxUgnUzz4+4fYtWs3ra2tmKbZzEeOJzXbOf5ZB5Fo9I05QGE6jf6v3/wGpeDyyy7H0HVmzepl1aqzaWlpYSw7RrlcboLiiaYRXo5lQggqlQpTU3m++tWvsnr1aqSULF++nDVrruX9t9zC2rWP8+tf/bo5SXDCAR9NP75S2jq63pCjJ0KhENdffwOXX34Z9913D4cPH8IyDQxDbzJzI8MjDBwZpL+/n+3bt70mvHp5nTQ6NsoDDz7Y7H/PFKdz5szhpJNOoq/vxeY46vGaZZFIhMAPTnAqhnhjTpVobW3lnz7zGf7lX/6Fq668kiNHjuC4LoODg+TzeZKpNELAjp07efSxR3l686YTutDxZDyb5Wtf+xp79+0/hsiORiIsOWXJUcT38Yd7Mi1tolytieMqxfMV6Uzmz5te0nUWLFjAmWeeQWdnJ2uuu44FC0/C9wPK5TLFQoHZs3tJJpPs3PEChWIJu1b7k7/vUH8/Dzz4YDNtALBCIWb19h7Du74iIEy7Y0fnLOW63vEtZSpfFqnWWWL23Pni5ab2x9ocRytl0aJFRCOR5pTRTPtS0zQKxQKLTjqJ9vZ2KuUyQmiUypVXdZ+jOwearh8zE3e0PL1p0zGfN3SdlpYM4aM6jUePkAFkMmnmLDhF1BwpTnhUSCOv0DHDaRYuXiqyI4OqWqs2qT71GjJZITTaOzqaD1UulRkdfWlMdGxsjF27d4OA7Ng4+/ftZ9myZXT3dOF5ksOH+pmcnCBfKFCtVJtzLzOrm85kOOusleiaTt+ePahAcc655zQxZUZpmgDxMkXPKK5n1lxhRhIgTGp15xULYrwaiHm+xNAt2rvniYxTYmjwyGtGQSkDhoeGpyemC2zYsJE9fX1N1jw3OcmGJ55oPujI2AgtLS0sW76c8887j/5DhxkcPMIf/vAHDh3qJxwKUa02JpfUdBQ6+eRTuPnmm0nE4yipaO9of0VzbmJikqp97BBzJBKlo3uO0MwIrhegZPDaD5VpKEYhhEYk0cHSZa1i4PA+VSlXTthCDYdCZFpbCKTEtm1+97vf8dWv/t/HRAff95tN+cbOCZdCPs/tP7udO3/9a3zfJwgC6vX69LhZ/ZhwXCoWueP229m8aRPf/H//jQvOO7epiBmrcl2XkdHRY0C2o7NHxFPtuIECLzhhtNP+WOiz6y5lW9Iz52TR2dUjjpfua5qG47qsvmI1n//CF9i7bx8//slPmqn5cW9iesSjUikzMTFBPp+nVCrhTo9dzeQoR/O4lUqFbdu2seaaq/nBD344vYnKaCq7Uqmy44WdTa7kpMWninR7L67f6DP9sfAvXs/pXbFoFN8pMTp0WNkvG4UwLYtgerWuXbMGJSV79/Tx1+98N5dccgm//NUv+M1dv6FSqbzmOuqEuZBl4QcB7R3tbNq0ifnz5iOlJJfL8a9f/jLf+8536OzqEbPnLlYj2cnXVb6IP+VIs1Q8wujQQVUuFWA6Onivcs6RYegsXrSIv3nvTbz5zW9i//59fPGLX2Lbtm1vSD70kY/expe/9CWisRgCRV9fH+95z9/Qf+gwbZ1zRCyRpvonhHvxp57zpmmCRNRk8PB+ZdeqrzpVdDT+LFiwgJUrz2LHzh3s3bPnz8uFDAMlJdFwiDt+8UtWnnEG9957H5/+9KcJR1MsOPkUcrnSn1zcij/38DvL1PDrZUrFKVUpl5rUwMvn4l4aodIaiZP808fddV1HaBqB7zN//nxmzZ7Ls888Q0t7j9DMP79+E2/UiYCzujtU//5dwnXqqlwqNmfN/lzseFUr1XVQikgkgqabRBNpYYWTvFGHBoo38phE0zBIxi2GBvqVbVeP4UHfSAmHw4TCUdo7u4UVSVIqV3kjdS/e6LMjGyPrMSrFHKXilHLrNWq16jGjXK/Heo4myUOhEJFonHgyLWKJDHbdf92n/f0fUcrRQGyZGp5To1YuUCrmVTNdfx0P0pxTiSVJpDIiEkviSYHvB/zvEuN/14WlVNSdANOIkmyNEI4mhe/UyOcn1QzHcXS9cryCMBaPk0i0CCsSQzfD1L3gNc35//9SKS/REY0VDUVSjbnVcEzYlYIq5BvjGTM7wmbarc2oFgrT1dUrNCOMMCw8P8B3ff4SYvAXkplDLE0rRjRpipbWLvJTWfJTk+roKBWPJ2hp6xSOpzCjKfxA4Xk+f0kx+AtLw3J0pLCIxNvo6OwVhUKWfG5K9fTOE26g0M0whhZQdzz+T8j/B/Y/gJ8GTdxrAAAAAElFTkSuQmCC",
    "predator fc": "iVBORw0KGgoAAAANSUhEUgAAAFIAAABTCAYAAAAMcFA+AAAyTklEQVR42t2dd3Rd1ZX/P+fce19V7
