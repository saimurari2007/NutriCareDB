from database.seed import DEFAULT_SETTINGS, ensure_default_settings, seed_demo_dataset
from models.activity_model import log_activity, now_str


def get_settings_dict(db) -> dict:
    ensure_default_settings(db)
    rows = db.execute("SELECT key, value FROM app_settings").fetchall()
    merged = dict(DEFAULT_SETTINGS)
    for r in rows:
        merged[r["key"]] = r["value"]
    return merged


def save_settings(db, form_data: dict) -> tuple[bool, dict]:
    errors = {}
    centre_name = (form_data.get("centre_name") or "").strip()
    centre_code = (form_data.get("centre_code") or "").strip()
    default_unit = (form_data.get("default_unit") or "kg").strip()
    date_format = (form_data.get("date_format") or "DD MMM YYYY").strip()
    language_pref = (form_data.get("language_preference") or "English (Active)").strip()
    low_stock_banner = "true" if form_data.get("low_stock_banner") in ("on", "true", "1", True) else "false"
    records_per_page = str(form_data.get("records_per_page") or "12").strip()

    if not centre_name or len(centre_name) < 2:
        errors["centre_name"] = "Centre name must be at least 2 characters."
    elif len(centre_name) > 80:
        errors["centre_name"] = "Centre name must be 80 characters or fewer."

    if len(centre_code) > 30:
        errors["centre_code"] = "Centre code must be 30 characters or fewer."

    if default_unit not in ("kg", "g", "L", "units", "packets"):
        errors["default_unit"] = "Select a valid default unit."

    if date_format not in ("DD MMM YYYY", "YYYY-MM-DD", "DD/MM/YYYY"):
        errors["date_format"] = "Select a valid date display format."

    if records_per_page not in ("8", "12", "20", "50"):
        errors["records_per_page"] = "Select a valid table row preference."

    if errors:
        return False, errors

    ts = now_str()
    updates = {
        "centre_name": centre_name,
        "centre_code": centre_code,
        "default_unit": default_unit,
        "date_format": date_format,
        "language_preference": language_pref,
        "low_stock_banner": low_stock_banner,
        "records_per_page": records_per_page,
    }
    for key, val in updates.items():
        db.execute(
            """
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (key, val, ts),
        )
    log_activity(db, "settings", "Updated", f"Updated workspace preferences for {centre_name}")
    db.commit()
    return True, {}


def export_backup_payload(db) -> dict:
    return {
        "app": "NutriCare",
        "format_version": 1,
        "exported_at": now_str(),
        "settings": get_settings_dict(db),
        "children": [dict(r) for r in db.execute("SELECT * FROM children ORDER BY id ASC").fetchall()],
        "growth_records": [dict(r) for r in db.execute("SELECT * FROM growth_records ORDER BY id ASC").fetchall()],
        "inventory_items": [dict(r) for r in db.execute("SELECT * FROM inventory_items ORDER BY id ASC").fetchall()],
        "inventory_logs": [dict(r) for r in db.execute("SELECT * FROM inventory_logs ORDER BY id ASC").fetchall()],
    }


def restore_backup_payload(db, payload: dict) -> tuple[bool, str]:
    if not isinstance(payload, dict) or payload.get("app") != "NutriCare":
        return False, "Invalid backup file: expected a NutriCare JSON export."

    required_lists = ("children", "growth_records", "inventory_items")
    for key in required_lists:
        if not isinstance(payload.get(key), list):
            return False, f"Invalid backup file: missing '{key}' list."

    ts = now_str()
    try:
        db.execute("DELETE FROM inventory_logs")
        db.execute("DELETE FROM growth_records")
        db.execute("DELETE FROM children")
        db.execute("DELETE FROM inventory_items")
        db.execute("DELETE FROM activity_logs")

        child_id_map = {}
        for c in payload["children"]:
            cur = db.execute(
                """
                INSERT INTO children (child_code, full_name, dob, sex, caregiver_name, caregiver_relation, contact_phone, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id
                """,
                (
                    c["child_code"],
                    c["full_name"],
                    c["dob"],
                    c["sex"],
                    c["caregiver_name"],
                    c.get("caregiver_relation", "Parent / Guardian"),
                    c.get("contact_phone", ""),
                    c.get("notes", ""),
                    c.get("created_at", ts),
                    c.get("updated_at", ts),
                ),
            )
            child_id_map[c["id"]] = cur.fetchone()["id"]

        for g in payload["growth_records"]:
            mapped_child = child_id_map.get(g["child_id"])
            if mapped_child:
                db.execute(
                    """
                    INSERT INTO growth_records (child_id, recorded_date, weight_kg, height_cm, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        mapped_child,
                        g["recorded_date"],
                        float(g["weight_kg"]),
                        float(g["height_cm"]),
                        g.get("notes", ""),
                        g.get("created_at", ts),
                        g.get("updated_at", ts),
                    ),
                )

        item_id_map = {}
        for item in payload["inventory_items"]:
            cur = db.execute(
                """
                INSERT INTO inventory_items (item_name, category, quantity, unit, min_stock, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id
                """,
                (
                    item["item_name"],
                    item["category"],
                    float(item["quantity"]),
                    item["unit"],
                    float(item["min_stock"]),
                    item.get("notes", ""),
                    item.get("updated_at", ts),
                ),
            )
            item_id_map[item["id"]] = cur.fetchone()["id"]

        for log in payload.get("inventory_logs", []):
            mapped_item = item_id_map.get(log.get("item_id"))
            if mapped_item:
                db.execute(
                    """
                    INSERT INTO inventory_logs (item_id, item_name, change_type, delta, previous_qty, new_qty, note, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        mapped_item,
                        log["item_name"],
                        log["change_type"],
                        float(log["delta"]),
                        float(log["previous_qty"]),
                        float(log["new_qty"]),
                        log.get("note", ""),
                        log.get("created_at", ts),
                    ),
                )

        if isinstance(payload.get("settings"), dict):
            for k, v in payload["settings"].items():
                if k in DEFAULT_SETTINGS:
                    db.execute(
                        """
                        INSERT INTO app_settings (key, value, updated_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                        """,
                        (k, str(v), ts),
                    )

        log_activity(
            db,
            "backup",
            "Restored",
            f"Restored backup ({len(child_id_map)} children, {len(item_id_map)} inventory items)",
        )
        db.commit()
        return True, f"Restored {len(child_id_map)} child profiles and {len(item_id_map)} inventory items."
    except Exception as exc:
        db.rollback()
        return False, f"Could not restore backup file: {exc}"


def reset_to_demo_dataset(db):
    seed_demo_dataset(db, clear_existing=True)
    log_activity(db, "backup", "Reset", "Reset workspace to fictional demonstration dataset")
    db.commit()
