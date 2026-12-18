"""Testes das seis regras: cada ataque dispara, o normal silencia."""

from datetime import datetime, timedelta

from src.detector import (
    DetectionConfig,
    detect_frozen_sensor,
    detect_impossible_jump,
    detect_out_of_range,
    detect_slow_drift,
    detect_statistical_outlier,
    detect_write_burst,
    run_all_rules,
)
from src.generator import generate_sample_data
from src.models import ModbusWrite, SensorReading

START = datetime(2026, 12, 15, 8, 0)


def series(sensor_id, values, start_minute=0):
    return [
        SensorReading(
            timestamp=START + timedelta(minutes=start_minute + index),
            sensor_id=sensor_id,
            value=value,
        )
        for index, value in enumerate(values)
    ]


def normal_boiler(minutes=240):
    # Curva suave com ruído determinístico, sem nenhum ataque.
    return series(
        "boiler_temp",
        [78.0 + ((index * 7) % 5 - 2) * 0.08 for index in range(minutes)],
    )


def test_sensor_congelado_dispara():
    readings = series("tank_level", [86.0 + (i % 3) * 0.1 for i in range(10)])
    readings += series("tank_level", [88.50] * 25, start_minute=10)
    alerts = detect_frozen_sensor(readings, DetectionConfig())
    assert len(alerts) == 1
    assert alerts[0].rule_id == "frozen_sensor"
    assert alerts[0].severity == "alta"


def test_congelamento_curto_nao_dispara():
    readings = series("tank_level", [88.50] * 10)
    assert detect_frozen_sensor(readings, DetectionConfig()) == []


def test_salto_impossivel_dispara_e_agrupa_ida_e_volta():
    values = [78.0, 78.1, 98.1, 98.0, 78.0, 78.1]  # sobe e desce 20 °C
    alerts = detect_impossible_jump(series("boiler_temp", values), DetectionConfig())
    assert len(alerts) == 1
    assert alerts[0].event_count == 2


def test_variacao_normal_nao_e_salto():
    assert detect_impossible_jump(normal_boiler(), DetectionConfig()) == []


def test_fora_da_faixa_fisica_dispara():
    readings = series("tank_level", [90.0, 95.0, 101.0, 104.0, 103.0, 95.0])
    alerts = detect_out_of_range(readings, DetectionConfig())
    assert len(alerts) == 1
    assert alerts[0].severity == "crítica"
    assert alerts[0].event_count == 3


def test_dentro_da_faixa_nao_dispara():
    readings = series("tank_level", [10.0, 50.0, 99.9, 100.0])
    assert detect_out_of_range(readings, DetectionConfig()) == []


def test_deriva_lenta_dispara():
    # 60 min de base estável + subida de 0,25 °C/min por 80 min.
    values = [78.0 + (i % 3) * 0.05 for i in range(60)]
    values += [78.0 + 0.25 * (i + 1) for i in range(80)]
    alerts = detect_slow_drift(series("boiler_temp", values), DetectionConfig())
    assert len(alerts) == 1
    assert alerts[0].rule_id == "slow_drift"


def test_sem_deriva_nao_dispara():
    assert detect_slow_drift(normal_boiler(), DetectionConfig()) == []


def test_desvio_estatistico_dispara():
    values = [4.6 + (i % 3) * 0.02 for i in range(90)]
    values += [6.0 + (i % 3) * 0.02 for i in range(12)]  # patamar deslocado
    alerts = detect_statistical_outlier(
        series("line_pressure", values), DetectionConfig()
    )
    assert len(alerts) == 1
    assert alerts[0].severity == "média"


def test_pico_isolado_nao_e_desvio_sustentado():
    values = [4.6 + (i % 3) * 0.02 for i in range(90)]
    values += [6.0, 6.0]  # só dois pontos: não sustenta o alerta
    values += [4.6 + (i % 3) * 0.02 for i in range(10)]
    alerts = detect_statistical_outlier(
        series("line_pressure", values), DetectionConfig()
    )
    assert alerts == []


def _write(minute, second=0, ip="203.0.113.66", function=6, register=4001):
    return ModbusWrite(
        timestamp=START + timedelta(minutes=minute, seconds=second),
        source_ip=ip,
        function_code=function,
        register=register,
        value=9999,
    )


def test_rajada_de_escritas_dispara():
    writes = [_write(300, second=i * 4, register=4001 + i % 5) for i in range(30)]
    alerts = detect_write_burst(writes, DetectionConfig())
    assert len(alerts) == 1
    assert alerts[0].severity == "crítica"
    assert alerts[0].source_ip == "203.0.113.66"


def test_escritas_esparsas_da_operacao_nao_disparam():
    writes = [
        _write(minute, ip="198.51.100.20") for minute in (30, 95, 180, 260, 350)
    ]
    assert detect_write_burst(writes, DetectionConfig()) == []


def test_dados_de_exemplo_geram_exatamente_seis_alertas():
    readings, writes = generate_sample_data()
    alerts = run_all_rules(readings, writes)
    assert len(alerts) == 6
    assert {a.rule_id for a in alerts} == {
        "frozen_sensor",
        "impossible_jump",
        "out_of_range",
        "slow_drift",
        "statistical_outlier",
        "write_burst",
    }


def test_trafego_normal_sem_alertas():
    readings, writes = generate_sample_data()
    # Primeira hora: nenhum ataque plantado ainda.
    normal_readings = [r for r in readings if r.timestamp < START + timedelta(hours=1)]
    normal_writes = [w for w in writes if w.source_ip == "198.51.100.20"]
    assert run_all_rules(normal_readings, normal_writes) == []


def test_limiar_configuravel_muda_o_resultado():
    readings = series("tank_level", [88.50] * 25)
    assert len(detect_frozen_sensor(readings, DetectionConfig())) == 1
    strict = DetectionConfig(frozen_min_minutes=60)
    assert detect_frozen_sensor(readings, strict) == []
