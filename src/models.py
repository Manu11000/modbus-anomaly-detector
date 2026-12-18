"""Modelos de dados do detector de anomalias IoT/Modbus.

Tudo aqui usa apenas a biblioteca padrão do Python. Isso é proposital:
o núcleo de detecção pode ser testado e reutilizado sem depender do
Streamlit nem do pandas, que ficam só na camada de visualização.

Os sensores são fictícios, inspirados em equipamentos industriais
comuns (boiler, tanque e linha de pressão). Nenhum dado real de
projeto ou de cliente aparece neste repositório.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class SensorSpec:
    """Limites físicos conhecidos de um sensor.

    É o conhecimento do processo que separa anomalia de variação normal:
    um nível de tanque não passa de 100%, e a temperatura de um boiler
    não sobe 20 °C em um minuto. Quando a leitura quebra a física,
    alguém (ou algo) está mentindo para o sistema de supervisão.
    """

    sensor_id: str
    label: str
    unit: str
    physical_min: float
    physical_max: float
    max_rate_per_minute: float  # maior variação fisicamente plausível
    drift_threshold: float  # desvio da linha de base que já preocupa


SENSOR_SPECS: dict[str, SensorSpec] = {
    "boiler_temp": SensorSpec(
        sensor_id="boiler_temp",
        label="Temperatura do boiler",
        unit="°C",
        physical_min=0.0,
        physical_max=120.0,
        max_rate_per_minute=2.0,
        drift_threshold=10.0,
    ),
    "tank_level": SensorSpec(
        sensor_id="tank_level",
        label="Nível do tanque",
        unit="%",
        physical_min=0.0,
        physical_max=100.0,
        max_rate_per_minute=3.0,
        drift_threshold=15.0,
    ),
    "line_pressure": SensorSpec(
        sensor_id="line_pressure",
        label="Pressão da linha",
        unit="bar",
        physical_min=0.0,
        physical_max=16.0,
        max_rate_per_minute=0.5,
        drift_threshold=2.5,
    ),
}


@dataclass(frozen=True)
class SensorReading:
    """Uma leitura de sensor em um instante."""

    timestamp: datetime
    sensor_id: str
    value: float

    @property
    def spec(self) -> SensorSpec | None:
        return SENSOR_SPECS.get(self.sensor_id)


@dataclass(frozen=True)
class ModbusWrite:
    """Um comando de escrita Modbus (funções 6 ou 16) em um registrador."""

    timestamp: datetime
    source_ip: str
    function_code: int  # 6 = Write Single Register, 16 = Write Multiple
    register: int
    value: int


@dataclass(frozen=True)
class Alert:
    """Um alerta gerado por uma regra de detecção.

    Além do fato detectado, cada alerta carrega a evidência, a explicação
    em linguagem simples e a recomendação de resposta, no formato que
    uma pessoa de SOC ou de automação usa para triar o problema.
    """

    rule_id: str
    title: str
    severity: str  # "crítica", "alta", "média" ou "baixa"
    sensor_id: str  # sensor afetado, ou "" para alertas de escrita
    first_seen: datetime
    last_seen: datetime
    event_count: int
    evidence: str
    explanation: str
    recommendation: str
    mitre_technique: str  # MITRE ATT&CK for ICS
    source_ip: str = ""
    affected_registers: tuple[int, ...] = field(default_factory=tuple)

    @property
    def target_label(self) -> str:
        if self.sensor_id in SENSOR_SPECS:
            return SENSOR_SPECS[self.sensor_id].label
        if self.affected_registers:
            return f"{len(self.affected_registers)} registradores"
        return self.sensor_id or "rede Modbus"

    def to_dict(self) -> dict:
        """Versão em dicionário, pronta para tabela, CSV ou JSON."""
        return {
            "severidade": self.severity,
            "regra": self.title,
            "sensor": self.target_label,
            "ip_origem": self.source_ip,
            "inicio": self.first_seen.isoformat(sep=" "),
            "fim": self.last_seen.isoformat(sep=" "),
            "eventos": self.event_count,
            "evidencia": self.evidence,
            "explicacao": self.explanation,
            "recomendacao": self.recommendation,
            "mitre_attack_ics": self.mitre_technique,
        }
