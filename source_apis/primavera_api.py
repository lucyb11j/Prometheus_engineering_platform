import random
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/v1/primavera", tags=["Primavera P6"])

random.seed(42)

PROJECT_NAMES = [
    "Lima Highway Expansion", "Copper Plant Upgrade", "Solar Farm Phase 2",
    "Water Treatment Modernization", "Port Terminal Extension", "Railway Bridge",
    "Hospital Wing Construction", "Airport Runway Rehabilitation", "Dam Spillway Repair",
    "Power Grid Interconnection", "Gas Compression Station", "Mining Pit Expansion",
    "Industrial Park Infrastructure", "Desalination Unit", "Wind Turbine Array",
]
WBS_ELEMENTS = [
    "Engineering & Design", "Procurement", "Civil Works", "Structural",
    "Mechanical Installation", "Electrical Systems", "Instrumentation",
    "Piping", "Insulation", "Commissioning", "Safety Systems", "Quality Control",
]
ACTIVITY_TEMPLATES = {
    "Engineering & Design": ["Site survey", "Topographic study", "Geotechnical investigation", "Detail engineering", "3D modeling", "Drawing review"],
    "Procurement": ["Material requisition", "Bid evaluation", "Purchase order", "Expediting", "Inspection at source", "Transport"],
    "Civil Works": ["Excavation", "Foundation piling", "Concrete pouring", "Backfilling", "Road construction", "Drainage installation"],
    "Structural": ["Steel erection", "Concrete structure", "Roof installation", "Floor slab", "Wall panels", "Stairway fabrication"],
    "Mechanical Installation": ["Equipment setting", "Pump installation", "Compressor alignment", "Heat exchanger assembly", "Vessel installation", "Crane operation"],
    "Electrical Systems": ["Cable tray installation", "Transformer setup", "Switchgear installation", "Lighting system", "Grounding system", "Motor control center"],
    "Instrumentation": ["Field instrument installation", "DCS configuration", "Control valve calibration", "Loop testing", "SIS programming", "Analyzer setup"],
    "Piping": ["Pipe rack construction", "Welding & NDE", "Hydrotest", "Flange management", "Insulation & painting", "Pipe support installation"],
    "Commissioning": ["Pre-commissioning checks", "System turnover", "Cold commissioning", "Hot commissioning", "Performance test", "Punch list closure"],
    "Safety Systems": ["Fire protection installation", "Gas detection setup", "Emergency shutdown test", "Safety audit", "Hazard assessment", "Permit to work system"],
}

_projects_cache: list[dict] = []
_activities_cache: dict[str, list[dict]] = {}
_locations_cache: list[dict] = []
_risks_cache: list[dict] = []

LOCATION_DATA = [
    ("LOC001", "Peru", "Lima", "Lima", "Sede Central Lima"),
    ("LOC002", "Peru", "Cusco", "Cusco", "Proyecto Mina Cusco"),
    ("LOC003", "Chile", "Antofagasta", "Antofagasta", "Planta Desaladora ANF"),
    ("LOC004", "Colombia", "Antioquia", "Medellín", "Túnel Antioquia"),
    ("LOC005", "Argentina", "Neuquén", "Añelo", "Yacimiento Vaca Muerta"),
    ("LOC006", "Peru", "Arequipa", "Arequipa", "Ampliación Aeropuerto AQP"),
    ("LOC007", "Ecuador", "Orellana", "Coca", "Bloque Amazonas"),
    ("LOC008", "Chile", "Santiago", "Santiago", "Edificio Corporativo Costanera"),
    ("LOC009", "Peru", "Piura", "Piura", "Terminal Portuario Norte"),
    ("LOC010", "Brazil", "São Paulo", "São Paulo", "Planta Industrial SP"),
]

RISK_CATALOG = [
    ("RSK001", "Geotechnical Failure", "Technical", "Landslide or geological instability"),
    ("RSK002", "Budget Overrun", "Financial", "Project execution exceeds approved budget"),
    ("RSK003", "Schedule Delay", "Schedule", "Critical path activities behind plan"),
    ("RSK004", "Equipment Breakdown", "Operational", "Unexpected failure of heavy equipment"),
    ("RSK005", "Labor Shortage", "Workforce", "Insufficient skilled labor available"),
    ("RSK006", "Supply Chain Disruption", "Procurement", "Delay in material or part delivery"),
    ("RSK007", "Environmental Incident", "Regulatory", "Spill, emission or permit violation"),
    ("RSK008", "Safety Accident", "HSE", "Personal injury or HSE non-compliance"),
]


def _generate_locations() -> list[dict]:
    global _locations_cache
    if _locations_cache:
        return _locations_cache
    for lid, country, region, city, site in LOCATION_DATA:
        _locations_cache.append({
            "location_id": lid,
            "country": country,
            "region": region,
            "city": city,
            "site_name": site,
        })
    return _locations_cache


def _generate_projects(count: int = 10) -> list[dict]:
    global _projects_cache
    if _projects_cache:
        return _projects_cache
    locations = _generate_locations()
    for i in range(1, count + 1):
        start = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 365))
        duration = random.randint(180, 730)
        end = start + timedelta(days=duration)
        _projects_cache.append({
            "project_id": f"P6-PRJ{i:03d}",
            "project_name": PROJECT_NAMES[(i - 1) % len(PROJECT_NAMES)],
            "project_type": random.choice(["Infrastructure", "Industrial", "Energy", "Mining"]),
            "location_id": locations[(i - 1) % len(locations)]["location_id"],
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": end.strftime("%Y-%m-%d"),
            "baseline_budget": str(random.randint(500000, 8000000)),
            "status": random.choice(["Active", "Active", "Active", "On Hold", "Completed"]),
            "percent_complete": str(round(random.uniform(5, 95), 1)),
        })
    return _projects_cache


