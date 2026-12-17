from datetime import date
from models.activity_model import log_activity, now_str


def validate_growth_payload(db, data: dict) -> tuple[dict, dict]:
    """Validate growth measurement form inputs."""
    errors = {}
    child_id_raw = str(data.get("child_id") or "").strip()
    recorded_date = (data.get("recorded_date") or "").strip()
    weight_raw = str(data.get("weight_kg") or "").strip()
    height_raw = str(data.get("height_cm") or "").strip()
    notes = (data.get("notes") or "").strip()

    child_id = None
    child_row = None
    if not child_id_raw.isdigit():
        errors["child_id"] = "Select a registered child."
    else:
        child_id = int(child_id_raw)
        child_row = db.execute("SELECT id, full_name, dob FROM children WHERE id = ?", (child_id,)).fetchone()
        if not child_row:
            errors["child_id"] = "Selected child record was not found."

    if not recorded_date:
        errors["recorded_date"] = "Select the measurement date."
    else:
        try:
            rec_d = date.fromisoformat(recorded_date)
            if rec_d > date.today():
                errors["recorded_date"] = "Measurement date cannot be in the future."
            elif child_row and rec_d < date.fromisoformat(child_row["dob"]):
                errors["recorded_date"] = "Measurement date cannot be earlier than the child's date of birth."
        except ValueError:
            errors["recorded_date"] = "Enter date in YYYY-MM-DD format."

    weight_kg = None
    try:
        weight_kg = round(float(weight_raw), 2)
        if weight_kg <= 0.5 or weight_kg > 50:
            errors["weight_kg"] = "Weight must be between 0.5 kg and 50 kg."
    except (ValueError, TypeError):
        errors["weight_kg"] = "Enter a valid numeric weight in kg (e.g. 9.4)."

    height_cm = None
    try:
        height_cm = round(float(height_raw), 1)
        if height_cm < 30 or height_cm > 150:
            errors["height_cm"] = "Height/length must be between 30 cm and 150 cm."
    except (ValueError, TypeError):
        errors["height_cm"] = "Enter a valid numeric height in cm (e.g. 76.5)."

    if len(notes) > 400:
        errors["notes"] = "Notes must be 400 characters or fewer."

    cleaned = {
        "child_id": child_id,
        "child_name": child_row["full_name"] if child_row else "",
        "recorded_date": recorded_date,
        "weight_kg": weight_kg,
        "height_cm": height_cm,
        "notes": notes,
    }
    return cleaned, errors


def list_growth_records(db, child_id: int | None = None, date_from: str = "", date_to: str = "", asc: bool = False) -> list[dict]:
    query = """
        SELECT g.*, c.full_name AS child_name, c.child_code, c.dob
        FROM growth_records g
        JOIN children c ON c.id = g.child_id
        WHERE 1=1
    """
    params = []

    if child_id:
        query += " AND g.child_id = ?"
        params.append(child_id)

    if date_from:
        query += " AND g.recorded_date >= ?"
        params.append(date_from)

    if date_to:
        query += " AND g.recorded_date <= ?"
        params.append(date_to)

    direction = "ASC" if asc else "DESC"
    query += f" ORDER BY g.recorded_date {direction}, g.id {direction}"
    rows = db.execute(query, params).fetchall()
    return [dict(r) for r in rows]


def get_growth_record_by_id(db, record_id: int) -> dict | None:
    row = db.execute(
        """
        SELECT g.*, c.full_name AS child_name, c.child_code
        FROM growth_records g
        JOIN children c ON c.id = g.child_id
        WHERE g.id = ?
        """,
        (record_id,),
    ).fetchone()
    return dict(row) if row else None


def create_growth_record(db, cleaned: dict) -> int:
    ts = now_str()
    cur = db.execute(
        """
        INSERT INTO growth_records (child_id, recorded_date, weight_kg, height_cm, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id
        """,
        (
            cleaned["child_id"],
            cleaned["recorded_date"],
            cleaned["weight_kg"],
            cleaned["height_cm"],
            cleaned["notes"],
            ts,
            ts,
        ),
    )
    new_id = cur.fetchone()["id"]
    log_activity(
        db,
        "growth",
        "Measured",
        f"Recorded {cleaned['weight_kg']} kg / {cleaned['height_cm']} cm for {cleaned['child_name']} on {cleaned['recorded_date']}",
    )
    db.commit()
    return new_id


def update_growth_record(db, record_id: int, cleaned: dict) -> bool:
    existing = get_growth_record_by_id(db, record_id)
    if not existing:
        return False
    db.execute(
        """
        UPDATE growth_records
        SET child_id = ?, recorded_date = ?, weight_kg = ?, height_cm = ?, notes = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            cleaned["child_id"],
            cleaned["recorded_date"],
            cleaned["weight_kg"],
            cleaned["height_cm"],
            cleaned["notes"],
            now_str(),
            record_id,
        ),
    )
    log_activity(
        db,
        "growth",
        "Updated",
        f"Updated growth record for {cleaned['child_name']} ({cleaned['recorded_date']})",
    )
    db.commit()
    return True


def delete_growth_record(db, record_id: int) -> dict | None:
    existing = get_growth_record_by_id(db, record_id)
    if not existing:
        return None
    db.execute("DELETE FROM growth_records WHERE id = ?", (record_id,))
    log_activity(
        db,
        "growth",
        "Removed",
        f"Deleted growth measurement for {existing['child_name']} ({existing['recorded_date']})",
    )
    db.commit()
    return existing


def get_monthly_measurement_counts(db) -> list[dict]:
    rows = db.execute(
        """
        SELECT substr(recorded_date, 1, 7) AS month_key, COUNT(*) AS total
        FROM growth_records
        GROUP BY month_key
        ORDER BY month_key ASC
        LIMIT 12
        """
    ).fetchall()
    return [dict(r) for r in rows]
