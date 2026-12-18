"""Testes de leitura e validação dos arquivos de entrada."""

import pytest

from src.loader import (
    parse_readings_csv_text,
    parse_readings_json_text,
    parse_writes_csv_text,
)


def test_le_csv_de_leituras():
    text = (
        "timestamp,sensor,value\n"
        "2026-12-15T08:00:00,boiler_temp,78.42\n"
        "2026-12-15T08:01:00,boiler_temp,78.55\n"
    )
    readings = parse_readings_csv_text(text)
    assert len(readings) == 2
    assert readings[0].sensor_id == "boiler_temp"
    assert readings[0].value == pytest.approx(78.42)


def test_le_json_de_leituras():
    text = '[{"timestamp": "2026-12-15T08:00:00", "sensor": "tank_level", "value": 86.1}]'
    readings = parse_readings_json_text(text)
    assert readings[0].value == pytest.approx(86.1)


def test_coluna_ausente_gera_erro_claro():
    with pytest.raises(ValueError, match="ausentes"):
        parse_readings_csv_text("timestamp,sensor\n2026-12-15T08:00:00,boiler_temp\n")


def test_le_csv_de_escritas_modbus():
    text = (
        "timestamp,source_ip,function_code,register,value\n"
        "2026-12-15T09:12:00,198.51.100.20,6,4001,850\n"
    )
    writes = parse_writes_csv_text(text)
    assert writes[0].function_code == 6
    assert writes[0].register == 4001
