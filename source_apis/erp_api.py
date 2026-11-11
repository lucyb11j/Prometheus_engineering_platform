import random
import uuid
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/erp", tags=["ERP"])

random.seed(42)

TRANSACTION_TYPES = ["PURCHASE_ORDER", "INVOICE", "PAYMENT", "BUDGET_ALLOCATION", "COST_TRANSFER", "JOURNAL_ENTRY"]
COST_CENTERS = [
    "CC-CONSTRUCTION", "CC-PROCUREMENT", "CC-MAINTENANCE", "CC-OPERATIONS",
    "CC-ENGINEERING", "CC-SAFETY", "CC-ADMIN", "CC-LOGISTICS", "CC-QUALITY", "CC-HR",
]
CURRENCIES = ["USD", "PEN", "CLP", "COP", "BRL", "ARS"]
DESCRIPTIONS = [
    "Structural steel procurement", "Concrete supply contract", "Heavy equipment rental",
    "Electrical materials", "Piping and fittings", "Safety equipment purchase",
    "Consulting services", "Transportation services", "Laboratory testing",
    "Insurance premium", "Permit fees", "Site preparation", "Demolition services",
    "Water supply infrastructure", "Temporary facilities", "Waste management",
    "Surveying services", "Environmental assessment", "Security services",
    "IT infrastructure", "Software licenses", "Training programs",
]

_transactions_cache: list[dict] = []
_purchase_orders_cache: list[dict] = []
_invoices_cache: list[dict] = []


def _generate_transactions(count: int = 200) -> list[dict]:
    global _transactions_cache
    if _transactions_cache:
        return _transactions_cache
    projects = [f"P6-PRJ{i:03d}" for i in range(1, 11)]
    vendors = [f"VEN{i:03d}" for i in range(1, 21)]
    for i in range(1, count + 1):
        tx_type = random.choice(TRANSACTION_TYPES)
        amount = round(random.uniform(500, 500000), 2)
        planned_amount = round(amount * random.uniform(0.85, 1.15), 2)
        tx_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        _transactions_cache.append({
            "transaction_id": f"TXN{i:05d}",
            "transaction_type": tx_type,
            "project_id": random.choice(projects),
            "vendor_id": random.choice(vendors),
            "planned_amount": str(planned_amount),
            "amount": str(amount),
            "currency": random.choice(CURRENCIES),
            "transaction_date": tx_date.strftime("%Y-%m-%d"),
            "cost_center": random.choice(COST_CENTERS),
            "description": random.choice(DESCRIPTIONS),
            "status": random.choice(["APPROVED", "APPROVED", "APPROVED", "PENDING", "REJECTED"]),
        })
    return _transactions_cache


def _generate_purchase_orders(count: int = 80) -> list[dict]:
    global _purchase_orders_cache
    if _purchase_orders_cache:
        return _purchase_orders_cache
    vendors = [f"VEN{i:03d}" for i in range(1, 21)]
    projects = [f"P6-PRJ{i:03d}" for i in range(1, 11)]
    for i in range(1, count + 1):
        order_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        delivery_date = order_date + timedelta(days=random.randint(7, 90))
        _purchase_orders_cache.append({
            "po_id": f"PO{i:05d}",
            "vendor_id": random.choice(vendors),
            "project_id": random.choice(projects),
            "order_date": order_date.strftime("%Y-%m-%d"),
            "expected_delivery": delivery_date.strftime("%Y-%m-%d"),
            "actual_delivery": (delivery_date + timedelta(days=random.randint(-3, 15))).strftime("%Y-%m-%d") if random.random() > 0.3 else "",
            "total_amount": str(round(random.uniform(1000, 200000), 2)),
            "currency": random.choice(CURRENCIES),
            "status": random.choice(["OPEN", "PARTIALLY_RECEIVED", "CLOSED", "CANCELLED"]),
            "items_count": str(random.randint(1, 25)),
        })
    return _purchase_orders_cache


def _generate_invoices(count: int = 100) -> list[dict]:
    global _invoices_cache
    if _invoices_cache:
        return _invoices_cache
    vendors = [f"VEN{i:03d}" for i in range(1, 21)]
    projects = [f"P6-PRJ{i:03d}" for i in range(1, 11)]
    for i in range(1, count + 1):
        inv_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        due_date = inv_date + timedelta(days=random.randint(15, 90))
        _invoices_cache.append({
            "invoice_id": f"INV{i:05d}",
            "vendor_id": random.choice(vendors),
            "project_id": random.choice(projects),
            "invoice_date": inv_date.strftime("%Y-%m-%d"),
            "due_date": due_date.strftime("%Y-%m-%d"),
            "amount": str(round(random.uniform(500, 300000), 2)),
            "tax_amount": str(round(random.uniform(50, 50000), 2)),
            "currency": random.choice(CURRENCIES),
            "status": random.choice(["PENDING", "APPROVED", "PAID", "OVERDUE"]),
            "payment_terms": random.choice(["NET_30", "NET_60", "NET_90", "COD"]),
        })
    return _invoices_cache


@router.on_event("startup")
def startup():
    _generate_transactions(200)
    _generate_purchase_orders(80)
    _generate_invoices(100)


@router.get("/transactions")
def get_transactions(
    project_id: Optional[str] = Query(None),
    transaction_type: Optional[str] = Query(None),
    date_from: Optional[str] = Query(default="2025-01-01"),
    date_to: Optional[str] = Query(default="2026-12-31"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=200, ge=1, le=2000),
    limit: Optional[int] = Query(default=None, ge=1, le=2000),
):
    txns = _transactions_cache
    if project_id:
        txns = [t for t in txns if t["project_id"] == project_id]
    if transaction_type:
        txns = [t for t in txns if t["transaction_type"] == transaction_type.upper()]
    txns = [t for t in txns if date_from <= t["transaction_date"] <= date_to]
    effective_size = limit if limit is not None else page_size
    start_idx = (page - 1) * effective_size
    end_idx = start_idx + effective_size
    sliced = txns[start_idx:end_idx]
    return {
        "data": sliced,
        "count": len(sliced),
        "total_available": len(txns),
        "page": page,
        "page_size": effective_size,
    }


@router.get("/purchase_orders")
def get_purchase_orders(
    project_id: Optional[str] = Query(None),
    vendor_id: Optional[str] = Query(None),
    limit: int = Query(default=80, le=1000),
):
    pos = _generate_purchase_orders(80)
    if project_id:
        pos = [p for p in pos if p["project_id"] == project_id]
    if vendor_id:
        pos = [p for p in pos if p["vendor_id"] == vendor_id]
    return {"data": pos[:limit], "count": len(pos[:limit])}


@router.get("/invoices")
def get_invoices(
    project_id: Optional[str] = Query(None),
    vendor_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(default=100, le=1000),
):
    invs = _generate_invoices(100)
    if project_id:
        invs = [i for i in invs if i["project_id"] == project_id]
    if vendor_id:
        invs = [i for i in invs if i["vendor_id"] == vendor_id]
    if status:
        invs = [i for i in invs if i["status"] == status.upper()]
    return {"data": invs[:limit], "count": len(invs[:limit])}
