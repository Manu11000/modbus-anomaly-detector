"""Regras de detecção de anomalias em sensores IoT/Modbus.

Seis regras, cada uma procurando um padrão diferente de manipulação
ou falha. A ideia central: o processo físico tem limites conhecidos
(faixa, velocidade de variação, comportamento estatístico). Quando a
leitura quebra esses limites, ou o sensor falhou, ou alguém está
mentindo para a supervisão. Os dois casos merecem alerta.

Os limiares ficam em DetectionConfig porque o que é suspeito depende
do equipamento e do ritmo de cada planta.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import timedelta

from .models import SENSOR_SPECS, Alert, ModbusWrite, SensorReading

SEVERITY_ORDER = {"crítica": 0, "alta": 1, "média": 2, "baixa": 3}


@dataclass
class DetectionConfig:
    """Limiares configuráveis das regras."""

    frozen_min_minutes: int = 15  # minutos de valor idêntico p/ congelado
    jump_rate_multiplier: float = 1.0  # multiplica o limite físico de taxa
    drift_window_minutes: int = 30  # janela da mediana recente (deriva)
    baseline_minutes: int = 60  # janela inicial que define a linha de base
    zscore_threshold: float = 4.0  # desvios-padrão p/ desvio estatístico
    zscore_min_points: int = 5  # pontos seguidos acima do limiar
    zscore_baseline_points: int = 60  # pontos anteriores de referência
    write_burst_threshold: int = 15  # escritas mínimas na rajada
    write_burst_window_minutes: int = 5  # janela da rajada de escritas


def _by_sensor(readings: list[SensorReading]) -> dict[str, list[SensorReading]]:
    grouped: dict[str, list[SensorReading]] = {}
    for reading in readings:
        grouped.setdefault(reading.sensor_id, []).append(reading)
    for series in grouped.values():
        series.sort(key=lambda r: r.timestamp)
    return grouped


def _fmt(value: float, unit: str) -> str:
    return f"{value:.2f} {unit}".replace(".", ",")


# ---------------------------------------------------------------------------
# 1. Sensor congelado
# ---------------------------------------------------------------------------

def detect_frozen_sensor(
    readings: list[SensorReading], config: DetectionConfig
) -> list[Alert]:
    """Valor exatamente repetido por muito tempo: sensor travado ou
    leitura falsificada para esconder o que o processo está fazendo."""
    alerts = []
    for sensor_id, series in _by_sensor(readings).items():
        spec = SENSOR_SPECS.get(sensor_id)
        run_start = 0
        for index in range(1, len(series) + 1):
            same = index < len(series) and series[index].value == series[run_start].value
            if same:
                continue
            run = series[run_start:index]
            minutes = (run[-1].timestamp - run[0].timestamp).total_seconds() / 60
            if len(run) >= 2 and minutes >= config.frozen_min_minutes:
                label = spec.label if spec else sensor_id
                unit = spec.unit if spec else ""
                alerts.append(
                    Alert(
                        rule_id="frozen_sensor",
                        title="Sensor congelado",
                        severity="alta",
                        sensor_id=sensor_id,
                        first_seen=run[0].timestamp,
                        last_seen=run[-1].timestamp,
                        event_count=len(run),
                        evidence=(
                            f"{label} repetiu exatamente "
                            f"{_fmt(run[0].value, unit)} por {minutes:.0f} minutos "
                            f"({len(run)} leituras idênticas). Sensor real sempre "
                            "tem ruído de medição; variância zero não é física."
                        ),
                        explanation=(
                            "Uma leitura congelada esconde o processo: a tela da "
                            "supervisão mostra um valor tranquilo enquanto o "
                            "equipamento real pode estar saindo do controle. Pode ser "
                            "um ataque mascarado ou uma "
                            "falha de instrumentação."
                        ),
                        recommendation=(
                            "Conferir o sensor e o transmissor em campo, comparar "
                            "com um instrumento redundante e tratar o período como "
                            "sem visibilidade do processo até a causa ser achada."
                        ),
                        mitre_technique="T0856 · Spoof Reporting Message",
                    )
                )
            run_start = index
    return alerts


# ---------------------------------------------------------------------------
# 2. Salto fisicamente impossível
# ---------------------------------------------------------------------------

def detect_impossible_jump(
    readings: list[SensorReading], config: DetectionConfig
) -> list[Alert]:
    """Variação mais rápida do que o processo físico permite."""
    alerts = []
    for sensor_id, series in _by_sensor(readings).items():
        spec = SENSOR_SPECS.get(sensor_id)
        if spec is None:
            continue
        limit = spec.max_rate_per_minute * config.jump_rate_multiplier
        violations: list[tuple[SensorReading, SensorReading, float]] = []
        for previous, current in zip(series, series[1:]):
            minutes = (current.timestamp - previous.timestamp).total_seconds() / 60
            if minutes <= 0:
                continue
            rate = abs(current.value - previous.value) / minutes
            if rate > limit:
                violations.append((previous, current, rate))
        # Agrupa violações próximas (ida e volta do salto) num alerta só.
        groups: list[list] = []
        for violation in violations:
            if groups and violation[0].timestamp - groups[-1][-1][1].timestamp <= timedelta(minutes=30):
                groups[-1].append(violation)
            else:
                groups.append([violation])
        for group in groups:
            worst = max(group, key=lambda v: v[2])
            alerts.append(
                Alert(
                    rule_id="impossible_jump",
                    title="Salto fisicamente impossível",
                    severity="alta",
                    sensor_id=sensor_id,
                    first_seen=group[0][0].timestamp,
                    last_seen=group[-1][1].timestamp,
                    event_count=len(group),
                    evidence=(
                        f"{spec.label} variou de {_fmt(worst[0].value, spec.unit)} "
                        f"para {_fmt(worst[1].value, spec.unit)} em um minuto "
                        f"({worst[2]:.1f} {spec.unit}/min), acima do limite físico "
                        f"de {limit:.1f} {spec.unit}/min para este equipamento."
                    ),
                    explanation=(
                        "O processo não consegue mudar tão rápido: massa térmica, "
                        "volume e inércia impõem um teto à velocidade de variação. "
                        "Um salto assim indica leitura injetada, registrador "
                        "sobrescrito ou falha grave de instrumentação."
                    ),
                    recommendation=(
                        "Validar a leitura com instrumento local, revisar quem "
                        "escreveu nos registradores do equipamento no período e "
                        "não usar o valor para decisões de controle até confirmar."
                    ),
                    mitre_technique="T0832 · Manipulation of View",
                )
            )
    return alerts


# ---------------------------------------------------------------------------
# 3. Valor fora da faixa física
# ---------------------------------------------------------------------------

def detect_out_of_range(
    readings: list[SensorReading], config: DetectionConfig
) -> list[Alert]:
    """Leitura fora do que o sensor pode medir (ex.: nível acima de 100%)."""
    alerts = []
    for sensor_id, series in _by_sensor(readings).items():
        spec = SENSOR_SPECS.get(sensor_id)
        if spec is None:
            continue
        outside = [
            r for r in series
            if r.value < spec.physical_min or r.value > spec.physical_max
        ]
        if not outside:
            continue
        extreme = max(outside, key=lambda r: abs(r.value))
        alerts.append(
            Alert(
                rule_id="out_of_range",
                title="Valor fora da faixa física",
                severity="crítica",
                sensor_id=sensor_id,
                first_seen=outside[0].timestamp,
                last_seen=outside[-1].timestamp,
                event_count=len(outside),
                evidence=(
                    f"{spec.label} registrou {_fmt(extreme.value, spec.unit)}, "
                    f"fora da faixa física de {_fmt(spec.physical_min, spec.unit)} "
                    f"a {_fmt(spec.physical_max, spec.unit)} "
                    f"({len(outside)} leituras fora da faixa)."
                ),
                explanation=(
                    "Esse valor não pode existir no mundo real. Ou o sensor "
                    "quebrou, ou alguém está escrevendo valores falsos no "
                    "registrador para enganar a supervisão e os alarmes que "
                    "dependem dessa leitura."
                ),
                recommendation=(
                    "Tratar como incidente: verificar o equipamento em campo, "
                    "auditar escritas Modbus recentes e revisar os alarmes que "
                    "deveriam ter disparado com o valor real."
                ),
                mitre_technique="T0856 · Spoof Reporting Message",
            )
        )
    return alerts


# ---------------------------------------------------------------------------
# 4. Deriva lenta (manipulação gradual)
# ---------------------------------------------------------------------------

def detect_slow_drift(
    readings: list[SensorReading], config: DetectionConfig
) -> list[Alert]:
    """Desvio acumulado da linha de base: a manipulação que anda devagar
    para não disparar alarme de variação brusca."""
    alerts = []
    for sensor_id, series in _by_sensor(readings).items():
        spec = SENSOR_SPECS.get(sensor_id)
        if spec is None or len(series) < config.baseline_minutes:
            continue
        # Valores fora da faixa já têm regra própria; não contaminam a mediana.
        clean = [
            r for r in series
            if spec.physical_min <= r.value <= spec.physical_max
        ]
        if len(clean) < config.baseline_minutes + config.drift_window_minutes:
            continue
        baseline = statistics.median(
            r.value for r in clean[: config.baseline_minutes]
        )
        window = config.drift_window_minutes
        for index in range(config.baseline_minutes, len(clean) - window + 1):
            recent = statistics.median(
                r.value for r in clean[index : index + window]
            )
            deviation = recent - baseline
            if abs(deviation) > spec.drift_threshold:
                alerts.append(
                    Alert(
                        rule_id="slow_drift",
                        title="Deriva lenta da linha de base",
                        severity="alta",
                        sensor_id=sensor_id,
                        first_seen=clean[index].timestamp,
                        last_seen=clean[index + window - 1].timestamp,
                        event_count=window,
                        evidence=(
                            f"A mediana de {window} minutos de {spec.label} chegou a "
                            f"{_fmt(recent, spec.unit)}, desvio de "
                            f"{deviation:+.2f} {spec.unit} em relação à linha de "
                            f"base de {_fmt(baseline, spec.unit)}, sem nenhum salto "
                            "brusco no caminho."
                        ),
                        explanation=(
                            "Deslocar a leitura aos poucos evita os alarmes de variação "
                            "disparar alarmes de variação: cada leitura parece "
                            "normal, mas o acumulado leva o equipamento para fora "
                            "da região segura. Também pode ser degradação real do "
                            "sensor, que precisa de calibração."
                        ),
                        recommendation=(
                            "Comparar com instrumento redundante, revisar mudanças "
                            "de setpoint no período e, se a leitura for real, "
                            "investigar a causa do desvio do processo."
                        ),
                        mitre_technique="T0832 · Manipulation of View",
                    )
                )
                break  # um alerta por sensor basta para triar
    return alerts


# ---------------------------------------------------------------------------
# 5. Desvio estatístico (z-score em janela móvel)
# ---------------------------------------------------------------------------

def detect_statistical_outlier(
    readings: list[SensorReading], config: DetectionConfig
) -> list[Alert]:
    """Leituras sustentadas muitos desvios-padrão longe do comportamento
    recente do próprio sensor."""
    alerts = []
    for sensor_id, series in _by_sensor(readings).items():
        spec = SENSOR_SPECS.get(sensor_id)
        if spec is None:
            continue
        clean = [
            r for r in series
            if spec.physical_min <= r.value <= spec.physical_max
        ]
        base_n = config.zscore_baseline_points
        streak: list[tuple[SensorReading, float]] = []
        best: list[tuple[SensorReading, float]] = []
        # A referência só absorve pontos normais. Se o patamar deslocado
        # entrasse na janela, ele inflaria o desvio-padrão e o próprio
        # ataque se esconderia depois de poucos minutos.
        reference = [r.value for r in clean[:base_n]]
        for index in range(base_n, len(clean)):
            mean = statistics.fmean(reference)
            stdev = statistics.pstdev(reference) or 1e-9
            zscore = (clean[index].value - mean) / stdev
            # Lacuna na série (ex.: trecho fora da faixa removido) quebra
            # a sequência: pontos distantes no tempo não são sustentados.
            gap = clean[index].timestamp - clean[index - 1].timestamp
            if gap > timedelta(minutes=2):
                streak = []
            if abs(zscore) > config.zscore_threshold:
                streak.append((clean[index], zscore))
                if len(streak) > len(best):
                    best = list(streak)
            else:
                streak = []
                reference = (reference + [clean[index].value])[-base_n:]
        if len(best) >= config.zscore_min_points:
            worst = max(best, key=lambda item: abs(item[1]))
            alerts.append(
                Alert(
                    rule_id="statistical_outlier",
                    title="Desvio estatístico sustentado",
                    severity="média",
                    sensor_id=sensor_id,
                    first_seen=best[0][0].timestamp,
                    last_seen=best[-1][0].timestamp,
                    event_count=len(best),
                    evidence=(
                        f"{spec.label} ficou {len(best)} minutos seguidos a mais de "
                        f"{config.zscore_threshold:.0f} desvios-padrão do "
                        f"comportamento recente (pico de z = {worst[1]:.1f}, com "
                        f"leitura de {_fmt(worst[0].value, spec.unit)})."
                    ),
                    explanation=(
                        "Mesmo dentro da faixa física e sem salto brusco, o sensor "
                        "passou a se comportar como nunca se comportou na janela "
                        "recente. Pode ser mudança real de regime do processo, "
                        "mas também pode ser um deslocamento injetado "
                        "na leitura."
                    ),
                    recommendation=(
                        "Confirmar se houve mudança operacional planejada no "
                        "período; se não houve, validar o sensor em campo e "
                        "revisar acessos ao equipamento."
                    ),
                    mitre_technique="T0856 · Spoof Reporting Message",
                )
            )
    return alerts


# ---------------------------------------------------------------------------
# 6. Rajada de comandos de escrita Modbus
# ---------------------------------------------------------------------------

def detect_write_burst(
    writes: list[ModbusWrite], config: DetectionConfig
) -> list[Alert]:
    """Muitas escritas (funções 6/16) em poucos minutos, da mesma origem.
    Operação normal ajusta setpoint de vez em quando; rajada é varredura
    ou tentativa de assumir o controle do equipamento."""
    alerts = []
    window = timedelta(minutes=config.write_burst_window_minutes)
    by_ip: dict[str, list[ModbusWrite]] = {}
    for write in writes:
        if write.function_code in (6, 16):
            by_ip.setdefault(write.source_ip, []).append(write)
    for source_ip, events in by_ip.items():
        events.sort(key=lambda w: w.timestamp)
        best: list[ModbusWrite] = []
        for index, event in enumerate(events):
            in_window = [
                e for e in events[index:] if e.timestamp - event.timestamp <= window
            ]
            if len(in_window) > len(best):
                best = in_window
        if len(best) >= config.write_burst_threshold:
            registers = tuple(sorted({w.register for w in best}))
            alerts.append(
                Alert(
                    rule_id="write_burst",
                    title="Rajada de comandos de escrita Modbus",
                    severity="crítica",
                    sensor_id="",
                    first_seen=best[0].timestamp,
                    last_seen=best[-1].timestamp,
                    event_count=len(best),
                    evidence=(
                        f"{len(best)} comandos de escrita (funções 6/16) vindos de "
                        f"{source_ip} em "
                        f"{(best[-1].timestamp - best[0].timestamp).total_seconds() / 60:.0f} "
                        f"minutos, atingindo {len(registers)} registradores "
                        f"({registers[0]}–{registers[-1]}). A operação legítima "
                        "faz ajustes esparsos, não rajadas."
                    ),
                    explanation=(
                        "Escrever em registrador Modbus é dar ordem ao "
                        "equipamento: mudar setpoint, forçar saída, alterar "
                        "limite de alarme. Uma rajada assim é compatível com "
                        "varredura de registradores ou tentativa de assumir o "
                        "controle do processo, e o Modbus clássico não tem "
                        "autenticação para barrar isso."
                    ),
                    recommendation=(
                        "Isolar a origem na rede, conferir os valores atuais dos "
                        "registradores atingidos contra os esperados, restaurar "
                        "setpoints se necessário e restringir quem pode escrever "
                        "no equipamento (allowlist de IPs e segmentação)."
                    ),
                    mitre_technique="T0855 · Unauthorized Command Message",
                    source_ip=source_ip,
                    affected_registers=registers,
                )
            )
    return alerts


def run_all_rules(
    readings: list[SensorReading],
    writes: list[ModbusWrite] | None = None,
    config: DetectionConfig | None = None,
) -> list[Alert]:
    """Roda as seis regras e devolve os alertas do mais grave ao menos."""
    config = config or DetectionConfig()
    alerts: list[Alert] = []
    alerts += detect_frozen_sensor(readings, config)
    alerts += detect_impossible_jump(readings, config)
    alerts += detect_out_of_range(readings, config)
    alerts += detect_slow_drift(readings, config)
    # Correlação: um desvio estatístico no mesmo sensor e período de um
    # alerta físico (salto, faixa, congelamento ou deriva) é o mesmo
    # episódio visto por outra regra. Manter só o alerta físico evita
    # duplicar a triagem do mesmo evento.
    physical = list(alerts)
    margin = timedelta(minutes=45)
    for alert in detect_statistical_outlier(readings, config):
        explained = any(
            other.sensor_id == alert.sensor_id
            and other.first_seen - margin <= alert.last_seen
            and alert.first_seen <= other.last_seen + margin
            for other in physical
        )
        if not explained:
            alerts.append(alert)
    alerts += detect_write_burst(writes or [], config)
    alerts.sort(key=lambda a: (SEVERITY_ORDER.get(a.severity, 9), a.first_seen))
    return alerts
