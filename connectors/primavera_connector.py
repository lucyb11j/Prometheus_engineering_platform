from typing import Any

from connectors.base_connector import BaseConnector


class PrimaveraConnector(BaseConnector):
    """
    Conector para Primavera P6.
    
    Responsabilidad ÚNICA: obtener datos de cronogramas y actividades.
    NO persiste datos - eso lo hace IngestionService.
    """

    def __init__(self, base_url: str | None = None, verify_ssl: bool = True):
        super().__init__(base_url, verify_ssl)
        self.prefix = "/api/v1/primavera"

    def fetch_activities(
        self,
        project_id: str | None = None,
        wbs_code: str | None = None,
        include_milestones: bool = True,
    ) -> list[dict[str, Any]]:
        params = {"include_milestones": include_milestones}
        if project_id:
            params["project_id"] = project_id
        if wbs_code:
            params["wbs_code"] = wbs_code
        return self.fetch(f"{self.prefix}/activities", params)

    def fetch_projects(self) -> list[dict[str, Any]]:
        return self.fetch(f"{self.prefix}/projects")

    def fetch_milestones(self, project_id: str | None = None) -> list[dict[str, Any]]:
        params = {}
        if project_id:
            params["project_id"] = project_id
        return self.fetch(f"{self.prefix}/milestones", params)

    def fetch_locations(self) -> list[dict[str, Any]]:
        return self.fetch(f"{self.prefix}/locations")

    def fetch_risks(self, project_id: str | None = None) -> list[dict[str, Any]]:
        params = {}
        if project_id:
            params["project_id"] = project_id
        return self.fetch(f"{self.prefix}/risks", params)
