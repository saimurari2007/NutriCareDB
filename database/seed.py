from datetime import date, datetime, timedelta


DEFAULT_SETTINGS = {
    "centre_name": "Banyan Grove Anganwadi Centre",
    "centre_code": "AWC-DEMO-04",
    "default_unit": "kg",
    "low_stock_banner": "true",
    "date_format": "DD MMM YYYY",
    "language_preference": "English (Active)",
    "records_per_page": "12",
}


def _iso_now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _months_ago(base_date: date, months: int, day_offset: int = 0) -> str:
    year = base_date.year
    month = base_date.month - months
    while month <= 0:
        month += 12
        year -= 1
    day = min(base_date.day, 28)
    result = date(year, month, day) + timedelta(days=day_offset)
    return result.isoformat()


def ensure_default_settings(db, now_str=None):
    now_str = now_str or _iso_now()
    for key, value in DEFAULT_SETTINGS.items():
        db.execute(
            "INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?) ON CONFLICT (key) DO NOTHING",
            (key, value, now_str),
        )


def seed_demo_data_if_empty(db):
    """Seed clearly fictional demonstration data only when the database has no core records."""
    now_str = _iso_now()
    ensure_default_settings(db, now_str)

    child_count = db.execute("SELECT COUNT(*) AS cnt FROM children").fetchone()["cnt"]
    inv_count = db.execute("SELECT COUNT(*) AS cnt FROM inventory_items").fetchone()["cnt"]
    if child_count > 0 or inv_count > 0:
        db.commit()
        return

    seed_demo_dataset(db, clear_existing=False)


