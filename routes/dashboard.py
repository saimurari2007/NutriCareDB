from flask import Blueprint, render_template
from database.db import get_db
from models.activity_model import get_recent_activities
from models.child_model import get_age_bracket_distribution, list_children
from models.growth_model import get_monthly_measurement_counts, list_growth_records
from models.inventory_model import get_category_summaries, list_inventory_items
from models.nutrition_data import NUTRITION_TOPICS

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def index():
    db = get_db()
    children = list_children(db)
    recent_measurements = list_growth_records(db)[:6]
    total_measurements = db.execute("SELECT COUNT(*) AS cnt FROM growth_records").fetchone()["cnt"]
    inventory_items = list_inventory_items(db)
    low_stock_items = [item for item in inventory_items if item["is_low_stock"]]
    adequate_stock_count = len(inventory_items) - len(low_stock_items)
    category_summaries = get_category_summaries(db)
    recent_activities = get_recent_activities(db, limit=8)

    age_buckets = get_age_bracket_distribution(db)
    monthly_counts = get_monthly_measurement_counts(db)

    # Rotate highlighted nutrition topic deterministically by number of children/records
    highlight_index = (len(children) + total_measurements) % len(NUTRITION_TOPICS)
    nutrition_highlight = NUTRITION_TOPICS[highlight_index]

    chart_data = {
        "age_labels": list(age_buckets.keys()),
        "age_values": list(age_buckets.values()),
        "category_labels": [c["category"] for c in category_summaries],
        "category_qty": [c["total_qty"] for c in category_summaries],
        "category_min": [c["total_min"] for c in category_summaries],
        "trend_labels": [m["month_key"] for m in monthly_counts],
        "trend_values": [m["total"] for m in monthly_counts],
    }

    return render_template(
        "dashboard.html",
        active_nav="dashboard",
        total_children=len(children),
        total_measurements=total_measurements,
        total_inventory=len(inventory_items),
        low_stock_items=low_stock_items,
        adequate_stock_count=adequate_stock_count,
        recent_measurements=recent_measurements,
        category_summaries=category_summaries,
        recent_activities=recent_activities,
        nutrition_highlight=nutrition_highlight,
        chart_data=chart_data,
    )
