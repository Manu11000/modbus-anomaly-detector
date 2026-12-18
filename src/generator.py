"""Gerador de dados fictícios de sensores e escritas Modbus.

Simula 8 horas de uma planta industrial fictícia, com leitura a cada
minuto de três sensores (temperatura do boiler, nível do tanque e
pressão da linha), comportamento normal em curva suave com ruído e
seis ataques plantados, um para cada regra de detecção:

1. Nível do tanque congelado por 30 minutos (valor repetido exato).
2. Salto de +20 °C no boiler em um minuto (fisicamente impossível).
3. Nível do tanque acima de 100% (fora da faixa física).
4. Deriva lenta da temperatura do boiler (+20 °C em 80 minutos).
5. Desvio estatístico sustentado na pressão da linha.
6. Rajada de 40 escritas Modbus em 3 minutos, de um IP desconhecido.

O gerador é determinístico (seed fixa): os mesmos dados saem em toda
execução, o que permite testar exatamente quantos alertas devem surgir.
IPs usam as faixas de documentação da RFC 5737, que não pertencem a
ninguém. Nenhum dado real aparece aqui.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta

from .models import ModbusWrite, SensorReading

START = datetime(2026, 12, 15, 8, 0)
DURATION_MINUTES = 480  # 8 horas, uma leitura por minuto
OPERATOR_IP = "198.51.100.20"  # estação de operação legítima (fictícia)
ATTACKER_IP = "203.0.113.66"  # origem da rajada de escritas (fictícia)


def _normal_value(sensor_id: str, minute: int, rng: random.Random) -> float:
    """Curva suave do processo + ruído de medição, como um sensor real."""
    if sensor_id == "boiler_temp":
        return 78.0 + 3.0 * math.sin(2 * math.pi * minute / 240) + rng.gauss(0, 0.12)
    if sensor_id == "tank_level":
        return 86.0 + 3.0 * math.sin(2 * math.pi * minute / 300) + rng.gauss(0, 0.15)
    if sensor_id == "line_pressure":
        return 4.6 + 0.25 * math.sin(2 * math.pi * minute / 180) + rng.gauss(0, 0.04)
    raise ValueError(f"sensor desconhecido: {sensor_id}")


def _attack_offset(sensor_id: str, minute: int) -> float:
    """Deslocamento aplicado pelo ataque plantado, em cada minuto."""
    # 2) Salto impossível no boiler: +20 °C por dois minutos.
    if sensor_id == "boiler_temp" and minute in (150, 151):
        return 20.0
    # 4) Deriva lenta no boiler: +0,25 °C/min até acumular +20 °C.
    if sensor_id == "boiler_temp" and minute >= 330:
        return min(20.0, 0.25 * (minute - 329))
    # 3) Nível acima de 100%: rampa de subida, patamar e descida.
    if sensor_id == "tank_level":
        if 200 <= minute <= 208:
            return 2.4 * (minute - 199)
        if 209 <= minute <= 220:
            return 21.6
        if 221 <= minute <= 229:
            return 21.6 - 2.4 * (minute - 220)
    # 5) Desvio sustentado de pressão: sobe, segura e desce.
    if sensor_id == "line_pressure":
        if 270 <= minute <= 273:
            return 0.35 * (minute - 269)
        if 274 <= minute <= 285:
            return 1.4
        if 286 <= minute <= 289:
            return 1.4 - 0.35 * (minute - 285)
    return 0.0


def generate_sample_data(
    seed: int = 42,
) -> tuple[list[SensorReading], list[ModbusWrite]]:
    """Gera as leituras e escritas fictícias de exemplo."""
    rng = random.Random(seed)
    readings: list[SensorReading] = []

    # Valor do congelamento: a leitura "trava" perto do topo da curva,
    # sem salto na entrada nem na saída. Só a repetição exata denuncia.
    frozen_value = round(86.0 + 3.0 * math.sin(2 * math.pi * 85 / 300), 2)

    for minute in range(DURATION_MINUTES + 1):
        timestamp = START + timedelta(minutes=minute)
        for sensor_id in ("boiler_temp", "tank_level", "line_pressure"):
            # 1) Sensor congelado: mesmo valor exato por 30 minutos.
            if sensor_id == "tank_level" and 70 <= minute <= 99:
                value = frozen_value
            else:
                value = _normal_value(sensor_id, minute, rng)
                value += _attack_offset(sensor_id, minute)
            readings.append(
                SensorReading(
                    timestamp=timestamp,
                    sensor_id=sensor_id,
                    value=round(value, 2),
                )
            )

    writes: list[ModbusWrite] = []
    # Escritas legítimas: ajustes esparsos de setpoint pela operação.
    for minute, register, value in [
        (30, 4001, 780),
        (95, 4002, 850),
        (180, 4001, 790),
        (260, 4003, 460),
        (350, 4002, 840),
    ]:
        writes.append(
            ModbusWrite(
                timestamp=START + timedelta(minutes=minute),
                source_ip=OPERATOR_IP,
                function_code=6,
                register=register,
                value=value,
            )
        )
    # 6) Rajada de escritas: 40 comandos em 3 minutos, IP desconhecido.
    for index in range(40):
        writes.append(
            ModbusWrite(
                timestamp=START + timedelta(minutes=300, seconds=index * 4),
                source_ip=ATTACKER_IP,
                function_code=6 if index % 3 else 16,
                register=4001 + (index % 12),
                value=9999,
            )
        )
    writes.sort(key=lambda w: w.timestamp)
    return readings, writes
