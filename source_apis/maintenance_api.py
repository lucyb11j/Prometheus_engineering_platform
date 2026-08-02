import random
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/maintenance", tags=["Maintenance"])

random.seed(42)

EQUIPMENT_NAMES = [
    "CAT 320 Excavator", "Liebherr LTM 1100", "CAT D6T Bulldozer", "CAT 966M Loader",
    "Volvo A40G Dump Truck", "Schwing S36X Concrete Mixer", "Caterpillar C15 Generator",
    "Miller XMT 350 Welding Machine", "Atlas Copco ROC D7 Drill", "Bomag BW216 Compactor",
    "Komatsu PC200 Excavator", "Grove GMK3050 Crane", "CAT 773E Dump Truck",
    "Putzmeister P715 Concrete Pump", "Cummins QSK60 Generator",
]
ORDER_TYPES = ["PREVENTIVE", "CORRECTIVE", "PREDICTIVE", "ROUTINE", "EMERGENCY"]
PRIORITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
STATUSES = ["OPEN", "IN_PROGRESS", "COMPLETED", "ON_HOLD", "CANCELLED"]
FAILURE_MODES = [
    "Hydraulic leak", "Electrical fault", "Wear and tear", "Overheating",
    "Bearing failure", "Seal degradation", "Control system error", "Fuel system blockage",
    "Belt misalignment", "Vibration excess", "Oil contamination", "Coolant loss",
]
SPARE_PARTS = [
    "Hydraulic filter", "Oil filter", "Air filter", "V-belt", "Bearings kit",
    "Seal kit", "Gasket set", "Brake pads", "Cutting teeth", "Wear plates",
    "Electrical relay", "Fuse set", "Hydraulic hose", "Grease cartridges", "Coolant",
]

_orders_cache: list[dict] = []
_equipment_cache: list[dict] = []
_spares_cache: list[dict] = []


def _generate_equipment() -> list[dict]:
    global _equipment_cache
    if _equipment_cache:
        return _equipment_cache
    for i, name in enumerate(EQUIPMENT_NAMES, 1):
        _equipment_cache.append({
            "equipment_id": f"MNT-EQ{i:03d}",
            "equipment_name": name,
            "equipment_type": name.split()[0] if name.split()[0] in ["CAT", "Komatsu", "Volvo", "Liebherr", "Grove"] else "Other",
            "location": random.choice(["Site A - North", "Site A - South", "Site B - East", "Site B - West", "Workshop"]),
            "status": random.choice(["OPERATIONAL", "OPERATIONAL", "OPERATIONAL", "IN_REPAIR", "STANDBY"]),
            "hours_operated": str(random.randint(500, 15000)),
            "last_maintenance": (datetime.now() - timedelta(days=random.randint(1, 90))).strftime("%Y-%m-%d"),
            "next_scheduled": (datetime.now() + timedelta(days=random.randint(5, 60))).strftime("%Y-%m-%d"),
        })
    return _equipment_cache


def _generate_work_orders(count: int = 150) -> list[dict]:
    global _orders_cache
    if _orders_cache:
        return _orders_cache
    equipment = _generate_equipment()
    for i in range(1, count + 1):
        eq = random.choice(equipment)
        order_type = random.choice(ORDER_TYPES)
        created = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        if order_type == "PREVENTIVE":
            downtime = random.randint(1, 5)
            cost = round(random.uniform(200, 1500), 2)
        elif order_type == "CORRECTIVE":
            downtime = random.randint(4, 48)
            cost = round(random.uniform(800, 15000), 2)
        elif order_type == "PREDICTIVE":
            downtime = random.randint(1, 8)
            cost = round(random.uniform(300, 5000), 2)
        elif order_type == "EMERGENCY":
            downtime = random.randint(8, 72)
            cost = round(random.uniform(2000, 30000), 2)
        else:
            downtime = random.randint(1, 3)
            cost = round(random.uniform(100, 800), 2)
        completed = created + timedelta(days=random.randint(0, 14)) if random.random() > 0.2 else None
        status = "COMPLETED" if completed else random.choice(["OPEN", "IN_PROGRESS", "ON_HOLD"])
        _orders_cache.append({
            "equipment_id": eq["equipment_id"],
            "work_order_id": f"WO{i:05d}",
            "order_type": order_type,
            "priority": random.choice(PRIORITIES),
            "status": status,
            "created_date": created.strftime("%Y-%m-%d"),
            "completed_date": completed.strftime("%Y-%m-%d") if completed else "",
            "downtime_hours": str(downtime),
            "cost": str(cost),
            "description": random.choice(FAILURE_MODES) if order_type in ["CORRECTIVE", "EMERGENCY"] else f"Scheduled {order_type.lower()} maintenance",
        })
    return _orders_cache


def _generate_spares(count: int = 100) -> list[dict]:
    global _spares_cache
    if _spares_cache:
        return _spares_cache
    equipment = _generate_equipment()
    for i in range(1, count + 1):
        eq = random.choice(equipment)
        usage_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        _spares_cache.append({
            "spare_id": f"SPR{i:04d}",
            "equipment_id": eq["equipment_id"],
            "part_name": random.choice(SPARE_PARTS),
            "quantity": str(random.randint(1, 20)),
            "unit_cost": str(round(random.uniform(10, 2000), 2)),
            "usage_date": usage_date.strftime("%Y-%m-%d"),
            "work_order_id": f"WO{random.randint(1, 150):05d}",
            "supplier": random.choice(["OEM Direct", "Local Supplier", "Online Marketplace", "Regional Distributor"]),
        })
    return _spares_cache


@router.on_event("startup")
def startup():
    _generate_equipment()
    _generate_work_orders(150)


@router.get("/equipment")
def get_equipment():
    return {"data": _equipment_cache, "count": len(_equipment_cache)}


@router.get("/work_orders")
def get_work_orders(
    equipment_id: Optional[str] = Query(None),
    order_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    limit: int = Query(default=150, le=2000),
):
    orders = _orders_cache
    if equipment_id:
        orders = [o for o in orders if o["equipment_id"] == equipment_id]
    if order_type:
        orders = [o for o in orders if o["order_type"] == order_type.upper()]
    if status:
        orders = [o for o in orders if o["status"] == status.upper()]
    if priority:
        orders = [o for o in orders if o["priority"] == priority.upper()]
    return {"data": orders[:limit], "count": len(orders[:limit])}


@router.get("/spares")
def get_spares(
    equipment_id: Optional[str] = Query(None),
    limit: int = Query(default=100, le=1000),
):
    spares = _spares_cache
    if equipment_id:
        spares = [s for s in spares if s["equipment_id"] == equipment_id]
    return {"data": spares[:limit], "count": len(spares[:limit])}
