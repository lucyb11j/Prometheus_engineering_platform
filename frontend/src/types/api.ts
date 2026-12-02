export type Role = "SuperAdmin" | "Admin" | "Executive" | "Director" | "Analyst" | "Engineer";

export interface ApiResponse<T> {
  success: boolean;
  data: T;
  message: string;
}

export interface TokenData {
  access_token: string;
  refresh_token?: string | null;
  token_type: string;
  expires_in_minutes: number;
  role: Role;
  username: string;
}

export interface UserOut {
  user_id: number;
  username: string;
  email: string;
  full_name: string;
  role: Role;
  organization?: string;
  managed_by?: string | null;
  is_active: boolean;
  mfa_enabled?: boolean;
  allowed_projects?: string[] | null;
  created_at: string;
  last_login_at: string | null;
}

export interface SuperAdminOverviewOut {
  summary: {
    total_users: number;
    total_organizations: number;
    total_admins: number;
    active_cron_schedules: number;
    avg_etl_duration_sec: number;
    ml_check_ms: number;
    dt_compute_ms: number;
    total_platform_issues: number;
  };
  data_verification: {
    source_system: string;
    status: string;
    records_synced: number;
    last_upload_at: string | null;
    last_modified_at: string | null;
    age_hours: number | null;
  }[];
  sources_audit: {
    source_id: number;
    name: string;
    source_type: string;
    is_enabled: boolean;
    last_status: string | null;
    last_error: string | null;
    created_by: string;
    created_at: string | null;
    updated_at: string | null;
    last_checked_at: string | null;
  }[];
  etl_timings: {
    execution_id: string;
    pipeline_name: string;
    stage_name: string;
    source_system: string | null;
    status: string;
    started_at: string;
    duration_seconds: number;
    records_processed: number;
    records_rejected: number;
    error_message: string | null;
  }[];
  platform_failures: {
    failed_etl_stages: number;
    failed_or_interrupted_jobs: number;
    dlq_unresolved: number;
    quarantined_records: number;
    recent_auth_failures: number;
    etl_errors: Record<string, unknown>[];
    job_errors: Record<string, unknown>[];
    auth_errors: {
      audit_id: number;
      username: string;
      action: string;
      details: string | null;
      created_at: string | null;
    }[];
  };
  ml_monitoring: {
    models_count: number;
    inference_check_ms: number;
    drift_status: string;
    avg_drift_score: number;
    models: MlModelMeta[];
    run_history: {
      run_id: string;
      model_name: string;
      version: number;
      algorithm: string;
      sample_count: number;
      metrics: Record<string, number>;
      trained_at: string;
    }[];
  };
  digital_twin_monitoring: {
    snapshot_compute_ms: number;
    total_assets: number;
    critical_assets: number;
    online_sensors: number;
    avg_latency_ms: number;
    active_scada_alerts: number;
    acknowledged_alerts: number;
    connected_sites: number;
    avg_twin_health: number;
  };
  organizations_hierarchy: {
    organization: string;
    admins: string[];
    total_users: number;
    active_users: number;
    mfa_enabled_users: number;
    by_role: Record<string, number>;
  }[];
}

export interface MfaSetupOut {
  username: string;
  secret: string;
  otpauth_uri: string;
  mfa_enabled: boolean;
}

export interface AlertNotificationOut {
  notification_id: number;
  channel: string;
  category: string;
  severity: string;
  entity_id: string;
  title: string;
  message: string;
  delivery_status: string;
  created_at: string;
}

export interface UserAuditOut {
  audit_id: number;
  username: string;
  action: string;
  details: string | null;
  created_at: string;
}

export interface DataSourceOut {
  source_id: number;
  name: string;
  source_type: string;
  description: string | null;
  connection_config: Record<string, unknown>;
  is_enabled: boolean;
  last_status: string | null;
  last_checked_at: string | null;
  last_error: string | null;
  created_by: string;
  created_at: string;
}

export interface ConnectionTestResult {
  source_id: number;
  source_name: string;
  source_type: string;
  ok: boolean;
  latency_ms: number;
  detail: string;
}

