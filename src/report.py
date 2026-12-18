"""Resumo dos dados e relatório de alertas em Markdown."""

from __future__ import annotations

from .models import SENSOR_SPECS, Alert, ModbusWrite, SensorReading


def summarize(
    readings: list[SensorReading], writes: list[ModbusWrite]
) -> dict:
    """Números gerais para os cartões do painel."""
    sensors = sorted({r.sensor_id for r in readings})
    return {
        "total_readings": len(readings),
        "sensors": sensors,
        "sensor_count": len(sensors),
        "total_writes": len(writes),
        "write_sources": len({w.source_ip for w in writes}),
        "start": min((r.timestamp for r in readings), default=None),
        "end": max((r.timestamp for r in readings), default=None),
    }


def alerts_to_markdown(
    alerts: list[Alert],
    readings: list[SensorReading],
    writes: list[ModbusWrite],
) -> str:
    """Relatório legível para anexar a um chamado ou guardar como evidência."""
    summary = summarize(readings, writes)
    sensor_names = ", ".join(
        SENSOR_SPECS[s].label if s in SENSOR_SPECS else s
        for s in summary["sensors"]
    )
    lines = [
        "# Relatório de anomalias IoT/Modbus",
        "",
        f"- Leituras analisadas: **{summary['total_readings']}** "
        f"({summary['sensor_count']} sensores: {sensor_names})",
        f"- Comandos de escrita Modbus: **{summary['total_writes']}** "
        f"de {summary['write_sources']} origem(ns)",
        f"- Alertas gerados: **{len(alerts)}**",
        "",
    ]
    if not alerts:
        lines.append("Nenhuma anomalia foi detectada com os limiares atuais.")
        return "\n".join(lines)

    for alert in alerts:
        lines += [
            f"## [{alert.severity.upper()}] {alert.title} · {alert.target_label}",
            "",
            f"- **Período:** {alert.first_seen:%d/%m/%Y %H:%M} a "
            f"{alert.last_seen:%d/%m/%Y %H:%M}",
        ]
        if alert.source_ip:
            lines.append(f"- **IP de origem:** {alert.source_ip}")
        lines += [
            f"- **Evidência:** {alert.evidence}",
            f"- **Por que importa:** {alert.explanation}",
            f"- **Recomendação:** {alert.recommendation}",
            f"- **MITRE ATT&CK for ICS:** {alert.mitre_technique}",
            "",
        ]
    return "\n".join(lines)
