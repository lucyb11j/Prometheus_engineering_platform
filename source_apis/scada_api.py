import random
import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/scada", tags=["SCADA"])

random.seed(42)

EQUIPMENT_TYPES = ["Pump", "Compressor", "Turbine", "Generator", "Heat Exchanger", "Cooling Tower", "Boiler", "Motor", "Conveyor", "Crane"]
SENSOR_TYPES = {
    "Pump": ["temperature", "pressure", "flow_rate", "vibration", "motor_current"],
    "Compressor": ["temperature", "pressure", "vibration", "discharge_temp", "oil_pressure"],
    "Turbine": ["temperature", "vibration", "rpm", "exhaust_temp", "oil_level"],
    "Generator": ["voltage", "current", "frequency", "temperature", "power_output"],
    "Heat Exchanger": ["inlet_temp", "outlet_temp", "pressure_drop", "flow_rate", "fouling_factor"],
    "Cooling Tower": ["water_temp", "ambient_temp", "humidity", "flow_rate", "conductivity"],
    "Boiler": ["steam_pressure", "steam_temp", "fuel_flow", "water_level", "oxygen_ppm"],
    "Motor": ["temperature", "vibration", "current", "speed", "insulation_resistance"],
    "Conveyor": ["belt_speed", "load_weight", "motor_current", "belt_tension", "misalignment"],
    "Crane": ["load_weight", "wind_speed", "hoist_speed", "trolley_position", "boom_angle"],
}
LOCATIONS = [
    "Planta Norte - Area A", "Planta Norte - Area B", "Planta Sur - Linea 1",
    "Planta Sur - Linea 2", "Planta Este - Compresores", "Planta Oeste - Calderas",
    "Subestacion Principal", "Almacen Central", "Zona de Procesos", "Area de Empaque",
]
UNITS = {
    "temperature": "°C", "pressure": "PSI", "flow_rate": "m³/h", "vibration": "mm/s",
    "motor_current": "A", "discharge_temp": "°C", "oil_pressure": "PSI", "rpm": "RPM",
    "exhaust_temp": "°C", "oil_level": "%", "voltage": "V", "frequency": "Hz",
    "power_output": "kW", "inlet_temp": "°C", "outlet_temp": "°C", "pressure_drop": "PSI",
    "fouling_factor": "m²K/W", "water_temp": "°C", "ambient_temp": "°C", "humidity": "%",
    "conductivity": "µS/cm", "steam_pressure": "PSI", "steam_temp": "°C",
    "fuel_flow": "m³/h", "water_level": "%", "oxygen_ppm": "ppm",
    "insulation_resistance": "MΩ", "belt_speed": "m/s", "load_weight": "kg",
    "belt_tension": "kN", "misalignment": "mm", "wind_speed": "m/s",
    "hoist_speed": "m/min", "trolley_position": "m", "boom_angle": "°",
}

_equipment_cache: list[dict] = []
_readings_cache: list[dict] = []


def _generate_equipment(count: int = 20) -> list[dict]:
    global _equipment_cache
    if _equipment_cache:
        return _equipment_cache
    for i in range(1, count + 1):
        eq_type = random.choice(EQUIPMENT_TYPES)
        _equipment_cache.append({
            "equipment_id": f"SCADA-EQ{i:03d}",
            "equipment_name": f"{eq_type} #{i:03d}",
            "equipment_type": eq_type,
            "location": random.choice(LOCATIONS),
            "manufacturer": random.choice(["ABB", "Siemens", "Schneider", "Honeywell", "Emerson", "Yokogawa"]),
            "install_date": (datetime.now() - timedelta(days=random.randint(100, 2000))).strftime("%Y-%m-%d"),
            "status": random.choice(["ONLINE", "ONLINE", "ONLINE", "OFFLINE", "MAINTENANCE"]),
        })
    return _equipment_cache


def _generate_readings(equipment_id: str, date_from: str, date_to: str, equipment: dict) -> list[dict]:
    readings = []
    eq_type = equipment["equipment_type"]
    sensors = SENSOR_TYPES.get(eq_type, SENSOR_TYPES["Pump"])
    start = datetime.fromisoformat(date_from)
    end = datetime.fromisoformat(date_to)
    current = start
    while current <= end:
        for sensor in sensors:
            base_value = random.uniform(20, 90)
            noise = random.gauss(0, 2)
            value = round(base_value + noise, 2)
            quality = "GOOD" if random.random() > 0.05 else "SUSPECT"
            readings.append({
                "equipment_id": equipment_id,
                "sensor_type": sensor,
                "reading_value": str(value),
                "unit": UNITS.get(sensor, "N/A"),
                "reading_timestamp": current.isoformat(),
                "quality_flag": quality,
                "location": equipment["location"],
            })
        current += timedelta(minutes=5)
    return readings


def _generate_alerts(count: int = 10) -> list[dict]:
    alerts = []
    equipment = _generate_equipment()
    for i in range(count):
        eq = random.choice(equipment)
        sensor = random.choice(SENSOR_TYPES.get(eq["equipment_type"], ["temperature"]))
        alerts.append({
            "alert_id": f"ALT{i+1:04d}",
            "equipment_id": eq["equipment_id"],
            "sensor_type": sensor,
            "alert_type": random.choice(["HIGH_VALUE", "LOW_VALUE", "RATE_OF_CHANGE", "STUCK_SENSOR"]),
            "threshold": str(round(random.uniform(50, 100), 2)),
            "current_value": str(round(random.uniform(80, 120), 2)),
            "unit": UNITS.get(sensor, "N/A"),
            "timestamp": (datetime.now() - timedelta(hours=random.randint(1, 48))).isoformat(),
            "severity": random.choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"]),
        })
    return alerts


@router.on_event("startup")
def startup():
    _generate_equipment(20)


@router.get("/equipment")
def get_equipment():
    return {"data": _equipment_cache, "count": len(_equipment_cache)}


@router.get("/readings")
def get_readings(
    equipment_id: Optional[str] = Query(None),
    sensor_type: Optional[str] = Query(None),
    date_from: Optional[str] = Query(default=None),
    date_to: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=500, ge=1, le=5000),
    limit: Optional[int] = Query(default=None, ge=1, le=5000),
):
    now = datetime.now()
    resolved_from = date_from or (now - timedelta(days=7)).strftime("%Y-%m-%dT00:00:00")
    resolved_to = date_to or now.strftime("%Y-%m-%dT23:59:59")
    all_readings = []
    equipment_list = _equipment_cache if not equipment_id else [e for e in _equipment_cache if e["equipment_id"] == equipment_id]
    for eq in equipment_list:
        readings = _generate_readings(eq["equipment_id"], resolved_from, resolved_to, eq)
        if sensor_type:
            readings = [r for r in readings if r["sensor_type"] == sensor_type]
        all_readings.extend(readings)

    effective_size = limit if limit is not None else page_size
    start_idx = (page - 1) * effective_size
    end_idx = start_idx + effective_size
    sliced = all_readings[start_idx:end_idx]
    return {
        "data": sliced,
        "count": len(sliced),
        "total_available": len(all_readings),
        "page": page,
        "page_size": effective_size,
    }


@router.get("/alerts")
def get_alerts(severity: Optional[str] = Query(None)):
    alerts = _generate_alerts(15)
    if severity:
        alerts = [a for a in alerts if a["severity"] == severity.upper()]
    return {"data": alerts, "count": len(alerts)}
