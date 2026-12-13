"""All CSS injected into the Streamlit app via st.markdown."""
import streamlit as st

_CSS = """
<style>
/* Fonte base */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* Fundo geral */
.stApp {
    background-color: #0f1117;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #161b27;
    border-right: 1px solid #2a2f3e;
}
[data-testid="stSidebar"] .stMarkdown p {
    color: #8b95a9;
    font-size: 0.8rem;
}

/* Título principal */
h1 {
    color: #f0c040 !important;
    font-weight: 700 !important;
    letter-spacing: -0.5px;
    padding-bottom: 0.25rem;
    border-bottom: 2px solid #2a2f3e;
    margin-bottom: 1.5rem !important;
    margin-top: 0 !important;
}

/* Reduzir padding do topo da app */
[data-testid="stAppViewContainer"] > .main > .block-container {
    padding-top: 1rem !important;
}

h2, h3 {
    color: #e2e8f0 !important;
    font-weight: 600 !important;
}

/* Cards de KPI */
[data-testid="metric-container"] {
    background: linear-gradient(135deg, #1a1f2e 0%, #161b27 100%);
    border: 1px solid #2a2f3e;
    border-radius: 12px;
    padding: 1rem 1.25rem !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.3);
    transition: border-color 0.2s;
}
[data-testid="metric-container"]:hover {
    border-color: #f0c040;
}
[data-testid="metric-container"] [data-testid="stMetricLabel"] {
    color: #8b95a9 !important;
    font-size: 0.75rem !important;
    font-weight: 500 !important;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    color: #f0c040 !important;
    font-size: 1.75rem !important;
    font-weight: 700 !important;
}

/* Tabs */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
    background-color: transparent;
    border-bottom: none !important;
    padding: 0;
    gap: 0;
}
[data-testid="stTabs"] [data-baseweb="tab"] {
    color: #8b95a9 !important;
    font-weight: 500;
    font-size: 0.85rem;
    padding: 10px 28px 12px 28px;
    background-color: transparent !important;
    border-bottom: none !important;
    transition: color 0.15s;
}
[data-testid="stTabs"] [data-baseweb="tab"]:hover {
    color: #e2e8f0 !important;
    background-color: transparent !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    color: #f0c040 !important;
    font-weight: 700 !important;
    background-color: transparent !important;
    border-bottom: none !important;
}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
    background-color: #f0c040 !important;
}
[data-testid="stTabs"] [data-baseweb="tab-border"] {
    background-color: #2a2f3e !important;
}

/* Tabelas */
[data-testid="stDataFrame"] {
    border: 1px solid #2a2f3e;
    border-radius: 10px;
    overflow: hidden;
}

/* Botões e inputs */
[data-testid="stNumberInput"] input,
[data-testid="stSelectbox"] > div > div {
    background-color: #1a1f2e !important;
    border-color: #2a2f3e !important;
    color: #e2e8f0 !important;
    border-radius: 8px !important;
}

/* Slider */
[data-testid="stSlider"] [data-baseweb="slider"] [data-testid="stThumbValue"] {
    color: #f0c040 !important;
}

/* Expander */
[data-testid="stExpander"] {
    background-color: #161b27;
    border: 1px solid #2a2f3e !important;
    border-radius: 10px !important;
}
[data-testid="stExpander"] summary {
    color: #e2e8f0 !important;
    font-weight: 600;
}

/* Success / Info / Warning */
[data-testid="stAlert"] {
    border-radius: 10px !important;
    border-left-width: 4px !important;
}

/* Separadores de secção */
.section-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 1.5rem 0 0.75rem 0;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid #2a2f3e;
}
.section-header span {
    font-size: 1rem;
    font-weight: 600;
    color: #e2e8f0;
}
.section-header .icon {
    font-size: 1.1rem;
}

/* Badge de cargo */
.badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 20px;
    font-size: 0.7rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.3px;
}
.badge-leader   { background: #7c3aed22; color: #a78bfa; border: 1px solid #7c3aed55; }
.badge-coleader { background: #0369a122; color: #38bdf8; border: 1px solid #0369a155; }
.badge-elder    { background: #d9770622; color: #fb923c; border: 1px solid #d9770655; }
.badge-member   { background: #15803d22; color: #4ade80; border: 1px solid #15803d55; }

/* Stat card inline */
.stat-row {
    display: flex;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 1rem;
}
.stat-card {
    flex: 1;
    min-width: 120px;
    background: #1a1f2e;
    border: 1px solid #2a2f3e;
    border-radius: 10px;
    padding: 12px 16px;
    text-align: center;
}
.stat-card .val {
    font-size: 1.4rem;
    font-weight: 700;
    color: #f0c040;
}
.stat-card .lbl {
    font-size: 0.7rem;
    color: #8b95a9;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    margin-top: 2px;
}
</style>
"""


def inject():
    """Inject global CSS styles into the Streamlit app."""
    st.markdown(_CSS, unsafe_allow_html=True)
