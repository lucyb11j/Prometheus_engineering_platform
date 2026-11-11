import random
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/procurement", tags=["Procurement"])

random.seed(42)

CONTRACT_TYPES = ["FIXED_PRICE", "TIME_AND_MATERIAL", "COST_REIMBURSABLE", "LUMP_SUM", "UNIT_PRICE"]
CONTRACT_STATUSES = ["ACTIVE", "COMPLETED", "PENDING", "TERMINATED", "SUSPENDED"]
TENDER_STATUSES = ["OPEN", "EVALUATION", "AWARDED", "CLOSED", "CANCELLED"]
DELIVERY_STATUSES = ["DELIVERED", "IN_TRANSIT", "PENDING", "DELAYED", "PARTIAL"]
VENDOR_NAMES = [
    "Cementos del Sur", "Industrial Services SAC", "Constructora ABC", "Transportes Rápidos",
    "Equipos Pesados EIRL", "Consultoría Técnica", "Ingeniería & Obras", "Materiales Premium",
    "Logística Integral", "Grupo Ferretero", "Minería Supply", "Energía Total",
    "Servicios Generales", "Maquinarias del Norte", "Construcciones Unidas",
    "Proveedora Industrial", "Distribuidora del Oeste", "Tecnología Aplicada",
    "Seguridad Integral", "Mantenimiento Expert",
]
MATERIALS = [
    "Structural steel beams", "Portland cement", "Ready-mix concrete", "Rebar #4 and #5",
    "PVC pipes 6-inch", "Electrical cable 4/0", "Transformer 500kVA", "Control valves",
    "Ball bearings", "Hydraulic hoses", "Safety helmets", "Fire extinguishers",
    "Diesel fuel", "Lubricating oil", "Air filters", "Welding electrodes",
]

_contracts_cache: list[dict] = []
_tenders_cache: list[dict] = []
_deliveries_cache: list[dict] = []
_vendors_cache: list[dict] = []

VENDOR_CATEGORIES = ["Materials", "Services", "Equipment Rental", "Transport", "Consulting", "Technology"]
VENDOR_COUNTRIES = ["Peru", "Chile", "Colombia", "Brazil", "Argentina", "Ecuador"]


def _generate_vendors() -> list[dict]:
    global _vendors_cache
    if _vendors_cache:
        return _vendors_cache
    for i, name in enumerate(VENDOR_NAMES, 1):
        _vendors_cache.append({
            "vendor_id": f"VEN{i:03d}",
            "vendor_name": name,
            "category": VENDOR_CATEGORIES[(i - 1) % len(VENDOR_CATEGORIES)],
            "country": VENDOR_COUNTRIES[(i - 1) % len(VENDOR_COUNTRIES)],
        })
    return _vendors_cache


def _generate_contracts(count: int = 50) -> list[dict]:
    global _contracts_cache
    if _contracts_cache:
        return _contracts_cache
    projects = [f"P6-PRJ{i:03d}" for i in range(1, 11)]
    for i in range(1, count + 1):
        start = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 400))
        duration = random.randint(30, 365)
        end = start + timedelta(days=duration)
        total = round(random.uniform(10000, 1500000), 2)
        paid_pct = random.uniform(0, 100) if random.random() > 0.3 else 0
        _contracts_cache.append({
            "contract_id": f"CTR{i:04d}",
            "vendor_id": f"VEN{random.randint(1, 20):03d}",
            "project_id": random.choice(projects),
            "contract_type": random.choice(CONTRACT_TYPES),
            "total_amount": str(total),
            "paid_amount": str(round(total * paid_pct / 100, 2)),
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": end.strftime("%Y-%m-%d"),
            "status": random.choice(CONTRACT_STATUSES),
            "description": random.choice(MATERIALS),
            "payment_terms": random.choice(["NET_30", "NET_60", "NET_90", "MILESTONE_BASED"]),
        })
    return _contracts_cache