export interface SourcePreviewResult {
  source_id: number;
  source_name: string;
  row_count: number;
  records: Record<string, unknown>[];
}

export interface EtlExecutionOut {
  execution_id: string;
  pipeline_name: string;
  stage_name: string;
  source_system: string | null;
  status: string;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number | null;
  records_processed: number;
  records_rejected: number;
  error_message: string | null;
}

export interface DataQualityLogOut {
  check_id: number;
  source_system: string;
  table_name: string;
  check_name: string;
  check_type: string;
  total_records: number;
  passed_records: number;
  failed_records: number;
  pass_rate: number | null;
  status: string;
  checked_at: string;
}

export interface SyncStateOut {
  source_system: string;
  last_sync_status: string;
  records_synced: number;
  last_sync_timestamp: string;
}

export interface ExecutiveSummaryOut {
  snapshot_date: string | null;
  total_projects: number;
  active_projects: number;
  total_budget: number;
  total_actual_cost: number;
  total_planned_cost: number;
  avg_spi: number;
  avg_risk_score: number;
  total_hours_worked: number;
  total_maintenance_cost: number;
  total_earned_value?: number;
  avg_cpi?: number;
  total_cost_variance_evm?: number;
  total_eac?: number;
  total_etc?: number;
  total_vac?: number;
  global_tcpi?: number | null;
  budget_utilization_pct?: number;
}

export interface ProjectDashboardOut {
  project_key: number;
  project_id: string;
  project_name: string;
  project_type: string | null;
  status: string;
  budget: number;
  total_planned_cost: number;
  total_actual_cost: number;
  total_cost_variance: number;
  avg_spi: number;
  latest_actual_progress: number;
  latest_planned_progress: number;
  performance_status: string;
  earned_value?: number;
  cost_variance_evm?: number;
  cpi?: number;
  eac?: number;
  etc?: number;
  vac?: number;
  tcpi?: number | null;
  budget_utilization_pct?: number;
  location_city?: string | null;
  location_country?: string | null;
}

export interface PaginatedRowsOut {
  total: number;
  limit: number;
  offset: number;
  items: Record<string, unknown>[];
}

export interface PortfolioTrendsOut {
  monthly_costs: { period: string; planned_cost: number; actual_cost: number; earned_value?: number }[];
  monthly_evm_indices?: { period: string; spi: number; cpi: number; planned_cost: number; actual_cost: number; earned_value: number }[];
  risk_distribution: { level: string; count: number; total_impact: number }[];
  cost_by_type: { project_type: string; budget: number; actual_cost: number; earned_value?: number }[];
  risk_heatmap?: { prob_bucket: number; sev_bucket: number; count: number; total_emv: number }[];
  risk_trend?: { period: string; total_risks: number; severe_risks: number; total_emv: number }[];
}

export interface CashFlowOut {
  summary: {
    target_margin_pct: number;
    total_earned_revenue: number;
    total_actual_outflow: number;
    net_operating_cashflow: number;
    operating_margin_pct: number;
  };
  series: {
    period: string;
    planned_inflow: number;
    earned_revenue: number;
    actual_outflow: number;
    net_cashflow: number;
    cumulative_cashflow: number;
  }[];
}

export interface WbsCostItem {
  project_id: string;
  project_name: string;
  wbs_package: string;
  transactions: number;
  planned_cost: number;
  actual_cost: number;
  cost_variance: number;
  overrun_pct: number;
}

export interface ProjectDetailOut {
  project: {
    project_key: number;
    project_id: string;
    project_name: string;
    project_type: string | null;
    status: string;
    budget: number;
    location_city: string | null;
    location_country: string | null;
    total_planned_cost: number;
    total_actual_cost: number;
    total_cost_variance: number;
    avg_spi: number;
    cpi: number;
    performance_status: string;
    latest_actual_progress: number;
    latest_planned_progress: number;
    risk_count: number;
    employee_count: number;
    total_hours_worked: number;
  };
  schedule_curve: { period: string; planned_progress: number; actual_progress: number; spi: number }[];
  monthly_costs: { period: string; planned_cost: number; actual_cost: number; cost_variance: number }[];
  vendor_breakdown: { vendor_name: string; vendor_category: string; actual_cost: number }[];
  risks: {
    risk_id: string;
    risk_name: string;
    risk_category: string;
    probability: number;
    severity_score: number;
    impact_cost: number;
    impact_days: number;
    risk_score: number;
    computed_risk_level: string;
  }[];
  workforce: {
    employee_id: string;
    full_name: string;
    department: string;
    role: string;
    hours_worked: number;
    avg_productivity: number;
  }[];
}

