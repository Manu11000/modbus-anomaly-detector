"""Leitura e validação das leituras de sensores e escritas Modbus.

Formato das leituras (CSV ou JSON):

    timestamp,sensor,value
    2026-12-15T08:00:00,boiler_temp,78.42
    2026-12-15T08:00:00,tank_level,86.10

Formato das escritas Modbus (CSV):

    timestamp,source_ip,function_code,register,value
    2026-12-15T09:12:00,198.51.100.20,6,4001,850

Sensores conhecidos: boiler_temp (°C), tank_level (%) e
line_pressure (bar). Leituras de sensores desconhecidos são aceitas,
mas as regras que dependem de limites físicos só atuam nos conhecidos.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from pathlib import Path

from .models import ModbusWrite, SensorReading

_READING_COLUMNS = {"timestamp", "sensor", "value"}
_WRITE_COLUMNS = {"timestamp", "source_ip", "function_code", "register", "value"}


def _parse_timestamp(value: str, where: str) -> datetime:
    try:
        return datetime.fromisoformat(str(value).strip())
    except (ValueError, AttributeError) as exc:
        raise ValueError(
            f"{where}: timestamp inválido {value!r}. "
            "Use o formato ISO, ex.: 2026-12-15T08:00:00."
        ) from exc


def _parse_float(value, where: str) -> float:
    try:
        return float(str(value).replace(",", "."))
    except (ValueError, AttributeError) as exc:
        raise ValueError(f"{where}: valor numérico inválido {value!r}.") from exc


def _rows_from_csv(text: str, required: set[str], kind: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None:
        raise ValueError(f"Arquivo de {kind} vazio ou sem cabeçalho.")
    columns = {name.strip() for name in reader.fieldnames if name}
    missing = required - columns
    if missing:
        raise ValueError(
            f"Colunas obrigatórias ausentes em {kind}: {', '.join(sorted(missing))}."
        )
    return list(reader)


def parse_readings_csv_text(text: str) -> list[SensorReading]:
    readings = []
    for index, row in enumerate(_rows_from_csv(text, _READING_COLUMNS, "leituras"), 2):
        readings.append(
            SensorReading(
                timestamp=_parse_timestamp(row["timestamp"], f"linha {index}"),
                sensor_id=str(row["sensor"]).strip(),
                value=_parse_float(row["value"], f"linha {index}"),
            )
        )
    return sorted(readings, key=lambda r: (r.timestamp, r.sensor_id))


def parse_readings_json_text(text: str) -> list[SensorReading]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido: {exc}.") from exc
    if not isinstance(data, list):
        raise ValueError("O JSON de leituras deve ser uma lista de objetos.")
    readings = []
    for index, item in enumerate(data, 1):
        if not isinstance(item, dict) or not _READING_COLUMNS <= item.keys():
            raise ValueError(
                f"item {index}: esperado objeto com timestamp, sensor e value."
            )
        readings.append(
            SensorReading(
                timestamp=_parse_timestamp(item["timestamp"], f"item {index}"),
                sensor_id=str(item["sensor"]).strip(),
                value=_parse_float(item["value"], f"item {index}"),
            )
        )
    return sorted(readings, key=lambda r: (r.timestamp, r.sensor_id))


def parse_writes_csv_text(text: str) -> list[ModbusWrite]:
    writes = []
    for index, row in enumerate(_rows_from_csv(text, _WRITE_COLUMNS, "escritas"), 2):
        try:
            writes.append(
                ModbusWrite(
                    timestamp=_parse_timestamp(row["timestamp"], f"linha {index}"),
                    source_ip=str(row["source_ip"]).strip(),
                    function_code=int(row["function_code"]),
                    register=int(row["register"]),
                    value=int(float(row["value"])),
                )
            )
        except (ValueError, TypeError) as exc:
            raise ValueError(f"linha {index}: escrita Modbus inválida ({exc}).") from exc
    return sorted(writes, key=lambda w: w.timestamp)


def load_readings_file(path: str | Path) -> list[SensorReading]:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return parse_readings_json_text(text)
    return parse_readings_csv_text(text)


def load_writes_file(path: str | Path) -> list[ModbusWrite]:
    return parse_writes_csv_text(Path(path).read_text(encoding="utf-8"))