def _generate_risks(count: int = 40) -> list[dict]:
    global _risks_cache
    if _risks_cache:
        return _risks_cache
    projects = _generate_projects(10)
    for i in range(1, count + 1):
        proj = random.choice(projects)
        r_id, r_name, r_cat, r_desc = random.choice(RISK_CATALOG)
        prob = round(random.uniform(0.1, 0.9), 2)
        sev = random.randint(1, 10)
        risk_date = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 545))
        _risks_cache.append({
            "risk_event_id": f"REVT{i:04d}",
            "risk_id": r_id,
            "risk_name": r_name,
            "risk_category": r_cat,
            "risk_description": r_desc,
            "project_id": proj["project_id"],
            "probability": str(prob),
            "severity_score": str(sev),
            "impact_cost": str(round(random.uniform(10000, 500000), 2)),
            "impact_days": str(random.randint(2, 90)),
            "risk_date": risk_date.strftime("%Y-%m-%d"),
        })
    return _risks_cache


def _generate_activities(project: dict) -> list[dict]:
    pid = project["project_id"]
    if pid in _activities_cache:
        return _activities_cache[pid]
    activities = []
    p_start = datetime.fromisoformat(project["start_date"])
    p_end = datetime.fromisoformat(project["end_date"])
    total_days = (p_end - p_start).days
    act_id_counter = 1
    predecessors = []
    for wbs in WBS_ELEMENTS:
        templates = ACTIVITY_TEMPLATES.get(wbs, ["Generic activity"])
        num_acts = random.randint(2, 4)
        for j in range(min(num_acts, len(templates))):
            act_start_offset = int(total_days * (act_id_counter - 1) / 40)
            act_start = p_start + timedelta(days=act_start_offset)
            act_duration = random.randint(5, 60)
            act_end = act_start + timedelta(days=act_duration)
            actual_start = act_start + timedelta(days=random.randint(-2, 5)) if random.random() > 0.3 else None
            pct = round(random.uniform(0, 100), 1) if actual_start else 0
            actual_end = act_end + timedelta(days=random.randint(-3, 10)) if pct == 100 else None
            pred = random.sample(predecessors, min(2, len(predecessors))) if predecessors else []
            is_milestone = random.random() < 0.1
            activities.append({
                "project_id": pid,
                "activity_id": f"{pid}-ACT{act_id_counter:03d}",
                "activity_name": templates[j],
                "wbs_code": f"{WBS_ELEMENTS.index(wbs)+1}.{j+1}",
                "duration_days": "0" if is_milestone else str(act_duration),
                "planned_start": act_start.strftime("%Y-%m-%d"),
                "planned_finish": act_end.strftime("%Y-%m-%d"),
                "actual_start": actual_start.strftime("%Y-%m-%d") if actual_start else "",
                "actual_finish": actual_end.strftime("%Y-%m-%d") if actual_end else "",
                "pct_complete": "100.0" if is_milestone else str(pct),
                "predecessor_ids": ",".join(pred),
                "is_milestone": "TRUE" if is_milestone else "FALSE",
            })
            predecessors.append(f"{pid}-ACT{act_id_counter:03d}")
            act_id_counter += 1
    _activities_cache[pid] = activities
    return activities


def _generate_milestones(project: dict) -> list[dict]:
    activities = _generate_activities(project)
    return [a for a in activities if a["is_milestone"] == "TRUE"]


@router.on_event("startup")
def startup():
    _generate_locations()
    _generate_projects(10)
    for proj in _projects_cache:
        _generate_activities(proj)
    _generate_risks(40)


@router.get("/locations")
def get_locations():
    locs = _generate_locations()
    return {"data": locs, "count": len(locs)}


@router.get("/risks")
def get_risks(project_id: Optional[str] = Query(None)):
    risks = _generate_risks(40)
    if project_id:
        risks = [r for r in risks if r["project_id"] == project_id]
    return {"data": risks, "count": len(risks)}


@router.get("/projects")
def get_projects():
    return {"data": _projects_cache, "count": len(_projects_cache)}


@router.get("/activities")
def get_activities(
    project_id: Optional[str] = Query(None),
    wbs_code: Optional[str] = Query(None),
    include_milestones: bool = Query(default=True),
):
    all_activities = []
    projects = _projects_cache if not project_id else [p for p in _projects_cache if p["project_id"] == project_id]
    for proj in projects:
        acts = _generate_activities(proj)
        if wbs_code:
            acts = [a for a in acts if a["wbs_code"].startswith(wbs_code)]
        if not include_milestones:
            acts = [a for a in acts if a["is_milestone"] != "TRUE"]
        all_activities.extend(acts)
    return {"data": all_activities, "count": len(all_activities)}


@router.get("/milestones")
def get_milestones(project_id: Optional[str] = Query(None)):
    all_milestones = []
    projects = _projects_cache if not project_id else [p for p in _projects_cache if p["project_id"] == project_id]
    for proj in projects:
        all_milestones.extend(_generate_milestones(proj))
    return {"data": all_milestones, "count": len(all_milestones)}