def seed_demo_dataset(db, clear_existing=True):
    """Populate a fresh fictional demonstration dataset across children, growth, inventory, and activity."""
    today = date.today()
    now_str = _iso_now()

    if clear_existing:
        db.execute("DELETE FROM inventory_logs")
        db.execute("DELETE FROM growth_records")
        db.execute("DELETE FROM children")
        db.execute("DELETE FROM inventory_items")
        db.execute("DELETE FROM activity_logs")

    ensure_default_settings(db, now_str)

    fictional_children = [
        ("NC-DEMO-001", "Ananya Deshmukh", _months_ago(today, 9, -4), "Female", "Kavita Deshmukh", "Mother", "90000 10001 (Demo)", "Fictional demo record. Enjoys mashed dal and banana."),
        ("NC-DEMO-002", "Rohan Kulkarni", _months_ago(today, 16, 2), "Male", "Suresh Kulkarni", "Father", "90000 10002 (Demo)", "Fictional demo record. Attends morning session."),
        ("NC-DEMO-003", "Meera Nair", _months_ago(today, 22, -7), "Female", "Lakshmi Nair", "Mother", "90000 10003 (Demo)", "Fictional demo record. No known allergies."),
        ("NC-DEMO-004", "Kabir Sharma", _months_ago(today, 28, 3), "Male", "Priya Sharma", "Mother", "", "Fictional demo record. Caregiver prefers no phone contact stored."),
        ("NC-DEMO-005", "Diya Patel", _months_ago(today, 34, -5), "Female", "Meena Patel", "Grandmother", "90000 10005 (Demo)", "Fictional demo record. Lactose sensitive — review dairy items."),
        ("NC-DEMO-006", "Vivaan Iyer", _months_ago(today, 41, 1), "Male", "Deepa Iyer", "Mother", "90000 10006 (Demo)", "Fictional demo record. Regular attendance."),
        ("NC-DEMO-007", "Saanvi Verma", _months_ago(today, 47, -6), "Female", "Neha Verma", "Mother", "90000 10007 (Demo)", "Fictional demo record."),
        ("NC-DEMO-008", "Aditya Joshi", _months_ago(today, 54, 4), "Male", "Rajesh Joshi", "Father", "90000 10008 (Demo)", "Fictional demo record."),
        ("NC-DEMO-009", "Kavya Reddy", _months_ago(today, 62, -2), "Female", "Sunita Reddy", "Mother", "90000 10009 (Demo)", "Fictional demo record. Transitioning to primary school next term."),
        ("NC-DEMO-010", "Ishaan Gupta", _months_ago(today, 7, 1), "Prefer not to say", "Rekha Gupta", "Aunt / Guardian", "90000 10010 (Demo)", "Fictional demo record. Recently started complementary feeding."),
    ]

    child_ids = {}
    for code, name, dob, sex, caregiver, relation, phone, notes in fictional_children:
        cur = db.execute(
            """
            INSERT INTO children (child_code, full_name, dob, sex, caregiver_name, caregiver_relation, contact_phone, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id
            """,
            (code, name, dob, sex, caregiver, relation, phone, notes, now_str, now_str),
        )
        child_ids[code] = cur.fetchone()["id"]

    # Multi-point dated growth measurements for realistic charts
    fictional_growth = [
        ("NC-DEMO-001", _months_ago(today, 3), 7.4, 67.5, "Routine monthly check-in"),
        ("NC-DEMO-001", _months_ago(today, 2), 7.8, 69.0, "Routine monthly check-in"),
        ("NC-DEMO-001", _months_ago(today, 1), 8.1, 70.4, "Routine monthly check-in"),
        ("NC-DEMO-001", (today - timedelta(days=5)).isoformat(), 8.4, 71.8, "Recent centre visit"),

        ("NC-DEMO-002", _months_ago(today, 4), 9.6, 76.2, "Quarterly check-in"),
        ("NC-DEMO-002", _months_ago(today, 2), 10.1, 78.4, "Routine check-in"),
        ("NC-DEMO-002", _months_ago(today, 1), 10.3, 79.5, "Routine check-in"),
        ("NC-DEMO-002", (today - timedelta(days=8)).isoformat(), 10.6, 80.5, "Recent centre visit"),

        ("NC-DEMO-003", _months_ago(today, 4), 10.8, 82.0, "Quarterly check-in"),
        ("NC-DEMO-003", _months_ago(today, 2), 11.2, 83.6, "Routine check-in"),
        ("NC-DEMO-003", (today - timedelta(days=11)).isoformat(), 11.6, 85.1, "Recent centre visit"),

        ("NC-DEMO-004", _months_ago(today, 3), 12.1, 87.0, "Routine check-in"),
        ("NC-DEMO-004", _months_ago(today, 1), 12.4, 88.4, "Routine check-in"),
        ("NC-DEMO-004", (today - timedelta(days=3)).isoformat(), 12.6, 89.2, "Recent centre visit"),

        ("NC-DEMO-005", _months_ago(today, 3), 12.9, 90.5, "Routine check-in"),
        ("NC-DEMO-005", _months_ago(today, 1), 13.3, 92.0, "Routine check-in"),

        ("NC-DEMO-006", _months_ago(today, 4), 14.2, 95.8, "Routine check-in"),
        ("NC-DEMO-006", _months_ago(today, 2), 14.6, 97.2, "Routine check-in"),
        ("NC-DEMO-006", (today - timedelta(days=14)).isoformat(), 14.9, 98.4, "Recent centre visit"),

        ("NC-DEMO-007", _months_ago(today, 3), 15.1, 99.6, "Routine check-in"),
        ("NC-DEMO-007", (today - timedelta(days=9)).isoformat(), 15.6, 101.2, "Recent centre visit"),

        ("NC-DEMO-008", _months_ago(today, 2), 16.4, 104.5, "Routine check-in"),
        ("NC-DEMO-008", (today - timedelta(days=6)).isoformat(), 16.8, 105.7, "Recent centre visit"),

        ("NC-DEMO-009", _months_ago(today, 3), 17.5, 108.4, "Routine check-in"),
        ("NC-DEMO-009", (today - timedelta(days=4)).isoformat(), 17.9, 109.8, "Pre-school transition check"),

        ("NC-DEMO-010", _months_ago(today, 1), 7.1, 66.2, "Initial enrolment measurement"),
        ("NC-DEMO-010", (today - timedelta(days=2)).isoformat(), 7.5, 67.6, "Follow-up check-in"),
    ]

    for code, rec_date, weight, height, note in fictional_growth:
        db.execute(
            """
            INSERT INTO growth_records (child_id, recorded_date, weight_kg, height_cm, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (child_ids[code], rec_date, weight, height, note, now_str, now_str),
        )

    fictional_inventory = [
        ("Fortified Rice", "Grains", 24.0, "kg", 10.0, "Staple grain for midday khichdi"),
        ("Finger Millet (Ragi) Flour", "Grains", 4.5, "kg", 6.0, "Low stock — needed for morning porridge"),
        ("Whole Wheat Flour", "Grains", 16.0, "kg", 8.0, "Stored in sealed dry bin"),
        ("Yellow Moong Dal", "Pulses", 12.5, "kg", 6.0, "Primary split pulse for soft meals"),
        ("Red Masoor Dal", "Pulses", 3.0, "kg", 5.0, "Low stock — reorder requested"),
        ("Spinach & Leafy Greens", "Vegetables", 4.0, "kg", 2.5, "Fresh local procurement"),
        ("Carrots & Pumpkin", "Vegetables", 6.5, "kg", 3.0, "Vitamin A rich vegetables"),
        ("Ripe Bananas", "Fruits", 36.0, "units", 20.0, "Used for snacks and mashed feeds"),
        ("Oranges / Guava", "Fruits", 2.0, "kg", 3.0, "Low stock — Vitamin C fruit supply"),
        ("Pasteurized Milk", "Dairy", 10.0, "L", 5.0, "Refrigerated daily supply"),
        ("Curd / Plain Yogurt", "Dairy", 4.5, "kg", 2.0, "Fresh batch"),
        ("Iodized Salt & Groundnut Oil", "Other", 5.0, "L", 2.5, "Cooking essentials"),
        ("Roasted Groundnut & Sesame Mix", "Other", 1.8, "kg", 2.0, "Low stock — allergy-labelled container"),
    ]

    for item_name, cat, qty, unit, min_stk, notes in fictional_inventory:
        cur = db.execute(
            """
            INSERT INTO inventory_items (item_name, category, quantity, unit, min_stock, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id
            """,
            (item_name, cat, qty, unit, min_stk, notes, now_str),
        )
        item_id = cur.fetchone()["id"]
        db.execute(
            """
            INSERT INTO inventory_logs (item_id, item_name, change_type, delta, previous_qty, new_qty, note, created_at)
            VALUES (?, ?, 'initial', ?, 0, ?, 'Initial demonstration stock entry', ?)
            """,
            (item_id, item_name, qty, qty, now_str),
        )

    demo_activities = [
        ("child", "Registered", "Seeded 10 fictional demonstration child profiles (ages 7 months – 5 years)"),
        ("growth", "Measured", "Logged follow-up growth check-in for Ishaan Gupta (7.5 kg, 67.6 cm)"),
        ("growth", "Measured", "Logged growth check-in for Kabir Sharma (12.6 kg, 89.2 cm)"),
        ("inventory", "Low Stock", "Finger Millet (Ragi) Flour is below minimum threshold (4.5 / 6.0 kg)"),
        ("inventory", "Restocked", "Initial food pantry stock configured across 6 categories"),
    ]
    for idx, (etype, action, summary) in enumerate(demo_activities):
        ts = (datetime.now() - timedelta(minutes=(len(demo_activities) - idx) * 15)).strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            "INSERT INTO activity_logs (entity_type, action, summary, created_at) VALUES (?, ?, ?, ?)",
            (etype, action, summary, ts),
        )

    db.commit()
