import React, { useEffect, useState } from "react";
import { apiRequest } from "../../api/client";
import { ProjectDashboardOut } from "../../types/api";

let cachedProjects: ProjectDashboardOut[] | null = null;

interface ProjectSelectProps {
  value: string;
  onChange: (projectId: string) => void;
  allLabel?: string;
  maxWidth?: number;
}

export const ProjectSelect: React.FC<ProjectSelectProps> = ({
  value,
  onChange,
  allLabel = "Todos los proyectos",
  maxWidth = 260,
}) => {
  const [projects, setProjects] = useState<ProjectDashboardOut[]>(cachedProjects || []);

  useEffect(() => {
    if (cachedProjects) return;
    let active = true;
    apiRequest<ProjectDashboardOut[]>("/analytics/projects")
      .then((list) => {
        cachedProjects = list;
        if (active) setProjects(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  return (
    <select
      className="select"
      style={{ maxWidth }}
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="">{allLabel}</option>
      {projects.map((p) => (
        <option key={p.project_id} value={p.project_id}>
          {p.project_id} — {p.project_name}
        </option>
      ))}
    </select>
  );
};

