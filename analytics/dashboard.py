import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine
import os

st.set_page_config(
    page_title="Prometheus Analytics Platform | Executive Demo",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom styling
st.markdown("""
<style>
    .metric-card {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 15px;
        border-left: 5px solid #1f77b4;
    }
    .metric-val {
        font-size: 24px;
        font-weight: bold;
        color: #0f172a;
    }
    .metric-lbl {
        font-size: 13px;
        color: #64748b;
        text-transform: uppercase;
    }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_db_connection():
    db_user = os.getenv("DB_USER", "admin")
    db_pass = os.getenv("DB_PASSWORD", "")
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME", "analytics_db")
    if not db_pass and os.getenv("ENVIRONMENT", "development").lower() == "production":
        raise RuntimeError("DB_PASSWORD environment variable is required in production")
    db_url = f"postgresql+psycopg2://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"
    return create_engine(db_url)

engine = get_db_connection()

@st.cache_data(ttl=60)
def load_data(query):
    with engine.connect() as conn:
        return pd.read_sql(query, conn)

st.sidebar.image("https://raw.githubusercontent.com/dbt-labs/dbt-core/main/core/dbt/include/global_project/docs/favicon.ico", width=40)
st.sidebar.title("Prometheus Analytics")
st.sidebar.caption("Industrial Engineering Data Platform")

page = st.sidebar.radio(
    "Navegación",
    ["📊 Resumen Ejecutivo", "🏗️ Portafolio de Proyectos", "⚠️ Matriz de Riesgos", "💰 Control de Costos (EVM)", "⚙️ Mantenimiento & SCADA", "🔍 Linaje & Auditoría"]
)

# ---------------- PAGE 1: RESUMEN EJECUTIVO ----------------
if page == "📊 Resumen Ejecutivo":
    st.title("⚡ Resumen Ejecutivo C-Level")
    st.markdown("Consolidación en tiempo real del portafolio unificado: **Finanzas, Operaciones, Cronogramas y Mantenimiento**.")
    
    exec_df = load_data("SELECT * FROM curated.v_executive_summary")
    if not exec_df.empty:
        r = exec_df.iloc[0]
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("Proyectos Activos", f"{int(r['active_projects'])} / {int(r['total_projects'])}")
        c2.metric("Presupuesto Total", f"${r['total_budget']:,.0f}")
        c3.metric("Costo Real Ejecutado", f"${r['total_actual_cost']:,.0f}", delta=f"{((r['total_actual_cost'] - r['total_planned_cost']) / (r['total_planned_cost'] or 1))*100:.1f}% vs Plan", delta_color="inverse")
        c4.metric("SPI Promedio (Schedule)", f"{r['avg_spi']:.2f}", delta="On Track" if r['avg_spi'] >= 0.95 else "At Risk")
        c5.metric("Horas Hombre Invertidas", f"{r['total_hours_worked']:,.0f} hrs")

    st.markdown("---")
    
    col_l, col_r = st.columns([1, 1])
    
    with col_l:
        st.subheader("Estado de Rendimiento por Proyecto")
        proj_df = load_data("SELECT project_id, project_name, budget, total_actual_cost, avg_spi, performance_status FROM curated.v_project_dashboard")
        fig_bar = px.bar(
            proj_df,
            x="project_name",
            y=["budget", "total_actual_cost"],
            barmode="group",
            labels={"value": "Monto ($USD)", "project_name": "Proyecto", "variable": "Métrica"},
            title="Presupuesto Asignado vs Costo Real",
            color_discrete_sequence=["#2b6cb0", "#e53e3e"]
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with col_r:
        st.subheader("Distribución de Severidad de Riesgos")
        risk_dist = load_data("SELECT computed_risk_level, COUNT(*) as count, SUM(impact_cost) as total_impact FROM curated.v_risk_dashboard GROUP BY computed_risk_level")
        fig_pie = px.pie(
            risk_dist,
            names="computed_risk_level",
            values="count",
            color="computed_risk_level",
            color_discrete_map={"Critical": "#e53e3e", "High": "#ed8936", "Medium": "#ecc94b", "Low": "#38a169"},
            title="Riesgos Identificados por Nivel"
        )
        st.plotly_chart(fig_pie, use_container_width=True)

# ---------------- PAGE 2: PORTAFOLIO DE PROYECTOS ----------------
elif page == "🏗️ Portafolio de Proyectos":
    st.title("🏗️ Portafolio de Proyectos (Primavera P6 & WBS)")
    st.markdown("Seguimiento del cronograma, avance físico planificado vs real y métricas Earned Value.")
    
    proj_df = load_data("SELECT * FROM curated.v_project_dashboard")
    
    for idx, row in proj_df.iterrows():
        with st.expander(f"📌 {row['project_name']} ({row['project_id']}) — Estado: {row['performance_status']}", expanded=True):
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Tipo de Proyecto", str(row['project_type']))
            k2.metric("SPI (Schedule Index)", f"{row['avg_spi']:.2f}")
            k3.metric("Avance Real", f"{row['latest_actual_progress']:.1f}%", delta=f"{row['latest_actual_progress'] - row['latest_planned_progress']:.1f}% vs Plan")
            k4.metric("Desvío de Costos", f"${row['total_cost_variance']:,.0f}", delta_color="inverse")
            
            # Progress bar
            st.write(f"**Progreso de Obra:** {row['latest_actual_progress']:.1f}% / 100%")
            st.progress(min(1.0, float(row['latest_actual_progress']) / 100.0))

# ---------------- PAGE 3: MATRIZ DE RIESGOS ----------------
elif page == "⚠️ Matriz de Riesgos":
    st.title("⚠️ Matriz Cuantitativa de Riesgos de Ingeniería")
    st.markdown("Cálculo continuo del impacto potencial en costo y plazo según severidad y probabilidad.")
    
    risk_df = load_data("SELECT * FROM curated.v_risk_dashboard ORDER BY risk_score DESC")
    
    fig_scatter = px.scatter(
        risk_df,
        x="impact_days",
        y="impact_cost",
        size="risk_score",
        color="computed_risk_level",
        hover_name="risk_name",
        hover_data=["project_name", "risk_category"],
        labels={"impact_days": "Impacto en Plazo (Días)", "impact_cost": "Impacto Económico ($USD)"},
        title="Impacto en Días vs Impacto Financiero",
        color_discrete_map={"Critical": "#e53e3e", "High": "#ed8936", "Medium": "#ecc94b", "Low": "#38a169"}
    )
    st.plotly_chart(fig_scatter, use_container_width=True)
    
    st.subheader("Detalle de Riesgos Registrados")
    st.dataframe(
        risk_df[["risk_id", "project_name", "risk_name", "risk_category", "probability", "severity_score", "impact_cost", "impact_days", "computed_risk_level"]],
        use_container_width=True
    )

# ---------------- PAGE 4: CONTROL DE COSTOS ----------------
elif page == "💰 Control de Costos (EVM)":
    st.title("💰 Control de Costos & Facturación ERP")
    st.markdown("Comparativa temporal entre costo presupuestado, costo real devengado y variación por contratista.")
    
    cost_df = load_data("SELECT * FROM curated.v_cost_dashboard ORDER BY full_date")
    
    if not cost_df.empty:
        cost_monthly = cost_df.groupby(["year", "month_name"], as_index=False)[["planned_cost", "actual_cost", "cost_variance"]].sum()
        
        fig_cost = go.Figure()
        fig_cost.add_trace(go.Bar(x=cost_monthly["month_name"], y=cost_monthly["planned_cost"], name="Costo Planificado", marker_color="#3182ce"))
        fig_cost.add_trace(go.Bar(x=cost_monthly["month_name"], y=cost_monthly["actual_cost"], name="Costo Real", marker_color="#e53e3e"))
        fig_cost.update_layout(title="Curva de Costos Mensual", barmode='group', xaxis_title="Mes", yaxis_title="Monto ($USD)")
        st.plotly_chart(fig_cost, use_container_width=True)
        
        st.subheader("Costo por Proveedor / Contratista")
        vendor_df = cost_df.groupby("vendor_name", as_index=False)["actual_cost"].sum().sort_values(by="actual_cost", ascending=False)
        fig_vendor = px.bar(vendor_df, x="actual_cost", y="vendor_name", orientation='h', title="Facturación por Proveedor", labels={"actual_cost": "Gasto Real ($USD)", "vendor_name": "Contratista"})
        st.plotly_chart(fig_vendor, use_container_width=True)

# ---------------- PAGE 5: MANTENIMIENTO & SCADA ----------------
elif page == "⚙️ Mantenimiento & SCADA":
    st.title("⚙️ Mantenimiento Industrial & Telemetría")
    st.markdown("Control de equipos críticos, horas de inactividad (Downtime) y costos de mantenimiento.")
    
    maint_df = load_data("SELECT * FROM curated.v_maintenance_dashboard")
    
    m1, m2, m3 = st.columns(3)
    m1.metric("Costo Total Mantenimiento", f"${maint_df['maintenance_cost'].sum():,.0f}")
    m2.metric("Horas Downtime Acumuladas", f"{maint_df['downtime_hours'].sum():,.1f} hrs")
    m3.metric("Equipos Monitoreados", f"{maint_df['equipment_id'].nunique()}")
    
    col1, col2 = st.columns(2)
    with col1:
        fig_maint_type = px.pie(maint_df, names="maintenance_type", values="maintenance_cost", title="Costos por Tipo de Mantenimiento")
        st.plotly_chart(fig_maint_type, use_container_width=True)
    with col2:
        fig_down = px.bar(maint_df, x="equipment_name", y="downtime_hours", color="equipment_type", title="Horas de Inactividad por Equipo")
        st.plotly_chart(fig_down, use_container_width=True)

# ---------------- PAGE 6: LINEAGE & AUDIT ----------------
elif page == "🔍 Linaje & Auditoría":
    st.title("🔍 Linaje de Datos & Trazabilidad de Auditoría")
    st.markdown("La plataforma registra cada ejecución, validación de calidad y cálculo dimensional.")
    
    st.info("💡 **dbt Docs** está activo. Puedes abrir el linaje gráfico interactivo (DAG) en `http://localhost:8080`.")
    
    audit_runs = load_data("SELECT run_id, pipeline_name, start_time, end_time, status, records_processed, records_rejected FROM audit.pipeline_run_log ORDER BY run_id DESC LIMIT 10")
    st.subheader("Últimas Ejecuciones del Pipeline (Audit Log)")
    st.dataframe(audit_runs, use_container_width=True)
    
    audit_dq = load_data("SELECT check_id, check_name, check_category, table_name, status, severity, execution_time FROM audit.data_quality_log ORDER BY check_id DESC LIMIT 15")
    st.subheader("Pruebas de Calidad de Datos (Data Quality)")
    st.dataframe(audit_dq, use_container_width=True)

st.sidebar.markdown("---")
st.sidebar.success("✅ Plataforma Operativa")
st.sidebar.caption("PostgreSQL 16 | dbt 1.12 | FastAPI | Streamlit")

