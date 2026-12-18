"""Gera os CSVs de exemplo em data/ a partir do gerador determinístico.

Uso:  python scripts/generate_sample_data.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.generator import generate_sample_data  # noqa: E402


def main() -> None:
    readings, writes = generate_sample_data()
    data_dir = Path(__file__).resolve().parent.parent / "data"
    data_dir.mkdir(exist_ok=True)

    readings_path = data_dir / "sample_sensor_data.csv"
    with readings_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["timestamp", "sensor", "value"])
        for reading in readings:
            writer.writerow(
                [reading.timestamp.isoformat(), reading.sensor_id, reading.value]
            )

    writes_path = data_dir / "sample_modbus_writes.csv"
    with writes_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["timestamp", "source_ip", "function_code", "register", "value"]
        )
        for write in writes:
            writer.writerow(
                [
                    write.timestamp.isoformat(),
                    write.source_ip,
                    write.function_code,
                    write.register,
                    write.value,
                ]
            )

    print(f"{len(readings)} leituras -> {readings_path}")
    print(f"{len(writes)} escritas -> {writes_path}")


if __name__ == "__main__":
    main()