def _generate_tenders(count: int = 30) -> list[dict]:
    global _tenders_cache
    if _tenders_cache:
        return _tenders_cache
    projects = [f"P6-PRJ{i:03d}" for i in range(1, 11)]
    for i in range(1, count + 1):
        open_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 500))
        close_date = open_date + timedelta(days=random.randint(15, 60))
        award_date = close_date + timedelta(days=random.randint(10, 30)) if random.random() > 0.4 else None
        _tenders_cache.append({
            "tender_id": f"TND{i:04d}",
            "project_id": random.choice(projects),
            "tender_name": f"Tender for {random.choice(MATERIALS)}",
            "open_date": open_date.strftime("%Y-%m-%d"),
            "close_date": close_date.strftime("%Y-%m-%d"),
            "award_date": award_date.strftime("%Y-%m-%d") if award_date else "",
            "status": random.choice(TENDER_STATUSES),
            "estimated_value": str(round(random.uniform(50000, 800000), 2)),
            "bidders_count": str(random.randint(3, 8)),
            "awarded_vendor": f"VEN{random.randint(1, 20):03d}" if award_date else "",
        })
    return _tenders_cache


def _generate_deliveries(count: int = 80) -> list[dict]:
    global _deliveries_cache
    if _deliveries_cache:
        return _deliveries_cache
    contracts = _generate_contracts()
    for i in range(1, count + 1):
        contract = random.choice(contracts)
        order_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 500))
        expected = order_date + timedelta(days=random.randint(7, 60))
        actual = expected + timedelta(days=random.randint(-5, 15)) if random.random() > 0.3 else None
        status = random.choice(DELIVERY_STATUSES)
        _deliveries_cache.append({
            "delivery_id": f"DLV{i:04d}",
            "contract_id": contract["contract_id"],
            "vendor_id": contract["vendor_id"],
            "project_id": contract["project_id"],
            "material": random.choice(MATERIALS),
            "quantity": str(random.randint(1, 500)),
            "unit": random.choice(["kg", "m", "m³", "units", "liters", "tons"]),
            "order_date": order_date.strftime("%Y-%m-%d"),
            "expected_date": expected.strftime("%Y-%m-%d"),
            "actual_date": actual.strftime("%Y-%m-%d") if actual else "",
            "status": status,
            "inspection_status": random.choice(["APPROVED", "PENDING", "REJECTED"]) if status == "DELIVERED" else "N/A",
        })
    return _deliveries_cache


@router.on_event("startup")
def startup():
    _generate_vendors()
    _generate_contracts(50)
    _generate_tenders(30)
    _generate_deliveries(80)


@router.get("/vendors")
def get_vendors():
    vendors = _generate_vendors()
    return {"data": vendors, "count": len(vendors)}


@router.get("/contracts")
def get_contracts(
    project_id: Optional[str] = Query(None),
    vendor_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(default=50, le=500),
):
    ctrs = _contracts_cache
    if project_id:
        ctrs = [c for c in ctrs if c["project_id"] == project_id]
    if vendor_id:
        ctrs = [c for c in ctrs if c["vendor_id"] == vendor_id]
    if status:
        ctrs = [c for c in ctrs if c["status"] == status.upper()]
    return {"data": ctrs[:limit], "count": len(ctrs[:limit])}


@router.get("/tenders")
def get_tenders(
    project_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(default=30, le=200),
):
    tnds = _tenders_cache
    if project_id:
        tnds = [t for t in tnds if t["project_id"] == project_id]
    if status:
        tnds = [t for t in tnds if t["status"] == status.upper()]
    return {"data": tnds[:limit], "count": len(tnds[:limit])}


@router.get("/deliveries")
def get_deliveries(
    contract_id: Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(default=80, le=500),
):
    dlvs = _deliveries_cache
    if contract_id:
        dlvs = [d for d in dlvs if d["contract_id"] == contract_id]
    if project_id:
        dlvs = [d for d in dlvs if d["project_id"] == project_id]
    if status:
        dlvs = [d for d in dlvs if d["status"] == status.upper()]
    return {"data": dlvs[:limit], "count": len(dlvs[:limit])}