export interface DomainAnalyticsOut {
  summary: Record<string, number>;
  breakdown: Record<string, unknown>[];
  items: Record<string, unknown>[];
  trend?: Record<string, unknown>[];
  by_category?: Record<string, unknown>[];
}

export interface PortfolioForecastOut {
  summary: {
    total_budget: number;
    total_predicted_eac: number;
    projected_portfolio_overrun: number;
    delayed_projects_count: number;
    high_risk_equipment_count: number;
    total_risk_emv: number;
  };
  cost_forecasts: {
    project_id: string;
    project_name: string;
    budget: number;
    actual_cost_to_date: number;
    cpi: number;
    predicted_eac: number;
    projected_overrun: number;
    projected_overrun_pct: number;
    monthly_burn_slope: number;
    model_type: string;
    cost_risk_status: string;
  }[];
  schedule_forecasts: {
    project_id: string;
    project_name: string;
    current_progress_pct: number;
    planned_progress_pct: number;
    avg_spi: number;
    estimated_delay_days: number;
    schedule_status: string;
  }[];
  equipment_failures: {
    equipment_id: string;
    equipment_name: string;
    equipment_type: string;
    event_count: number;
    corrective_count: number;
    total_downtime_hours: number;
    mttr_hours?: number;
    mtbf_hours?: number;
    availability_pct?: number;
    estimated_rul_days?: number;
    failure_probability: number;
    failure_risk_tier: string;
    estimated_next_30d_downtime: number;
    recommended_action: string;
  }[];
  risk_scores: {
    risk_id: string;
    project_id: string;
    project_name: string;
    risk_name: string;
    risk_category: string;
    risk_level: string;
    emv_cost: number;
    emv_days: number;
    ml_risk_index: number;
    recommended_mitigation: string;
  }[];
}

export interface ProjectForecastDetailOut {
  project_id: string;
  project_name: string;
  budget: number;
  cpi: number;
  predicted_eac: number;
  slope_per_month: number;
  model_type: string;
  historical: { period: string; planned_cost: number; actual_cost: number }[];
  forecast: { period: string; predicted_cost: number; lower_bound: number; upper_bound: number }[];
}

export interface MlModelMeta {
  model_name: string;
  version: number;
  algorithm: string;
  sample_count: number;
  metrics: Record<string, number>;
  feature_importances: Record<string, number>;
  trained_at: string;
  monitoring_status: string;
}

export interface MlDriftReport {
  overall_status: string;
  avg_drift_score: number;
  features: {
    feature: string;
    baseline_mean: number;
    current_mean: number;
    drift_score: number;
    status: string;
  }[];
}

export interface MlStatusOut {
  models: MlModelMeta[];
  project_insights: {
    project_id: string;
    project_name: string;
    predicted_overrun_pct: number;
    delay_probability: number;
    ml_alert_level: string;
  }[];
  scada_anomalies: {
    equipment_id: string;
    sensor_type: string;
    reading_value: number;
    unit: string;
    z_score: number;
    anomaly_score: number;
    reading_timestamp: string;
    severity: string;
  }[];
  drift_report?: MlDriftReport;
}

export interface MonteCarloOut {
  scope: string;
  iterations: number;
  baseline_budget: number;
  p10: number;
  p50: number;
  p80: number;
  p90: number;
  mean_cost: number;
  prob_over_budget_pct: number;
  histogram: { bin_label: string; frequency: number; midpoint: number }[];
}

