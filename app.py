from __future__ import annotations

import json
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib import error as urllib_error
from urllib import request as urllib_request

from flask import Flask, jsonify, render_template, request as flask_request

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
DATA_FILE = BASE_DIR / "data" / "seed_leads.json"
DB_PATH = INSTANCE_DIR / "leads.db"
SETTINGS_PATH = INSTANCE_DIR / "sync_settings.json"
ENV_PATH = BASE_DIR / ".env"

WORKBOOK_PROFILE = {
    "sheet_name": "Leads",
    "source_workbook": "/Users/nilabhroroychowdhury/Downloads/Lead Management Database.xlsx",
    "headers": [
        "Lead ID",
        "Company Name",
        "Contact Person",
        "Phone",
        "Email",
        "City/Location",
        "Industry",
        "Product Interest",
        "Lead Source",
        "Lead Status",
        "Estimated Value (₹)",
        "Last Contact",
        "Follow-up Date",
        "Notes",
    ],
    "column_widths": [10, 20, 18, 15, 20, 15, 13, 18, 15, 13, 13, 13, 13, 25],
    "header_background": "#000000",
    "header_font_color": "#FFD966",
    "freeze_panes": "A2",
}

FIELD_LABELS = [
    ("lead_id", "Lead ID"),
    ("company_name", "Company Name"),
    ("contact_person", "Contact Person"),
    ("phone", "Phone"),
    ("email", "Email"),
    ("city_location", "City/Location"),
    ("industry", "Industry"),
    ("product_interest", "Product Interest"),
    ("lead_source", "Lead Source"),
    ("lead_status", "Lead Status"),
    ("estimated_value", "Estimated Value (₹)"),
    ("last_contact", "Last Contact"),
    ("follow_up_date", "Follow-up Date"),
    ("notes", "Notes"),
]
DB_FIELDS = [field for field, _ in FIELD_LABELS]
TEXT_FIELDS = {
    "company_name",
    "contact_person",
    "phone",
    "email",
    "city_location",
    "industry",
    "product_interest",
    "lead_source",
    "notes",
}
STATUS_OPTIONS = ["New", "Contacted", "Quoted", "Negotiation", "Won", "Lost"]
STATUS_ALIASES = {
    "new": "New",
    "contacted": "Contacted",
    "quoted": "Quoted",
    "quotated": "Quoted",
    "negotiation": "Negotiation",
    "negotiating": "Negotiation",
    "won": "Won",
    "lost": "Lost",
}


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file(ENV_PATH)

try:
    SEED_LEADS = json.loads(DATA_FILE.read_text(encoding="utf-8"))
except FileNotFoundError:
    SEED_LEADS = []


def timestamp_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def clean_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def canonicalize_status(value: Any) -> str:
    text = clean_text(value)
    if not text:
        return ""
    return STATUS_ALIASES.get(text.casefold(), text)


def normalize_currency(value: Any) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = clean_text(value).replace(",", "").replace("₹", "")
    if not text:
        return None
    try:
        return float(text)
    except ValueError as exc:
        raise ValueError("Estimated value must be a number.") from exc


def normalize_date(value: Any) -> str:
    text = clean_text(value)
    if not text:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%y", "%d/%m/%Y", "%m/%d/%y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise ValueError("Dates must be in YYYY-MM-DD or DD/MM/YY format.") from exc


def format_sheet_date(value: str) -> str:
    if not value:
        return ""
    try:
        return datetime.fromisoformat(value).strftime("%d/%m/%y")
    except ValueError:
        return value


def get_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sort_order INTEGER NOT NULL DEFAULT 0,
                lead_id TEXT NOT NULL UNIQUE,
                company_name TEXT NOT NULL DEFAULT '',
                contact_person TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                email TEXT NOT NULL DEFAULT '',
                city_location TEXT NOT NULL DEFAULT '',
                industry TEXT NOT NULL DEFAULT '',
                product_interest TEXT NOT NULL DEFAULT '',
                lead_source TEXT NOT NULL DEFAULT '',
                lead_status TEXT NOT NULL DEFAULT '',
                estimated_value REAL,
                last_contact TEXT NOT NULL DEFAULT '',
                follow_up_date TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )


