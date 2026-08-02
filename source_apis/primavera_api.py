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


def _generate_projects(count: int = 10) -> list[dict]:
    global _projects_cache
    if _projects_cache:
        return _projects_cache
    for i in range(1, count + 1):
        start = datetime(2025, 1, 1) + timedelta(days=random.randint(0, 365))
        duration = random.randint(180, 730)
        end = start + timedelta(days=duration)
        _projects_cache.append({
            "project_id": f"P6-PRJ{i:03d}",
            "project_name": random.choice(PROJECT_NAMES),
            "project_type": random.choice(["Infrastructure", "Industrial", "Energy", "Mining"]),
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": end.strftime("%Y-%m-%d"),
            "baseline_budget": str(random.randint(500000, 8000000)),
            "status": random.choice(["Active", "Active", "Active", "On Hold", "Completed"]),
            "percent_complete": str(round(random.uniform(5, 95), 1)),
        })
    return _projects_cache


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
    _generate_projects(10)
    for proj in _projects_cache:
        _generate_activities(proj)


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
