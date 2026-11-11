from pathlib import Path
from unittest.mock import MagicMock, patch

import openpyxl
import pytest

from connectors import (
    CsvConnector,
    ExcelConnector,
    ExternalRestConnector,
    PostgresSourceConnector,
    PrimaveraXerConnector,
    create_connector,
)


def test_csv_connector_extract_and_mapping(tmp_path: Path):
    csv_file = tmp_path / "costs.csv"
    csv_file.write_text(
        "Project Code,Actual Amount,Notes\nPRJ-01,1500.50,\nPRJ-02,2400.00,Milestone A\n",
        encoding="utf-8",
    )

    connector = CsvConnector(
        file_path=csv_file,
        column_mapping={"Project Code": "project_id", "Actual Amount": "actual_cost"},
        required_columns=["project_id", "actual_cost"],
    )

    status = connector.test_connection()
    assert status["ok"] is True
    assert "2 columns" not in status["detail"]
    assert "3 columns" in status["detail"]

    rows = connector.extract()
    assert len(rows) == 2
    assert rows[0] == {"project_id": "PRJ-01", "actual_cost": 1500.5, "Notes": None}
    assert list(connector.iter_chunks(chunk_size=1))[1][0]["project_id"] == "PRJ-02"


def test_csv_connector_missing_required_column(tmp_path: Path):
    csv_file = tmp_path / "bad.csv"
    csv_file.write_text("col_a,col_b\n1,2\n", encoding="utf-8")

    connector = CsvConnector(file_path=csv_file, required_columns=["project_id"])
    status = connector.test_connection()
    assert status["ok"] is False
    assert "Missing required columns" in status["detail"]


def test_excel_connector_extract_and_list_sheets(tmp_path: Path):
    xlsx_file = tmp_path / "schedule.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Tasks"
    ws.append(["Task ID", "Task Name", "Progress %"])
    ws.append(["T-10", "Excavation", 85.0])
    ws.append(["T-20", "Foundation", 40.0])
    ws2 = wb.create_sheet("Metadata")
    ws2.append(["Owner"])
    ws2.append(["PMO"])
    wb.save(xlsx_file)
    wb.close()

    connector = ExcelConnector(
        file_path=xlsx_file,
        sheet_name="Tasks",
        column_mapping={"Task ID": "task_id", "Task Name": "task_name", "Progress %": "progress"},
        required_columns=["task_id", "progress"],
    )

    assert connector.list_sheets() == ["Tasks", "Metadata"]
    status = connector.test_connection()
    assert status["ok"] is True

    rows = connector.extract(limit=1)
    assert len(rows) == 1
    assert rows[0] == {"task_id": "T-10", "task_name": "Excavation", "progress": 85.0}


def test_primavera_xer_connector_parses_tables(tmp_path: Path):
    xer_file = tmp_path / "project_schedule.xer"
    xer_content = "\n".join([
        "ERMHDR\t20.12\t2026-11-11\tProject\tadmin",
        "%T\tPROJECT",
        "%F\tproj_id\tproj_short_name",
        "%R\t101\tHYDRO-PLANT-01",
        "%T\tTASK",
        "%F\ttask_id\tproj_id\ttask_code\ttask_name\tphys_complete_pct",
        "%R\t1001\t101\tA1000\tSite Mobilization\t100",
        "%R\t1002\t101\tA1010\tTurbine Foundation\t62.5",
        "%E",
    ])
    xer_file.write_text(xer_content, encoding="latin-1")

    connector = PrimaveraXerConnector(file_path=xer_file)
    status = connector.test_connection()
    assert status["ok"] is True
    assert connector.list_tables() == ["PROJECT", "TASK"]

    tasks = connector.extract(table_name="TASK")
    assert len(tasks) == 2
    assert tasks[1]["task_code"] == "A1010"
    assert tasks[1]["phys_complete_pct"] == "62.5"


