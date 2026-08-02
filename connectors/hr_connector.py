from typing import Any

from connectors.base_connector import BaseConnector


class HrConnector(BaseConnector):
    """
    Conector para el sistema de Recursos Humanos.
    
    Responsabilidad ÚNICA: obtener datos de empleados y nómina.
    NO persiste datos - eso lo hace IngestionService.
    """

    def __init__(self, base_url: str | None = None, verify_ssl: bool = True):
        super().__init__(base_url, verify_ssl)
        self.prefix = "/api/v1/hr"

    def fetch_employees(
        self,
        department: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if department:
            params["department"] = department
        if status:
            params["status"] = status
        return self.fetch(f"{self.prefix}/employees", params)

    def fetch_payroll(
        self,
        employee_id: str | None = None,
        pay_period: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if employee_id:
            params["employee_id"] = employee_id
        if pay_period:
            params["pay_period"] = pay_period
        return self.fetch(f"{self.prefix}/payroll", params)

    def fetch_attendance(
        self,
        employee_id: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> list[dict[str, Any]]:
        params = {}
        if employee_id:
            params["employee_id"] = employee_id
        if date_from:
            params["date_from"] = date_from
        if date_to:
            params["date_to"] = date_to
        return self.fetch(f"{self.prefix}/attendance", params)

    def fetch_hr_combined(self) -> list[dict[str, Any]]:
        """Obtiene empleados y payroll combinados para staging."""
        employees = self.fetch_employees()
        payroll = self.fetch_payroll()
        emp_map = {e["employee_id"]: e for e in employees}
        records = []
        for p in payroll:
            emp = emp_map.get(p["employee_id"], {})
            records.append({
                "employee_id": p.get("employee_id", ""),
                "full_name": emp.get("full_name", ""),
                "department": emp.get("department", ""),
                "position": emp.get("position", ""),
                "hire_date": emp.get("hire_date", ""),
                "salary": p.get("base_salary", ""),
                "hours_worked": "",
                "overtime_hours": p.get("overtime_hours", ""),
                "attendance_date": p.get("payment_date", ""),
            })
        return records
