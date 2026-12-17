import csv
import io
from flask import Blueprint, Response, render_template
from database.db import get_db
from models.activity_model import get_recent_activities
from models.child_model import get_age_bracket_distribution, list_children
from models.growth_model import list_growth_records
from models.inventory_model import get_category_summaries, list_inventory_items
from models.settings_model import get_settings_dict

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


@reports_bp.route("/")
def index():
    db = get_db()
    children = list_children(db)
    growth_records = list_growth_records(db)
    inventory_items = list_inventory_items(db)
    low_stock_items = [i for i in inventory_items if i["is_low_stock"]]
    category_summaries = get_category_summaries(db)
    age_buckets = get_age_bracket_distribution(db)
    recent_activities = get_recent_activities(db, limit=15)

    return render_template(
        "reports.html",
        active_nav="reports",
        total_children=len(children),
        total_growth=len(growth_records),
        total_inventory=len(inventory_items),
        low_stock_items=low_stock_items,
        category_summaries=category_summaries,
        age_buckets=age_buckets,
        recent_activities=recent_activities,
    )


def _csv_response(rows: list[list], headers: list[str], filename: str) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return Response(
        buf.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@reports_bp.route("/export/children.csv")
def export_children_csv():
    db = get_db()
    children = list_children(db)
    rows = [
        [
            c["child_code"],
            c["full_name"],
            c["dob"],
            c["age_label"],
            c["sex"],
            c["caregiver_name"],
            c["caregiver_relation"],
            c["contact_phone"],
            c["measurement_count"],
            c["last_measured_date"] or "",
        ]
        for c in children
    ]
    return _csv_response(
        rows,
        ["Child Code", "Full Name", "Date of Birth", "Age", "Sex", "Caregiver", "Relation", "Contact", "Growth Measurements", "Last Measured"],
        "nutricare_children.csv",
    )


@reports_bp.route("/export/growth.csv")
def export_growth_csv():
    db = get_db()
    records = list_growth_records(db, asc=True)
    rows = [
        [r["id"], r["child_code"], r["child_name"], r["dob"], r["recorded_date"], r["weight_kg"], r["height_cm"], r["notes"]]
        for r in records
    ]
    return _csv_response(
        rows,
        ["Record ID", "Child Code", "Child Name", "DOB", "Recorded Date", "Weight (kg)", "Height (cm)", "Notes"],
        "nutricare_growth_records.csv",
    )


@reports_bp.route("/export/inventory.csv")
def export_inventory_csv():
    db = get_db()
    items = list_inventory_items(db)
    rows = [
        [i["id"], i["item_name"], i["category"], i["quantity"], i["unit"], i["min_stock"], "Low Stock" if i["is_low_stock"] else "Adequate", i["updated_at"], i["notes"]]
        for i in items
    ]
    return _csv_response(
        rows,
        ["Item ID", "Item Name", "Category", "Quantity", "Unit", "Min Stock", "Status", "Last Updated", "Notes"],
        "nutricare_inventory.csv",
    )


@reports_bp.route("/export/low-stock.csv")
def export_low_stock_csv():
    db = get_db()
    items = [i for i in list_inventory_items(db) if i["is_low_stock"]]
    rows = [
        [i["item_name"], i["category"], i["quantity"], i["min_stock"], i["unit"], round(max(0, i["min_stock"] - i["quantity"]), 2), i["notes"]]
        for i in items
    ]
    return _csv_response(
        rows,
        ["Item Name", "Category", "Current Qty", "Min Threshold", "Unit", "Shortfall", "Notes"],
        "nutricare_low_stock_alerts.csv",
    )


@reports_bp.route("/export/summary.csv")
def export_summary_csv():
    db = get_db()
    settings = get_settings_dict(db)
    children = list_children(db)
    growth_count = db.execute("SELECT COUNT(*) AS cnt FROM growth_records").fetchone()["cnt"]
    inventory_items = list_inventory_items(db)
    low_stock_count = sum(1 for i in inventory_items if i["is_low_stock"])
    rows = [
        ["Centre Name", settings.get("centre_name", "")],
        ["Centre Code", settings.get("centre_code", "")],
        ["Total Registered Children", len(children)],
        ["Total Growth Measurements", growth_count],
        ["Total Food Inventory Items", len(inventory_items)],
        ["Low-Stock Alert Items", low_stock_count],
    ]
    return _csv_response(rows, ["Metric", "Value"], "nutricare_centre_summary.csv")