def test_postgres_source_connector_security_and_watermark():
    connector = PostgresSourceConnector(connection_url="postgresql+psycopg2://u:p@localhost:5432/ext_db")

    with pytest.raises(ValueError, match="Unsafe SQL identifier"):
        connector.extract(table="projects; DROP TABLE users")

    with pytest.raises(ValueError, match="read-only SELECT"):
        connector.extract(query="DELETE FROM projects")

    with pytest.raises(ValueError, match="forbidden write/DDL"):
        connector.extract(query="SELECT * FROM projects; DROP TABLE projects")

    mock_result = MagicMock()
    mock_result.keys.return_value = ["id", "updated_at"]
    mock_result.fetchall.return_value = [(10, "2026-11-10T00:00:00")]

    mock_conn = MagicMock()
    mock_conn.execute.return_value = mock_result
    mock_conn.__enter__.return_value = mock_conn

    mock_engine = MagicMock()
    mock_engine.connect.return_value = mock_conn

    with patch.object(connector, "_get_engine", return_value=mock_engine):
        rows = connector.extract(
            table="public.erp_invoices",
            watermark_column="updated_at",
            last_watermark="2026-11-01",
            limit=50,
        )

    assert rows == [{"id": 10, "updated_at": "2026-11-10T00:00:00"}]
    executed_sql = str(mock_conn.execute.call_args[0][0])
    assert "WHERE updated_at > :last_watermark" in executed_sql
    assert "LIMIT :limit" in executed_sql


def test_external_rest_connector_auth_and_nested_pagination():
    connector = ExternalRestConnector(
        base_url="https://erp.example.com",
        auth_type="bearer",
        auth_config={"token": "secret-jwt"},
        data_path="d.results",
        pagination_style="offset",
    )
    assert connector.session.headers["Authorization"] == "Bearer secret-jwt"

    page1 = {"d": {"results": [{"id": 1}, {"id": 2}]}}
    page2 = {"d": {"results": [{"id": 3}]}}

    with patch.object(connector, "_request", side_effect=[page1, page2]) as mock_req:
        rows = connector.extract(endpoint="/sap/opu/odata/invoices", page_size=2)

    assert rows == [{"id": 1}, {"id": 2}, {"id": 3}]
    assert mock_req.call_count == 2
    assert mock_req.call_args_list[0][0][2] == {"offset": 0, "limit": 2}
    assert mock_req.call_args_list[1][0][2] == {"offset": 2, "limit": 2}


def test_connector_factory_builds_all_real_types(tmp_path: Path):
    csv_conn = create_connector("csv", {"file_path": str(tmp_path / "a.csv")})
    assert isinstance(csv_conn, CsvConnector)

    rest_conn = create_connector(
        "rest_api",
        {"base_url": "https://api.example.com", "auth_type": "api_key", "auth_config": {"api_key": "k"}},
    )
    assert isinstance(rest_conn, ExternalRestConnector)
    assert rest_conn.session.headers["X-API-Key"] == "k"

    with pytest.raises(ValueError, match="Unsupported source_type"):
        create_connector("unknown_type", {})


def test_create_connector_strips_pipeline_metadata(tmp_path: Path):
    csv_file = tmp_path / "erp.csv"
    csv_file.write_text("transaction_id,amount\nTX-1,500\n", encoding="utf-8")

    conn = create_connector(
        "csv",
        {
            "file_path": str(csv_file),
            "target_table": "staging.erp_transactions",
            "extract_params": {"limit": 5},
        },
    )
    assert isinstance(conn, CsvConnector)
    assert conn.extract() == [{"transaction_id": "TX-1", "amount": 500}]


def test_ingest_registered_sources_reads_and_inserts(tmp_path: Path):
    from etl import ingest as ingest_mod

    csv_file = tmp_path / "vendors.csv"
    csv_file.write_text(
        "vendor_id,vendor_name,category,country\nV-999,Acme Heavy,Machinery,Peru\n",
        encoding="utf-8",
    )

    fake_sources = [
        {
            "source_id": 1,
            "name": "Real Vendors CSV",
            "source_type": "csv",
            "connection_config": {
                "file_path": str(csv_file),
                "target_table": "staging.procurement_vendors",
            },
        }
    ]

    with (
        patch.object(ingest_mod.ingestion_service, "execute_query", return_value=fake_sources),
        patch.object(ingest_mod.ingestion_service, "insert_records", return_value=1) as mock_insert,
        patch.object(ingest_mod, "log_api_call"),
    ):
        counts = ingest_mod.ingest_registered_sources()

    assert counts == {"registered:Real Vendors CSV": 1}
    assert mock_insert.call_args.kwargs["table_name"] == "staging.procurement_vendors"