export interface ScenarioOut {
  scenarios: {
    scenario: string;
    projected_total_cost: number;
    variance_vs_budget: number;
    projected_spi: number;
    residual_risk_emv: number;
  }[];
  sensitivity: {
    factor: string;
    low_impact: number;
    high_impact: number;
    swing: number;
  }[];
}

export interface ResourceOptimizationOut {
  status: string;
  available_pool: number;
  total_allocated: number;
  allocations: {
    project_id: string;
    project_name: string;
    current_spi: number;
    allocated_budget: number;
    expected_spi_after: number;
    priority_score: number;
  }[];
}

export interface CopilotResponseOut {
  intent: string;
  answer: string;
  citations: Record<string, unknown>[];
  suggested_questions: string[];
}

export interface DigitalTwinAsset {
  equipment_key: number;
  equipment_id: string;
  equipment_name: string;
  equipment_type: string;
  manufacturer: string | null;
  physical_status: string;
  reading_count: number;
  last_seen_at: string | null;
  avg_temp: number | null;
  simulated_temp: number | null;
  avg_vibration: number | null;
  avg_pressure: number | null;
  alert_count: number;
  critical_alerts: number;
  downtime_hours: number;
  maintenance_cost: number;
  twin_health_score: number;
  twin_state: string;
  connectivity_status?: string;
  latency_ms?: number | null;
}

export interface DigitalTwinSite {
  location_id: string;
  country: string;
  city: string;
  site_name: string;
  project_count: number;
  avg_site_spi: number;
  site_budget: number;
  site_health_score: number;
  site_status: string;
  latitude?: number;
  longitude?: number;
}

export interface DigitalTwinOverviewOut {
  summary: {
    total_assets: number;
    healthy_assets: number;
    critical_assets: number;
    online_sensors?: number;
    avg_latency_ms?: number;
    avg_twin_health: number;
    active_scada_alerts: number;
    connected_sites: number;
    load_factor_pct: number;
    ambient_temp_delta: number;
  };
  assets: DigitalTwinAsset[];
  sites: DigitalTwinSite[];
}

export interface AssetTwinDetailOut {
  equipment: {
    equipment_key: number;
    equipment_id: string;
    equipment_name: string;
    equipment_type: string;
    manufacturer: string | null;
    status: string;
  };
  telemetry: {
    timestamp: string;
    sensor_type: string;
    value: number;
    unit: string;
    quality_flag: boolean;
  }[];
  telemetry_series: Record<string, string | number>[];
  sensor_types: string[];
  thresholds?: Record<string, { warning: number; critical: number; unit: string }>;
  alerts: {
    alert_id: string;
    sensor_type: string;
    alert_type: string;
    threshold: number;
    current_value: number;
    unit: string;
    severity: string;
    alert_timestamp: string;
    acknowledged?: boolean;
    acknowledged_by?: string | null;
    ack_status?: string;
  }[];
}

export interface EtlObservabilityOut {
  rejection_summary: {
    total_processed: number;
    total_rejected: number;
    rejection_rate_pct: number;
    sla_threshold_pct: number;
    within_sla: boolean;
  };
  freshness: {
    source_system: string;
    last_sync_status: string;
    records_synced: number;
    last_sync_timestamp: string | null;
    age_hours: number | null;
    sla_target: string;
    within_sla: boolean;
  }[];
  quarantined_records: {
    rejection_id: number;
    execution_id: string | null;
    source_table: string;
    record_id: string | null;
    rejection_reason: string;
    rejected_at: string;
  }[];
  quarantine_count: number;
  lineage_layers: {
    layer: string;
    label: string;
    objects: number;
    description: string;
  }[];
  dbt_docs_command: string;
  schedules: {
    schedule_id: number;
    name: string;
    cron_expression: string;
    mode: string;
    is_enabled: boolean;
    sla_deadline: string;
    created_by?: string;
  }[];
}

export interface EtlDlqEntryOut {
  dlq_id: number;
  source_system: string;
  entity_type: string;
  record_id: string | null;
  error_message: string;
  retry_count: number;
  max_retries: number;
  status: string;
  next_retry_at: string | null;
  created_at: string | null;
}

