import random
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/hr", tags=["Human Resources"])

random.seed(42)

DEPARTMENTS = ["Engineering", "Maintenance", "Operations", "Finance", "Procurement", "Safety", "Quality", "Planning", "HR", "IT"]
POSITIONS = [
    "Project Engineer", "Maintenance Supervisor", "Operator", "Analyst", "Manager",
    "Coordinator", "Inspector", "Director", "Technician", "Specialist",
    "Superintendent", "Lead Engineer", "Safety Officer", "Quality Inspector", "Planner",
]
FIRST_NAMES = [
    "Carlos", "Ana", "Luis", "María", "José", "Rosa", "Juan", "Carmen", "Pedro", "Elena",
    "Diego", "Sofía", "Miguel", "Laura", "Andrés", "Valentina", "Jorge", "Patricia", "Ricardo", "Diana",
    "Fernando", "Gabriela", "Sergio", "Claudia", "Pablo", "Mónica", "Hugo", "Verónica", "Oscar", "Silvia",
    "Raúl", "Adriana", "Mario", "Isabel", "Javier", "Andrea", "Gustavo", "Liliana", "Alberto", "Teresa",
]
LAST_NAMES = [
    "Ramos", "Torres", "García", "Martínez", "López", "Rodríguez", "Pérez", "González", "Hernández", "Díaz",
    "Silva", "Vargas", "Castillo", "Romero", "Moreno", "Álvarez", "Morales", "Ortiz", "Chávez", "Reyes",
    "Gutiérrez", "Castro", "Medina", "Soto", "Rivas", "Cruz", "Ortega", "Flores", "Núñez", "Mendoza",
]

_employees_cache: list[dict] = []
_payroll_cache: list[dict] = []
_attendance_cache: list[dict] = []


def _generate_employees(count: int = 100) -> list[dict]:
    global _employees_cache
    if _employees_cache:
        return _employees_cache
    for i in range(1, count + 1):
        fn = random.choice(FIRST_NAMES)
        ln = random.choice(LAST_NAMES)
        hire_date = datetime(2018, 1, 1) + timedelta(days=random.randint(0, 2500))
        salary_base = random.randint(3000, 15000)
        _employees_cache.append({
            "employee_id": f"HR-EMP{i:03d}",
            "full_name": f"{fn} {ln}",
            "department": random.choice(DEPARTMENTS),
            "position": random.choice(POSITIONS),
            "hire_date": hire_date.strftime("%Y-%m-%d"),
            "salary": str(salary_base),
            "employment_type": random.choice(["FULL_TIME", "FULL_TIME", "FULL_TIME", "CONTRACT", "PART_TIME"]),
            "status": random.choice(["ACTIVE", "ACTIVE", "ACTIVE", "ON_LEAVE", "TERMINATED"]),
            "location": random.choice(["Lima Office", "Site A", "Site B", "Remote", "Regional Office"]),
        })
    return _employees_cache


def _generate_payroll(count: int = 500) -> list[dict]:
    global _payroll_cache
    if _payroll_cache:
        return _payroll_cache
    employees = _generate_employees()
    for i in range(1, count + 1):
        emp = random.choice(employees)
        pay_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        base_salary = float(emp["salary"])
        overtime = round(random.uniform(0, 40), 1)
        bonus = round(random.uniform(0, base_salary * 0.2), 2) if random.random() > 0.7 else 0
        deductions = round(base_salary * random.uniform(0.1, 0.25), 2)
        _payroll_cache.append({
            "payroll_id": f"PAY{i:05d}",
            "employee_id": emp["employee_id"],
            "pay_period": pay_date.strftime("%Y-%m"),
            "base_salary": str(base_salary),
            "overtime_hours": str(overtime),
            "overtime_pay": str(round(overtime * (base_salary / 2080) * 1.5, 2)),
            "bonus": str(bonus),
            "deductions": str(deductions),
            "net_pay": str(round(base_salary + bonus - deductions, 2)),
            "payment_date": pay_date.strftime("%Y-%m-%d"),
        })
    return _payroll_cache


def _generate_attendance(count: int = 1000) -> list[dict]:
    global _attendance_cache
    if _attendance_cache:
        return _attendance_cache
    employees = _generate_employees()
    projects = [f"P6-PRJ{i:03d}" for i in range(1, 11)]
    for i in range(1, count + 1):
        emp = random.choice(employees)
        att_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        hours = round(random.uniform(4, 10), 1)
        overtime = round(random.uniform(0, 4), 1) if random.random() > 0.8 else 0
        _attendance_cache.append({
            "attendance_id": f"ATT{i:05d}",
            "employee_id": emp["employee_id"],
            "project_id": random.choice(projects),
            "attendance_date": att_date.strftime("%Y-%m-%d"),
            "hours_worked": str(hours),
            "overtime_hours": str(overtime),
            "productivity_score": str(round(random.uniform(0.65, 1.0), 2)),
            "status": random.choice(["PRESENT", "PRESENT", "PRESENT", "ABSENT", "HALF_DAY", "ON_LEAVE"]),
            "check_in": f"0{random.randint(6, 9)}:{random.randint(0, 59):02d}",
            "check_out": f"{random.randint(16, 20)}:{random.randint(0, 59):02d}",
            "location": random.choice(["Lima Office", "Site A", "Site B", "Remote"]),
        })
    return _attendance_cache


@router.on_event("startup")
def startup():
    _generate_employees(100)
    _generate_payroll(500)
    _generate_attendance(1000)


@router.get("/employees")
def get_employees(
    department: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(default=100, le=1000),
):
    emps = _employees_cache
    if department:
        emps = [e for e in emps if e["department"] == department]
    if status:
        emps = [e for e in emps if e["status"] == status.upper()]
    return {"data": emps[:limit], "count": len(emps[:limit])}


@router.get("/payroll")
def get_payroll(
    employee_id: Optional[str] = Query(None),
    pay_period: Optional[str] = Query(None),
    limit: int = Query(default=500, le=5000),
):
    payroll = _payroll_cache
    if employee_id:
        payroll = [p for p in payroll if p["employee_id"] == employee_id]
    if pay_period:
        payroll = [p for p in payroll if p["pay_period"] == pay_period]
    return {"data": payroll[:limit], "count": len(payroll[:limit])}


@router.get("/attendance")
def get_attendance(
    employee_id: Optional[str] = Query(None),
    date_from: Optional[str] = Query(default="2025-01-01"),
    date_to: Optional[str] = Query(default="2026-12-31"),
    limit: int = Query(default=1000, le=5000),
):
    att = _attendance_cache
    if employee_id:
        att = [a for a in att if a["employee_id"] == employee_id]
    att = [a for a in att if date_from <= a["attendance_date"] <= date_to]
    return {"data": att[:limit], "count": len(att[:limit])}