def seed_database_if_empty() -> None:
    with get_connection() as conn:
        count = conn.execute("SELECT COUNT(*) AS count FROM leads").fetchone()["count"]
        if count:
            return
        now = timestamp_now()
        for index, lead in enumerate(SEED_LEADS, start=1):
            conn.execute(
                """
                INSERT INTO leads (
                    sort_order, lead_id, company_name, contact_person, phone, email,
                    city_location, industry, product_interest, lead_source, lead_status,
                    estimated_value, last_contact, follow_up_date, notes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    index,
                    clean_text(lead.get("lead_id")),
                    clean_text(lead.get("company_name")),
                    clean_text(lead.get("contact_person")),
                    clean_text(lead.get("phone")),
                    clean_text(lead.get("email")),
                    clean_text(lead.get("city_location")),
                    clean_text(lead.get("industry")),
                    clean_text(lead.get("product_interest")),
                    clean_text(lead.get("lead_source")),
                    canonicalize_status(lead.get("lead_status")),
                    lead.get("estimated_value"),
                    clean_text(lead.get("last_contact")),
                    clean_text(lead.get("follow_up_date")),
                    clean_text(lead.get("notes")),
                    now,
                    now,
                ),
            )


def is_placeholder_record(lead: dict[str, Any]) -> bool:
    meaningful_values = [
        lead.get("company_name"),
        lead.get("contact_person"),
        lead.get("phone"),
        lead.get("email"),
        lead.get("city_location"),
        lead.get("industry"),
        lead.get("product_interest"),
        lead.get("lead_source"),
        lead.get("lead_status"),
        lead.get("last_contact"),
        lead.get("follow_up_date"),
        lead.get("notes"),
    ]
    if any(bool(value) for value in meaningful_values):
        return False
    return lead.get("estimated_value") in (None, "")


def serialize_lead(row: sqlite3.Row) -> dict[str, Any]:
    lead = {field: row[field] for field in DB_FIELDS}
    lead["id"] = row["id"]
    lead["sort_order"] = row["sort_order"]
    lead["status_category"] = canonicalize_status(row["lead_status"])
    lead["is_placeholder"] = is_placeholder_record(lead)
    lead["primary_label"] = lead["company_name"] or lead["contact_person"] or lead["lead_id"]
    return lead


def fetch_leads() -> list[dict[str, Any]]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM leads ORDER BY sort_order, id").fetchall()
    return [serialize_lead(row) for row in rows]


def build_status_options(leads: list[dict[str, Any]]) -> list[str]:
    extras = sorted(
        {
            canonicalize_status(lead["lead_status"])
            for lead in leads
            if canonicalize_status(lead["lead_status"]) and canonicalize_status(lead["lead_status"]) not in STATUS_OPTIONS
        }
    )
    return STATUS_OPTIONS + extras


def build_summary(leads: list[dict[str, Any]]) -> dict[str, Any]:
    status_counts = {status: 0 for status in build_status_options(leads)}
    total_pipeline_value = 0.0
    follow_ups_due = 0
    needs_enrichment = 0
    open_leads = 0
    today = date.today().isoformat()

    for lead in leads:
        status = canonicalize_status(lead["lead_status"])
        if status:
            status_counts.setdefault(status, 0)
            status_counts[status] += 1
        if lead["estimated_value"] is not None:
            total_pipeline_value += float(lead["estimated_value"])
        if lead["follow_up_date"] and lead["follow_up_date"] <= today:
            follow_ups_due += 1
        if status not in {"Won", "Lost"}:
            open_leads += 1
        if lead["is_placeholder"] or not lead["contact_person"] or not lead["phone"]:
            needs_enrichment += 1

    return {
        "total_leads": len(leads),
        "open_leads": open_leads,
        "follow_ups_due": follow_ups_due,
        "needs_enrichment": needs_enrichment,
        "total_pipeline_value": round(total_pipeline_value, 2),
        "status_counts": status_counts,
    }


def load_sync_settings() -> dict[str, str]:
    settings = {
        "script_url": os.getenv("GOOGLE_SCRIPT_URL", ""),
        "spreadsheet_id": os.getenv("GOOGLE_SPREADSHEET_ID", ""),
        "sheet_name": os.getenv("GOOGLE_SHEET_NAME", "Leads"),
        "shared_secret": os.getenv("GOOGLE_SYNC_SECRET", ""),
    }
    if SETTINGS_PATH.exists():
        try:
            persisted = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            settings.update({key: clean_text(value) for key, value in persisted.items() if key in settings})
        except json.JSONDecodeError:
            pass
    settings["sheet_name"] = settings["sheet_name"] or "Leads"
    return settings


def sync_is_configured(settings: dict[str, str]) -> bool:
    return bool(settings["script_url"] and settings["spreadsheet_id"] and settings["sheet_name"])


def save_sync_settings(payload: dict[str, Any]) -> dict[str, str]:
    settings = {
        "script_url": clean_text(payload.get("script_url")),
        "spreadsheet_id": clean_text(payload.get("spreadsheet_id")),
        "sheet_name": clean_text(payload.get("sheet_name")) or "Leads",
        "shared_secret": clean_text(payload.get("shared_secret")),
    }
    SETTINGS_PATH.write_text(json.dumps(settings, indent=2), encoding="utf-8")
    return settings


def build_sheet_rows(leads: list[dict[str, Any]]) -> list[list[Any]]:
    rows: list[list[Any]] = []
    for lead in leads:
        rows.append(
            [
                lead["lead_id"],
                lead["company_name"],
                lead["contact_person"],
                lead["phone"],
                lead["email"],
                lead["city_location"],
                lead["industry"],
                lead["product_interest"],
                lead["lead_source"],
                canonicalize_status(lead["lead_status"]),
                lead["estimated_value"] if lead["estimated_value"] is not None else "",
                format_sheet_date(lead["last_contact"]),
                format_sheet_date(lead["follow_up_date"]),
                lead["notes"],
            ]
        )
    return rows


def sync_current_snapshot(reason: str) -> dict[str, Any]:
    settings = load_sync_settings()
    if not sync_is_configured(settings):
        return {
            "configured": False,
            "status": "skipped",
            "message": "Google Sheets sync is ready once you add an Apps Script URL and spreadsheet ID.",
        }

    leads = fetch_leads()
    payload = {
        "secret": settings["shared_secret"],
        "spreadsheetId": settings["spreadsheet_id"],
        "sheetName": settings["sheet_name"],
        "headers": WORKBOOK_PROFILE["headers"],
        "rows": build_sheet_rows(leads),
        "summary": build_summary(leads),
        "profile": {
            "headerBackground": WORKBOOK_PROFILE["header_background"],
            "headerFontColor": WORKBOOK_PROFILE["header_font_color"],
            "columnWidths": WORKBOOK_PROFILE["column_widths"],
            "freezePanes": WORKBOOK_PROFILE["freeze_panes"],
        },
        "reason": reason,
        "syncedAt": timestamp_now(),
    }

    request = urllib_request.Request(
        settings["script_url"],
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib_request.urlopen(request, timeout=12) as response:
            body = response.read().decode("utf-8")
        try:
            result = json.loads(body) if body else {}
        except json.JSONDecodeError:
            result = {}
        if isinstance(result, dict) and result.get("ok") is False:
            return {
                "configured": True,
                "status": "error",
                "message": result.get("error", "Google Sheets rejected the sync request."),
            }
        return {
            "configured": True,
            "status": "success",
            "message": f"Google Sheets synced to '{settings['sheet_name']}'.",
        }
    except urllib_error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")
        return {
            "configured": True,
            "status": "error",
            "message": f"Google Sheets sync failed with HTTP {exc.code}. {detail or 'Check the Apps Script deployment.'}",
        }
    except Exception as exc:
        return {
            "configured": True,
            "status": "error",
            "message": f"Google Sheets sync failed: {exc}",
        }


def lead_id_exists(conn: sqlite3.Connection, lead_id: str, *, exclude_row_id: int | None = None) -> bool:
    query = "SELECT id FROM leads WHERE lead_id = ?"
    params: list[Any] = [lead_id]
    if exclude_row_id is not None:
        query += " AND id != ?"
        params.append(exclude_row_id)
    row = conn.execute(query, params).fetchone()
    return row is not None


def generate_next_lead_id(conn: sqlite3.Connection) -> str:
    rows = conn.execute("SELECT lead_id FROM leads").fetchall()
    highest = 0
    for row in rows:
        lead_id = clean_text(row["lead_id"])
        if lead_id.startswith("LD") and lead_id[2:].isdigit():
            highest = max(highest, int(lead_id[2:]))
    return f"LD{highest + 1:03d}"


def normalize_lead_payload(
    payload: dict[str, Any],
    *,
    conn: sqlite3.Connection,
    existing_row: sqlite3.Row | None = None,
) -> dict[str, Any]:
    normalized: dict[str, Any] = {}

    for field in TEXT_FIELDS:
        default_value = existing_row[field] if existing_row is not None else ""
        normalized[field] = clean_text(payload.get(field, default_value))

    normalized["lead_status"] = canonicalize_status(
        payload.get("lead_status", existing_row["lead_status"] if existing_row is not None else "")
    )
    normalized["estimated_value"] = normalize_currency(
        payload.get("estimated_value", existing_row["estimated_value"] if existing_row is not None else None)
    )
    normalized["last_contact"] = normalize_date(
        payload.get("last_contact", existing_row["last_contact"] if existing_row is not None else "")
    )
    normalized["follow_up_date"] = normalize_date(
        payload.get("follow_up_date", existing_row["follow_up_date"] if existing_row is not None else "")
    )

    requested_lead_id = clean_text(
        payload.get("lead_id", existing_row["lead_id"] if existing_row is not None else "")
    )
    normalized["lead_id"] = requested_lead_id or (
        existing_row["lead_id"] if existing_row is not None else generate_next_lead_id(conn)
    )

    if lead_id_exists(conn, normalized["lead_id"], exclude_row_id=existing_row["id"] if existing_row else None):
        raise ValueError(f"Lead ID {normalized['lead_id']} already exists.")

    return normalized


def create_lead_record(payload: dict[str, Any]) -> dict[str, Any]:
    with get_connection() as conn:
        normalized = normalize_lead_payload(payload, conn=conn)
        next_sort_order = conn.execute("SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_order FROM leads").fetchone()[
            "next_order"
        ]
        now = timestamp_now()
        cursor = conn.execute(
            """
            INSERT INTO leads (
                sort_order, lead_id, company_name, contact_person, phone, email,
                city_location, industry, product_interest, lead_source, lead_status,
                estimated_value, last_contact, follow_up_date, notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                next_sort_order,
                normalized["lead_id"],
                normalized["company_name"],
                normalized["contact_person"],
                normalized["phone"],
                normalized["email"],
                normalized["city_location"],
                normalized["industry"],
                normalized["product_interest"],
                normalized["lead_source"],
                normalized["lead_status"],
                normalized["estimated_value"],
                normalized["last_contact"],
                normalized["follow_up_date"],
                normalized["notes"],
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return serialize_lead(row)


def update_lead_record(row_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    with get_connection() as conn:
        existing_row = conn.execute("SELECT * FROM leads WHERE id = ?", (row_id,)).fetchone()
        if existing_row is None:
            raise KeyError("Lead not found.")
        normalized = normalize_lead_payload(payload, conn=conn, existing_row=existing_row)
        conn.execute(
            """
            UPDATE leads
            SET lead_id = ?, company_name = ?, contact_person = ?, phone = ?, email = ?,
                city_location = ?, industry = ?, product_interest = ?, lead_source = ?,
                lead_status = ?, estimated_value = ?, last_contact = ?, follow_up_date = ?,
                notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                normalized["lead_id"],
                normalized["company_name"],
                normalized["contact_person"],
                normalized["phone"],
                normalized["email"],
                normalized["city_location"],
                normalized["industry"],
                normalized["product_interest"],
                normalized["lead_source"],
                normalized["lead_status"],
                normalized["estimated_value"],
                normalized["last_contact"],
                normalized["follow_up_date"],
                normalized["notes"],
                timestamp_now(),
                row_id,
            ),
        )
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (row_id,)).fetchone()
        return serialize_lead(row)


def delete_lead_record(row_id: int) -> str:
    with get_connection() as conn:
        existing_row = conn.execute("SELECT * FROM leads WHERE id = ?", (row_id,)).fetchone()
        if existing_row is None:
            raise KeyError("Lead not found.")
        conn.execute("DELETE FROM leads WHERE id = ?", (row_id,))
        return existing_row["lead_id"]


def build_app_state() -> dict[str, Any]:
    leads = fetch_leads()
    sync_settings = load_sync_settings()
    return {
        "leads": leads,
        "summary": build_summary(leads),
        "status_options": build_status_options(leads),
        "sync_settings": {
            **sync_settings,
            "configured": sync_is_configured(sync_settings),
        },
        "workbook_profile": WORKBOOK_PROFILE,
    }


def create_app() -> Flask:
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    seed_database_if_empty()

    app = Flask(__name__)
    app.config["JSON_SORT_KEYS"] = False

    @app.route("/")
    def index() -> str:
        return render_template("index.html", app_state=build_app_state())

    @app.get("/api/state")
    def api_state():
        return jsonify({"ok": True, "state": build_app_state()})

    @app.post("/api/leads")
    def api_create_lead():
        payload = flask_request.get_json(silent=True) or {}
        try:
            lead = create_lead_record(payload)
        except ValueError as exc:
            return jsonify({"ok": False, "message": str(exc)}), 400
        sync_result = sync_current_snapshot("lead_created")
        return jsonify(
            {
                "ok": True,
                "message": f"Lead {lead['lead_id']} created.",
                "state": build_app_state(),
                "sync_result": sync_result,
            }
        )

    @app.put("/api/leads/<int:row_id>")
    def api_update_lead(row_id: int):
        payload = flask_request.get_json(silent=True) or {}
        try:
            lead = update_lead_record(row_id, payload)
        except KeyError as exc:
            return jsonify({"ok": False, "message": str(exc)}), 404
        except ValueError as exc:
            return jsonify({"ok": False, "message": str(exc)}), 400
        sync_result = sync_current_snapshot("lead_updated")
        return jsonify(
            {
                "ok": True,
                "message": f"Lead {lead['lead_id']} updated.",
                "state": build_app_state(),
                "sync_result": sync_result,
            }
        )

    @app.delete("/api/leads/<int:row_id>")
    def api_delete_lead(row_id: int):
        try:
            lead_id = delete_lead_record(row_id)
        except KeyError as exc:
            return jsonify({"ok": False, "message": str(exc)}), 404
        sync_result = sync_current_snapshot("lead_deleted")
        return jsonify(
            {
                "ok": True,
                "message": f"Lead {lead_id} deleted.",
                "state": build_app_state(),
                "sync_result": sync_result,
            }
        )

    @app.post("/api/sync-settings")
    def api_sync_settings():
        payload = flask_request.get_json(silent=True) or {}
        save_sync_settings(payload)
        return jsonify(
            {
                "ok": True,
                "message": "Sync settings saved.",
                "state": build_app_state(),
            }
        )

    @app.post("/api/sync-now")
    def api_sync_now():
        sync_result = sync_current_snapshot("manual_sync")
        status_code = 200 if sync_result["status"] != "error" else 502
        return jsonify(
            {
                "ok": sync_result["status"] != "error",
                "message": sync_result["message"],
                "sync_result": sync_result,
                "state": build_app_state(),
            }
        ), status_code

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "5050")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )
