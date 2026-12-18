from __future__ import annotations

import math
from datetime import datetime
from collections import Counter
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from src.detector import DetectionConfig, run_all_rules
from src.generator import generate_sample_data
from src.loader import parse_readings_csv_text, parse_writes_csv_text
from src.models import SENSOR_SPECS, Alert
from src.report import alerts_to_markdown, summarize

st.set_page_config(
    page_title="Detector de Anomalias IoT/Modbus",
    page_icon="◉",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Visual: estrutura futurista em ameixa, violeta, lavanda e blush
# ---------------------------------------------------------------------------

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap');

html, body, [class*="css"] { font-family: 'Nunito', sans-serif; }
.stApp {
    background:
        radial-gradient(1000px 520px at 78% -10%, rgba(167,139,250,.16), transparent 60%),
        radial-gradient(760px 460px at -10% 10%, rgba(240,166,200,.10), transparent 55%),
        linear-gradient(180deg, #12081f 0%, #1a0e2e 55%, #12081f 100%);
    color: #f5efff;
}
.block-container { max-width: 1520px; padding-top: .8rem; padding-bottom: 3rem; }
#MainMenu, footer { visibility: hidden; }
header[data-testid="stHeader"] { background: transparent; }

/* Banner principal: painel escuro com globo de rede */
.hero {
    background:
        radial-gradient(560px 300px at 86% 45%, rgba(167,139,250,.22), transparent 65%),
        linear-gradient(120deg, rgba(30,16,54,.96) 0%, rgba(42,23,77,.94) 55%, rgba(24,12,44,.96) 100%);
    border: 1px solid rgba(196,181,253,.28);
    border-radius: 18px;
    padding: 20px 28px 18px;
    color: #f5efff;
    box-shadow: 0 0 0 1px rgba(167,139,250,.06), 0 22px 48px rgba(0,0,0,.55), inset 0 0 60px rgba(167,139,250,.05);
    margin-bottom: 20px;
    position: relative;
    overflow: hidden;
}
.monitor-panel {
    background:
        radial-gradient(420px 260px at 50% 45%, rgba(167,139,250,.26), transparent 68%),
        linear-gradient(165deg, rgba(42,23,77,.82), rgba(24,12,44,.88));
    border: 1px solid rgba(196,181,253,.30); border-radius: 18px;
    padding: 16px 18px 10px; height: 100%;
    box-shadow: 0 22px 48px rgba(0,0,0,.5);
}
.monitor-panel .kicker {
    font-family: 'JetBrains Mono', monospace; font-size: 11px;
    letter-spacing: 3px; text-transform: uppercase; color: #c4b5fd;
}
.monitor { width: 100%; height: auto; display: block; }
.kpi { margin-bottom: 12px; }
.hero .kicker {
    font-family: 'JetBrains Mono', monospace;
    font-size: 12px; letter-spacing: 3px; text-transform: uppercase; color: #c4b5fd;
}
.hero h1 { margin: 6px 0; font-size: clamp(26px, 5vw, 36px); font-weight: 800; line-height: 1.1; max-width: 620px; }
.hero p { margin: 0; max-width: 560px; font-size: 16px; line-height: 1.5; color: #d8ccf5; }
.hero .pills { margin-top: 16px; display: flex; flex-wrap: wrap; gap: 8px; position: relative; }
.hero .pill { white-space: nowrap;
    background: rgba(167,139,250,.08); border: 1px solid rgba(196,181,253,.35);
    border-radius: 999px; padding: 4px 13px; font-size: 13px; font-weight: 700; color: #f0c6dc;
}

/* Cartões de números */
.kpi {
    background: linear-gradient(160deg, rgba(42,23,77,.72), rgba(24,12,44,.78));
    border: 1px solid rgba(196,181,253,.20);
    border-top: 3px solid var(--accent, #a78bfa);
    border-radius: 14px;
    padding: 15px 17px 12px;
    box-shadow: 0 14px 30px rgba(0,0,0,.45);
    min-height: 102px;
}
.kpi .label { font-size: 12px; font-weight: 700; color: #b8a6d9; text-transform: uppercase; letter-spacing: .8px; }
.kpi .value { font-family: 'JetBrains Mono', monospace; font-size: 31px; font-weight: 600; color: #faf7ff; line-height: 1.2; }
.kpi .hint { font-size: 13px; color: #b8a6d9; }
.kpi-tall {
    min-height: 128px; margin-bottom: 16px;
    padding: 22px 22px 18px;
    display: flex; flex-direction: column; justify-content: center;
}
.kpi-tall .value { font-size: 40px; margin: 4px 0 2px; }
.kpi-tall .label { font-size: 13px; letter-spacing: 1.2px; }
.kpi-tall .hint { font-size: 14px; }

/* Abas em formato de pílula */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px; background: rgba(30,16,54,.85);
    border: 1px solid rgba(196,181,253,.22); border-radius: 999px; padding: 6px;
    width: fit-content; margin: 20px 0 8px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 999px; padding: 7px 20px; font-weight: 800; color: #cbbcf0;
}
.stTabs [aria-selected="true"] { background: rgba(167,139,250,.18) !important; color: #f0c6dc !important; box-shadow: inset 0 0 0 1px rgba(196,181,253,.45); }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

/* Cartões de alerta */
.alert-card {
    background: linear-gradient(160deg, rgba(42,23,77,.78), rgba(24,12,44,.82));
    border: 1px solid rgba(196,181,253,.18);
    border-left: 4px solid var(--accent, #a78bfa);
    border-radius: 14px;
    padding: 13px 16px 10px;
    box-shadow: 0 14px 30px rgba(0,0,0,.45);
    margin-bottom: 8px;
    min-height: 0;
}
.alert-card h3 { margin: 8px 0 3px; font-size: 19px; font-weight: 800; color: #faf7ff; }
.alert-card .meta { font-family: 'JetBrains Mono', monospace; font-size: 12.5px; color: #b8a6d9; }
.alert-card .evidence { margin-top: 9px; font-size: 15px; line-height: 1.5; color: #e6ddfb; }
.chip {
    display: inline-block; border-radius: 999px; padding: 2px 11px;
    font-size: 11px; font-weight: 800; letter-spacing: 1px; text-transform: uppercase;
}
.chip-critica { background: rgba(244,63,94,.16); color: #fda4af; border: 1px solid rgba(244,63,94,.4); }
.chip-alta    { background: rgba(245,158,11,.14); color: #fcd34d; border: 1px solid rgba(245,158,11,.38); }
.chip-media   { background: rgba(234,179,8,.12); color: #fde68a; border: 1px solid rgba(234,179,8,.34); }
.chip-baixa   { background: rgba(167,139,250,.14); color: #c4b5fd; border: 1px solid rgba(167,139,250,.4); }
.chip-mitre   { background: rgba(167,139,250,.10); color: #c4b5fd; border: 1px solid rgba(196,181,253,.32); margin-left: 6px; }

.section-title { font-size: 21px; font-weight: 800; color: #faf7ff; margin: 8px 0 2px; }
.section-sub { color: #b8a6d9; font-size: 14px; margin-bottom: 14px; }
.footer-note { text-align: center; color: #9a86c4; font-size: 13px; margin-top: 34px; }

/* Barra lateral, botões e expansores */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #07171b 0%, #12081f 100%);
    border-right: 1px solid rgba(196,181,253,.20);
}
.stDownloadButton button, .stButton button {
    border-radius: 999px; border: 1px solid rgba(196,181,253,.4); font-weight: 800; color: #f0c6dc;
    background: rgba(167,139,250,.07);
}
.stDownloadButton button:hover, .stButton button:hover {
    border-color: #a78bfa; color: #faf7ff; background: rgba(167,139,250,.16);
}
[data-testid="stExpander"] {
    border: 1px solid rgba(196,181,253,.20) !important; border-radius: 14px !important;
    background: rgba(30,16,54,.75);
}
[data-testid="stDataFrame"] { border: 1px solid rgba(196,181,253,.20); border-radius: 14px; overflow: hidden; }
[data-testid="stVerticalBlockBorderWrapper"] {
    border: 1px solid rgba(196,181,253,.18) !important; border-radius: 14px !important;
    background: linear-gradient(160deg, rgba(42,23,77,.66), rgba(24,12,44,.72));
}

/* Barra de status superior */
.statusbar {
    display: flex; flex-wrap: wrap; gap: 10px 26px; align-items: center;
    font-family: 'JetBrains Mono', monospace; font-size: 12px; letter-spacing: 1.6px;
    text-transform: uppercase; color: #b8a6d9;
    border: 1px solid rgba(196,181,253,.22); border-radius: 12px;
    background: rgba(30,16,54,.66); padding: 10px 18px; margin-bottom: 16px;
}
.statusbar .dot { color: #f0a6c8; }
.statusbar b { color: #faf7ff; font-weight: 600; }

/* Painel lateral de risco */
.risk-panel {
    background: linear-gradient(165deg, rgba(42,23,77,.78), rgba(24,12,44,.84));
    border: 1px solid rgba(196,181,253,.26); border-radius: 18px;
    padding: 20px 22px 14px; height: 100%;
    box-shadow: 0 22px 48px rgba(0,0,0,.5);
}
.risk-panel .kicker {
    font-family: 'JetBrains Mono', monospace; font-size: 11px;
    letter-spacing: 3px; text-transform: uppercase; color: #c4b5fd;
}
.risk-panel .big {
    font-family: 'JetBrains Mono', monospace; font-size: 52px; font-weight: 600;
    color: #faf7ff; line-height: 1.1; margin: 4px 0 2px;
}
.risk-panel .sub { color: #b8a6d9; font-size: 13.5px; margin-bottom: 16px; }
.risk-row { margin-bottom: 12px; }
.risk-row .row-label {
    display: flex; justify-content: space-between;
    font-family: 'JetBrains Mono', monospace; font-size: 12px;
    letter-spacing: 1.4px; text-transform: uppercase; color: #d8ccf5; margin-bottom: 5px;
}
.risk-track { height: 6px; border-radius: 999px; background: rgba(196,181,253,.16); overflow: hidden; }
.risk-fill { height: 100%; border-radius: 999px; }
</style>
"""

SEVERITY_STYLE = {
    "crítica": ("chip-critica", "#f43f5e"),
    "alta": ("chip-alta", "#f59e0b"),
    "média": ("chip-media", "#eab308"),
    "baixa": ("chip-baixa", "#c4b5fd"),
}


@st.cache_data
def sample_data():
    return generate_sample_data()


def load_data():
    """Dados de exemplo ou CSVs enviados, com erro explicado se algo falhar."""
    st.sidebar.markdown("### Fonte dos dados")
    readings_file = st.sidebar.file_uploader(
        "Enviar leituras de sensores (CSV)", type=["csv"]
    )
    writes_file = st.sidebar.file_uploader(
        "Enviar escritas Modbus (CSV)", type=["csv"]
    )
    readings, writes = sample_data()
    if readings_file is None and writes_file is None:
        st.sidebar.caption(
            "Usando os dados fictícios de exemplo: 8 horas de planta "
            "simulada, com seis anomalias plantadas."
        )
        return readings, writes
    try:
        if readings_file is not None:
            readings = parse_readings_csv_text(
                readings_file.getvalue().decode("utf-8")
            )
        if writes_file is not None:
            writes = parse_writes_csv_text(writes_file.getvalue().decode("utf-8"))
    except ValueError as exc:
        st.error(f"Não consegui ler o arquivo: {exc}")
        st.stop()
    return readings, writes


def build_config() -> DetectionConfig:
    st.sidebar.markdown("### Sensibilidade das regras")
    st.sidebar.caption(
        "Mexa nos limiares e veja quais alertas somem ou aparecem. "
        "Limiar menor pega mais coisa, inclusive ruído."
    )
    return DetectionConfig(
        frozen_min_minutes=st.sidebar.slider(
            "Sensor congelado: minutos idênticos mínimos", 5, 60, 15
        ),
        zscore_threshold=st.sidebar.slider(
            "Desvio estatístico: desvios-padrão mínimos", 2.0, 8.0, 4.0, step=0.5
        ),
        zscore_min_points=st.sidebar.slider(
            "Desvio estatístico: minutos seguidos mínimos", 2, 15, 5
        ),
        write_burst_threshold=st.sidebar.slider(
            "Rajada Modbus: escritas mínimas na janela", 5, 40, 15
        ),
        write_burst_window_minutes=st.sidebar.slider(
            "Rajada Modbus: janela (minutos)", 1, 15, 5
        ),
    )


def render_hero() -> None:
    st.markdown(
        """
        <div class="hero">
            <div class="kicker">IOT · Modbus · Detecção</div>
            <h1>Detector de Anomalias IoT/Modbus</h1>
            <p>Analisa leituras de sensores e comandos de escrita Modbus de
            uma planta simulada e aponta o que foge do esperado.</p>
            <div class="pills"><span class="pill">6 regras</span><span class="pill">MITRE ATT&amp;CK ICS</span><span class="pill">dados fictícios</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )



def render_status_bar(summary: dict, alerts: list[Alert]) -> None:
    period = ""
    if summary["start"] and summary["end"]:
        period = f"{summary['start']:%d/%m %H:%M} → {summary['end']:%H:%M}"
    # Data e hora de agora, do relógio da máquina. Atualiza a cada
    # interação com o painel. O período ao lado é o dos dados.
    now = datetime.now().strftime("%d/%m/%Y · %H:%M")
    st.markdown(
        f"""
        <div class="statusbar">
            <span><span class="dot">●</span> Monitoramento ativo</span>
            <span>Planta <b>simulada</b></span>
            <span>Agora <b>{now}</b></span>
            <span>Dados <b>{escape(period)}</b></span>
            <span>Sensores <b>{summary['sensor_count']}</b></span>
            <span>Alertas <b>{len(alerts)}</b></span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_risk_panel(alerts: list[Alert]) -> None:
    """Resumo de risco ao lado do banner, como nos painéis de SOC."""
    counts = Counter(alert.severity for alert in alerts)
    total = max(len(alerts), 1)
    rows = ""
    for severity, color in [
        ("crítica", "#f43f5e"),
        ("alta", "#f59e0b"),
        ("média", "#eab308"),
        ("baixa", "#c4b5fd"),
    ]:
        count = counts.get(severity, 0)
        rows += f"""
        <div class="risk-row">
            <div class="row-label"><span>{severity}</span><span>{count}</span></div>
            <div class="risk-track">
                <div class="risk-fill" style="width:{count / total * 100:.0f}%;background:{color}"></div>
            </div>
        </div>"""
    st.markdown(
        f"""
        <div class="risk-panel">
            <div class="kicker">Resumo de risco</div>
            <div class="big">{len(alerts)}</div>
            <div class="sub">alertas no período analisado</div>
            {rows}
        </div>
        """,
        unsafe_allow_html=True,
    )



def render_monitor_panel(readings, writes, alerts) -> None:
    """Esquema de monitoramento no centro, com os dados de verdade.

    Cada nó mostra a última leitura do sensor nos dados carregados.
    O tanque enche conforme o nível, a agulha da pressão gira conforme
    o valor e o nó de um sensor com alerta ganha a borda vermelha.
    Enviar outro CSV na barra lateral muda o esquema junto.
    """
    last = {}
    for reading in readings:
        if reading.sensor_id not in last or reading.timestamp > last[reading.sensor_id].timestamp:
            last[reading.sensor_id] = reading
    # Borda vermelha só para alerta ainda ativo no fim da série,
    # na última hora de dados. Alerta antigo fica na fila, não no nó.
    end = max((r.timestamp for r in readings), default=None)
    alerted = {
        alert.sensor_id
        for alert in alerts
        if alert.sensor_id and end and (end - alert.last_seen).total_seconds() <= 3600
    }

    def fmt(sensor_id, unit, places=1):
        reading = last.get(sensor_id)
        if reading is None:
            return "sem dados"
        return f"{reading.value:.{places}f}".replace(".", ",") + f" {unit}"

    def border(sensor_id, normal="rgba(196,181,253,.55)"):
        return "#f43f5e" if sensor_id in alerted else normal

    tank = last.get("tank_level")
    level = max(0.0, min(100.0, tank.value)) if tank else 0.0
    fill_height = 26 * level / 100
    fill_y = 200 - fill_height

    pressure = last.get("line_pressure")
    spec = SENSOR_SPECS["line_pressure"]
    ratio = 0.5
    if pressure:
        ratio = (pressure.value - spec.physical_min) / (spec.physical_max - spec.physical_min)
        ratio = max(0.0, min(1.0, ratio))
    angle = math.radians(180 - 180 * ratio)
    needle_x = 244 + 11 * math.cos(angle)
    needle_y = 62 - 11 * math.sin(angle)

    st.markdown(
        f"""
        <div class="monitor-panel">
            <div class="kicker">Planta monitorada · gateway Modbus</div>
            <svg class="monitor" viewBox="0 0 340 240" fill="none">
<g stroke="#a78bfa" stroke-width="1" stroke-dasharray="4 4" opacity="0.75">
<line x1="72" y1="52" x2="150" y2="104"/>
<line x1="72" y1="188" x2="150" y2="136"/>
<line x1="268" y1="52" x2="190" y2="104"/>
<line x1="268" y1="188" x2="190" y2="136"/>
</g>
<g fill="#f0a6c8"><circle cx="112" cy="78" r="3"/><circle cx="112" cy="162" r="3"/><circle cx="228" cy="78" r="3"/><circle cx="228" cy="162" r="3"/></g>
<circle cx="170" cy="120" r="46" stroke="#a78bfa" stroke-width="1" opacity="0.45"/>
<circle cx="170" cy="120" r="34" stroke="#c4b5fd" stroke-width="1.2" fill="rgba(42,23,77,.72)"/>
<polyline points="146,120 158,120 164,106 172,134 178,120 194,120" stroke="#f0a6c8" stroke-width="2" fill="none"/>
<text x="170" y="152" text-anchor="middle" font-family="monospace" font-size="9" letter-spacing="2" fill="#d8ccf5">MODBUS</text>
<g><rect x="22" y="28" width="100" height="48" rx="10" stroke="{border('boiler_temp')}" fill="rgba(24,12,44,.78)"/>
<line x1="42" y1="40" x2="42" y2="58" stroke="#f0a6c8" stroke-width="3" stroke-linecap="round"/>
<circle cx="42" cy="63" r="5" fill="#f0a6c8"/>
<text x="56" y="50" font-family="monospace" font-size="9" letter-spacing="1.5" fill="#d8ccf5">CALDEIRA</text>
<text x="56" y="66" font-family="monospace" font-size="12" fill="#faf7ff">{fmt('boiler_temp', '°C')}</text></g>
<g><rect x="218" y="28" width="100" height="48" rx="10" stroke="{border('line_pressure')}" fill="rgba(24,12,44,.78)"/>
<path d="M232 62 A12 12 0 0 1 256 62" stroke="#c4b5fd" stroke-width="2" fill="none"/>
<line x1="244" y1="62" x2="{needle_x:.1f}" y2="{needle_y:.1f}" stroke="#f0a6c8" stroke-width="2" stroke-linecap="round"/>
<text x="264" y="50" font-family="monospace" font-size="9" letter-spacing="1.5" fill="#d8ccf5">PRESSÃO</text>
<text x="264" y="66" font-family="monospace" font-size="12" fill="#faf7ff">{fmt('line_pressure', 'bar')}</text></g>
<g><rect x="22" y="164" width="100" height="48" rx="10" stroke="{border('tank_level')}" fill="rgba(24,12,44,.78)"/>
<rect x="34" y="174" width="16" height="28" rx="3" stroke="#c4b5fd" fill="none"/>
<rect x="36" y="{fill_y:.1f}" width="12" height="{fill_height:.1f}" fill="#a78bfa" opacity="0.85"/>
<text x="58" y="186" font-family="monospace" font-size="9" letter-spacing="1.5" fill="#d8ccf5">TANQUE</text>
<text x="58" y="202" font-family="monospace" font-size="12" fill="#faf7ff">{fmt('tank_level', '%')}</text></g>
<g><rect x="218" y="164" width="100" height="48" rx="10" stroke="{border(None, 'rgba(240,166,200,.65)')}" fill="rgba(24,12,44,.78)"/>
<polyline points="230,196 240,196 246,182 252,204 258,196 268,196" stroke="#f0a6c8" stroke-width="2" fill="none"/>
<text x="274" y="186" font-family="monospace" font-size="9" letter-spacing="1.5" fill="#d8ccf5">ESCRITAS</text>
<text x="274" y="202" font-family="monospace" font-size="12" fill="#faf7ff">{len(writes)} cmd</text></g>
</svg>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpis(summary: dict, alerts: list[Alert], stacked: bool = False) -> None:
    by_severity = Counter(alert.severity for alert in alerts)
    period = ""
    if summary["start"] and summary["end"]:
        period = f"{summary['start']:%H:%M} → {summary['end']:%H:%M}"
    cards = [
        ("Leituras analisadas", summary["total_readings"], period, "#a78bfa"),
        ("Sensores", summary["sensor_count"], "boiler · tanque · pressão", "#f59e0b"),
        ("Escritas Modbus", summary["total_writes"],
         f"{summary['write_sources']} origem(ns)", "#f0a6c8"),
        ("Alertas", len(alerts),
         f"{by_severity.get('crítica', 0)} crítica(s) · {by_severity.get('alta', 0)} alta(s)",
         "#f43f5e"),
    ]
    # Empilhados, os cartões ocupam a altura da coluna, um embaixo do
    # outro, em vez de ficarem apertados em grade 2 por 2.
    columns = [st.container()] if stacked else st.columns(len(cards))
    for index, (label, value, hint, accent) in enumerate(cards):
        with columns[index % len(columns)]:
            st.markdown(
                f"""
                <div class="kpi{' kpi-tall' if stacked else ''}" style="--accent:{accent}">
                    <div class="label">{escape(label)}</div>
                    <div class="value">{escape(str(value))}</div>
                    <div class="hint">{escape(hint)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_alert_card(alert: Alert) -> None:
    chip_class, accent = SEVERITY_STYLE.get(alert.severity, ("chip-baixa", "#a78bfa"))
    origin = f" · {alert.source_ip}" if alert.source_ip else ""
    st.markdown(
        f"""
        <div class="alert-card" style="--accent:{accent}">
            <span class="chip {chip_class}">{escape(alert.severity)}</span>
            <span class="chip chip-mitre">{escape(alert.mitre_technique.split(' · ')[0])}</span>
            <h3>{escape(alert.title)}</h3>
            <div class="meta">{escape(alert.target_label)}{escape(origin)} ·
            {alert.first_seen:%d/%m %H:%M} → {alert.last_seen:%H:%M}</div>
            <div class="evidence">{escape(alert.evidence)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("Por que importa e o que fazer"):
        st.markdown(f"**Por que importa:** {alert.explanation}")
        st.markdown(f"**Recomendação:** {alert.recommendation}")
        st.markdown(f"**MITRE ATT&CK for ICS:** {alert.mitre_technique}")
        if alert.affected_registers:
            registers = ", ".join(str(r) for r in alert.affected_registers)
            st.markdown(f"**Registradores atingidos:** {registers}")


def render_alerts_tab(alerts: list[Alert]) -> None:
    st.markdown('<div class="section-title">Fila de alertas</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-sub">Ordenados por severidade. '
        "Abra um cartão para ver por que ele disparou e o que fazer depois.</div>",
        unsafe_allow_html=True,
    )
    severities = st.multiselect(
        "Filtrar por severidade",
        options=["crítica", "alta", "média", "baixa"],
        default=["crítica", "alta", "média", "baixa"],
    )
    visible = [alert for alert in alerts if alert.severity in severities]
    if not visible:
        st.success("Nenhum alerta com os limiares e filtros atuais.")
        return
    for alert in visible:
        render_alert_card(alert)



def _alert_bands(alerts: list[Alert], sensor_id: str) -> pd.DataFrame:
    """Períodos de alerta do sensor, para sombrear o gráfico."""
    return pd.DataFrame(
        [
            {"inicio": a.first_seen, "fim": a.last_seen, "alerta": a.title}
            for a in alerts
            if a.sensor_id == sensor_id
        ],
        columns=["inicio", "fim", "alerta"],
    )


def _bands_layer(bands: pd.DataFrame):
    return (
        alt.Chart(bands)
        .mark_rect(opacity=0.16, color="#f43f5e")
        .encode(
            x="inicio:T",
            x2="fim:T",
            tooltip=[alt.Tooltip("alerta:N", title="Alerta")],
        )
    )


def _base_chart(data: pd.DataFrame, spec, height: int = 170):
    return alt.Chart(data).encode(
        x=alt.X("timestamp:T", title=None, axis=alt.Axis(format="%H:%M")),
        y=alt.Y(
            "value:Q",
            title=spec.unit,
            scale=alt.Scale(zero=False),
            axis=alt.Axis(grid=True, gridOpacity=0.12),
        ),
        tooltip=[
            alt.Tooltip("timestamp:T", title="Horário", format="%d/%m %H:%M"),
            alt.Tooltip("value:Q", title=f"{spec.label} ({spec.unit})", format=".2f"),
        ],
    ).properties(height=height)


def _finish(chart, bands: pd.DataFrame, brush, extra=None):
    layers = [chart]
    if extra is not None:
        layers.append(extra)
    if not bands.empty:
        layers.insert(0, _bands_layer(bands))
    return (
        alt.layer(*layers)
        .add_params(brush)
        .configure_view(strokeOpacity=0)
        .configure_axis(labelColor="#b8a6d9", titleColor="#b8a6d9", domainColor="#4c3575")
        .interactive()
    )


def render_charts(frame, writes_frame, alerts):
    """Um tipo de gráfico para cada sensor, todos interativos.

    Temperatura em linha, nível em colunas e pressão em linha com
    pontos, pensada para tocar e arrastar no celular. Arrastar em
    qualquer gráfico seleciona um período e filtra a fila de alertas.
    Devolve o período selecionado, se houver.
    """
    st.markdown('<div class="section-title">Sensores</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-sub">Passe o mouse ou toque para ver os valores. '
        "Arraste em um gráfico para selecionar um período e filtrar os alertas. "
        "As faixas rosadas são os períodos de alerta de cada sensor.</div>",
        unsafe_allow_html=True,
    )
    selected = None

    def show(chart, key):
        nonlocal selected
        event = st.altair_chart(
            chart, use_container_width=True, on_select="rerun", key=key
        )
        selection = getattr(event, "selection", {}) or {}
        for value in selection.values():
            if isinstance(value, dict) and value.get("timestamp"):
                selected = value["timestamp"]

    # Temperatura: linha, com as faixas dos alertas do boiler.
    spec = SENSOR_SPECS["boiler_temp"]
    data = frame[frame["sensor"] == "boiler_temp"]
    if not data.empty:
        with st.container(border=True):
            st.markdown(f"**{spec.label} ({spec.unit})** · linha")
            st.caption(f"mín. {data['value'].min():.1f} · máx. {data['value'].max():.1f} · faixa física {spec.physical_min:g} a {spec.physical_max:g} {spec.unit}")
            brush = alt.selection_interval(encodings=["x"], name="periodo_temp")
            line = _base_chart(data, spec).mark_line(color="#f0a6c8", strokeWidth=2)
            show(_finish(line, _alert_bands(alerts, "boiler_temp"), brush), "grafico_temp")

    # Nível: colunas de 10 em 10 minutos. Coluna acima de 100% fica
    # vermelha, porque esse valor não deveria existir.
    spec = SENSOR_SPECS["tank_level"]
    data = frame[frame["sensor"] == "tank_level"].copy()
    if not data.empty:
        data["bloco"] = data["timestamp"].dt.floor("10min")
        grouped = data.groupby("bloco", as_index=False)["value"].mean()
        grouped = grouped.rename(columns={"bloco": "timestamp"})
        with st.container(border=True):
            st.markdown(f"**{spec.label} ({spec.unit})** · colunas de 10 min")
            st.caption(f"mín. {data['value'].min():.1f} · máx. {data['value'].max():.1f} · faixa física {spec.physical_min:g} a {spec.physical_max:g} {spec.unit}")
            brush = alt.selection_interval(encodings=["x"], name="periodo_nivel")
            bars = (
                _base_chart(grouped, spec)
                .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                .encode(
                    color=alt.condition(
                        alt.datum.value > spec.physical_max,
                        alt.value("#f43f5e"),
                        alt.value("#a78bfa"),
                    )
                )
            )
            limit = (
                alt.Chart(pd.DataFrame({"limite": [spec.physical_max]}))
                .mark_rule(color="#f43f5e", strokeDash=[5, 4])
                .encode(y="limite:Q")
            )
            chart = _finish(bars, _alert_bands(alerts, "tank_level"), brush, extra=limit)
            show(chart, "grafico_nivel")

    # Pressão: linha com pontos grandes, para tocar no celular.
    spec = SENSOR_SPECS["line_pressure"]
    data = frame[frame["sensor"] == "line_pressure"]
    if not data.empty:
        with st.container(border=True):
            st.markdown(f"**{spec.label} ({spec.unit})** · toque e arraste")
            st.caption(f"mín. {data['value'].min():.2f} · máx. {data['value'].max():.2f} · faixa física {spec.physical_min:g} a {spec.physical_max:g} {spec.unit}")
            brush = alt.selection_interval(encodings=["x"], name="periodo_pressao")
            line = _base_chart(data, spec, height=190).mark_line(
                color="#c4b5fd", strokeWidth=2, point=alt.OverlayMarkDef(
                    filled=True, size=42, color="#f0a6c8"
                )
            )
            show(_finish(line, _alert_bands(alerts, "line_pressure"), brush), "grafico_pressao")

    # Escritas por hora, separadas por origem.
    with st.container(border=True):
        st.markdown("**Escritas Modbus por hora**")
        if writes_frame.empty:
            st.caption("Nenhum comando de escrita nos dados atuais.")
        else:
            hourly = (
                writes_frame.assign(hora=writes_frame["timestamp"].dt.floor("h"))
                .groupby(["hora", "source_ip"], as_index=False)
                .size()
                .rename(columns={"size": "escritas"})
            )
            chart = (
                alt.Chart(hourly)
                .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
                .encode(
                    x=alt.X("hora:T", title=None, axis=alt.Axis(format="%H:%M")),
                    y=alt.Y("escritas:Q", title="comandos"),
                    color=alt.Color(
                        "source_ip:N",
                        title="Origem",
                        scale=alt.Scale(range=["#a78bfa", "#f43f5e"]),
                    ),
                    tooltip=[
                        alt.Tooltip("hora:T", title="Hora", format="%d/%m %H:%M"),
                        alt.Tooltip("source_ip:N", title="Origem"),
                        alt.Tooltip("escritas:Q", title="Comandos"),
                    ],
                )
                .properties(height=150)
                .configure_view(strokeOpacity=0)
                .configure_axis(labelColor="#b8a6d9", titleColor="#b8a6d9", domainColor="#4c3575")
                .configure_legend(labelColor="#d8ccf5", titleColor="#b8a6d9")
                .interactive()
            )
            st.altair_chart(chart, use_container_width=True)

    return selected


def render_overview(alerts, frame, writes_frame) -> None:
    """Alertas à esquerda e gráficos à direita, conversando entre si:
    selecionar um período em um gráfico filtra a fila de alertas."""
    alerts_col, charts_col = st.columns([1.05, 1.95], gap="medium")
    with charts_col:
        selected = render_charts(frame, writes_frame, alerts)
    visible = alerts
    if selected:
        start, end = pd.to_datetime(selected[0]), pd.to_datetime(selected[1])
        visible = [
            a for a in alerts if a.first_seen <= end and a.last_seen >= start
        ]
    with alerts_col:
        if selected:
            st.caption(
                f"Período selecionado no gráfico: {start:%H:%M} a {end:%H:%M}. "
                "Clique fora da seleção para limpar."
            )
        render_alerts_tab(visible)


def render_data_tab(frame, writes_frame, alerts, readings, writes) -> None:
    st.markdown('<div class="section-title">Dados e exportação</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="section-sub">As leituras e escritas do jeito que entraram, '
        "com o relatório e os alertas para baixar.</div>",
        unsafe_allow_html=True,
    )
    sensor_options = ["todos"] + [
        f"{spec.label} ({sensor_id})" for sensor_id, spec in SENSOR_SPECS.items()
    ]
    chosen = st.selectbox("Sensor", sensor_options)
    shown = frame
    if chosen != "todos":
        sensor_id = chosen.rsplit("(", 1)[-1].rstrip(")")
        shown = shown[shown["sensor"] == sensor_id]
    st.caption(f"{len(shown)} leitura(s) na tela.")
    st.dataframe(shown, use_container_width=True, hide_index=True)

    st.markdown("**Comandos de escrita Modbus**")
    st.dataframe(writes_frame, use_container_width=True, hide_index=True)

    download_col1, download_col2, _ = st.columns([1, 1, 2])
    with download_col1:
        st.download_button(
            "Baixar relatório (Markdown)",
            data=alerts_to_markdown(alerts, readings, writes),
            file_name="relatorio-anomalias.md",
            mime="text/markdown",
        )
    with download_col2:
        if alerts:
            alerts_frame = pd.DataFrame([alert.to_dict() for alert in alerts])
            st.download_button(
                "Baixar alertas (CSV)",
                data=alerts_frame.to_csv(index=False),
                file_name="alertas.csv",
                mime="text/csv",
            )


def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)

    readings, writes = load_data()
    config = build_config()
    alerts = run_all_rules(readings, writes, config)
    summary = summarize(readings, writes)

    frame = pd.DataFrame(
        [
            {
                "timestamp": reading.timestamp,
                "sensor": reading.sensor_id,
                "value": reading.value,
            }
            for reading in readings
        ]
    )
    writes_frame = pd.DataFrame(
        columns=["timestamp", "source_ip", "function_code", "register", "value"],
        data=[
            {
                "timestamp": write.timestamp,
                "source_ip": write.source_ip,
                "function_code": write.function_code,
                "register": write.register,
                "value": write.value,
            }
            for write in writes
        ],
    )

    render_status_bar(summary, alerts)
    left_col, center_col, right_col = st.columns([1, 1.7, 1], gap="medium")
    with left_col:
        render_hero()
        render_risk_panel(alerts)
    with center_col:
        render_monitor_panel(readings, writes, alerts)
    with right_col:
        render_kpis(summary, alerts, stacked=True)

    overview_tab, data_tab = st.tabs(
        ["Visão geral", "Dados e exportação"]
    )
    with overview_tab:
        render_overview(alerts, frame, writes_frame)
    with data_tab:
        render_data_tab(frame, writes_frame, alerts, readings, writes)

    st.markdown(
        '<div class="footer-note">Projeto de estudo. Dados de exemplo '
        "fictícios (planta simulada e IPs de documentação da RFC 5737) · "
        "a análise roda localmente, sem enviar dados para servidores</div>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
