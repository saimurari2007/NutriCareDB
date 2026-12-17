from datetime import date
import re
from models.activity_model import log_activity, now_str

VALID_SEX_OPTIONS = ("Female", "Male", "Prefer not to say")


def calculate_age_parts(dob_str: str, ref_date: date | None = None) -> dict:
    """Calculate exact age in years and months from an ISO YYYY-MM-DD date of birth."""
    ref = ref_date or date.today()
    dob = date.fromisoformat(dob_str)
    if dob > ref:
        return {"total_months": 0, "years": 0, "months": 0, "label": "0 months", "bracket": "0–11 months"}

    total_months = (ref.year - dob.year) * 12 + (ref.month - dob.month)
    if ref.day < dob.day:
        total_months -= 1
    total_months = max(0, total_months)
    years, months = divmod(total_months, 12)

    if years == 0:
        label = f"{months} month" if months == 1 else f"{months} months"
    elif months == 0:
        label = f"{years} year" if years == 1 else f"{years} years"
    else:
        y_part = f"{years} yr" if years == 1 else f"{years} yrs"
        m_part = f"{months} mo" if months == 1 else f"{months} mos"
        label = f"{y_part}, {m_part}"

    if total_months < 12:
        bracket = "0–11 months"
    elif total_months < 36:
        bracket = "1–3 years"
    else:
        bracket = "3–6 years"

    return {
        "total_months": total_months,
        "years": years,
        "months": months,
        "label": label,
        "bracket": bracket,
    }


def validate_child_payload(data: dict) -> tuple[dict, dict]:
    """Validate and normalize child form data. Returns (cleaned_data, field_errors)."""
    errors = {}
    full_name = (data.get("full_name") or "").strip()
    dob = (data.get("dob") or "").strip()
    sex = (data.get("sex") or "").strip()
    caregiver_name = (data.get("caregiver_name") or "").strip()
    caregiver_relation = (data.get("caregiver_relation") or "Parent / Guardian").strip()
    contact_phone = (data.get("contact_phone") or "").strip()
    notes = (data.get("notes") or "").strip()

    if not full_name or len(full_name) < 2:
        errors["full_name"] = "Enter the child's full name (at least 2 characters)."
    elif len(full_name) > 100:
        errors["full_name"] = "Child's name must be 100 characters or fewer."

    if not dob:
        errors["dob"] = "Select or enter a valid date of birth."
    else:
        try:
            parsed_dob = date.fromisoformat(dob)
            today = date.today()
            if parsed_dob > today:
                errors["dob"] = "Date of birth cannot be in the future."
            else:
                age_info = calculate_age_parts(dob, today)
                if age_info["total_months"] > 84:
                    errors["dob"] = "Anganwadi beneficiary records cover children aged 0–6 years (up to 7 years max)."
        except ValueError:
            errors["dob"] = "Enter date of birth in YYYY-MM-DD format."

    if sex not in VALID_SEX_OPTIONS:
        errors["sex"] = "Select a listed option or 'Prefer not to say'."

    if not caregiver_name or len(caregiver_name) < 2:
        errors["caregiver_name"] = "Enter the parent or caregiver's name."
    elif len(caregiver_name) > 100:
        errors["caregiver_name"] = "Caregiver name must be 100 characters or fewer."

    if len(caregiver_relation) > 50:
        errors["caregiver_relation"] = "Relation must be 50 characters or fewer."

    if contact_phone:
        if len(contact_phone) > 30 or not re.match(r"^[0-9+\-\s()A-Za-z.]+$", contact_phone):
            errors["contact_phone"] = "Enter a valid phone number or leave blank if not authorized."

    if len(notes) > 500:
        errors["notes"] = "Notes must be 500 characters or fewer."

    cleaned = {
        "full_name": full_name,
        "dob": dob,
        "sex": sex,
        "caregiver_name": caregiver_name,
        "caregiver_relation": caregiver_relation or "Parent / Guardian",
        "contact_phone": contact_phone,
        "notes": notes,
    }
    return cleaned, errors


def _generate_next_child_code(db) -> str:
    row = db.execute("SELECT MAX(id) AS max_id FROM children").fetchone()
    next_num = (row["max_id"] or 0) + 1
    return f"NC-{date.today().year}-{next_num:03d}"


def _enrich_child(row) -> dict:
    item = dict(row)
    age_info = calculate_age_parts(item["dob"])
    item["age_label"] = age_info["label"]
    item["age_months"] = age_info["total_months"]
    item["age_bracket"] = age_info["bracket"]
    return item


def list_children(db, search: str = "", sex_filter: str = "", bracket_filter: str = "") -> list[dict]:
    query = """
        SELECT c.*,
               COUNT(g.id) AS measurement_count,
               MAX(g.recorded_date) AS last_measured_date
        FROM children c
        LEFT JOIN growth_records g ON g.child_id = c.id
        WHERE 1=1
    """
    params = []

    if search:
        like_q = f"%{search.strip()}%"
        query += " AND (c.full_name LIKE ? OR c.child_code LIKE ? OR c.caregiver_name LIKE ?)"
        params.extend([like_q, like_q, like_q])

    if sex_filter and sex_filter in VALID_SEX_OPTIONS:
        query += " AND c.sex = ?"
        params.append(sex_filter)

    query += " GROUP BY c.id ORDER BY LOWER(c.full_name) ASC"
    rows = db.execute(query, params).fetchall()
    results = [_enrich_child(r) for r in rows]

    if bracket_filter in ("0–11 months", "1–3 years", "3–6 years"):
        results = [r for r in results if r["age_bracket"] == bracket_filter]

    return results


def get_child_by_id(db, child_id: int) -> dict | None:
    row = db.execute("SELECT * FROM children WHERE id = ?", (child_id,)).fetchone()
    if not row:
        return None
    return _enrich_child(row)


def create_child(db, cleaned: dict) -> int:
    ts = now_str()
    code = _generate_next_child_code(db)
    cur = db.execute(
        """
        INSERT INTO children (child_code, full_name, dob, sex, caregiver_name, caregiver_relation, contact_phone, notes, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING id
        """,
        (
            code,
            cleaned["full_name"],
            cleaned["dob"],
            cleaned["sex"],
            cleaned["caregiver_name"],
            cleaned["caregiver_relation"],
            cleaned["contact_phone"],
            cleaned["notes"],
            ts,
            ts,
        ),
    )
    new_id = cur.fetchone()["id"]
    log_activity(db, "child", "Registered", f"Added child profile for {cleaned['full_name']} ({code})")
    db.commit()
    return new_id


def update_child(db, child_id: int, cleaned: dict) -> bool:
    existing = get_child_by_id(db, child_id)
    if not existing:
        return False
    db.execute(
        """
        UPDATE children
        SET full_name = ?, dob = ?, sex = ?, caregiver_name = ?, caregiver_relation = ?,
            contact_phone = ?, notes = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            cleaned["full_name"],
            cleaned["dob"],
            cleaned["sex"],
            cleaned["caregiver_name"],
            cleaned["caregiver_relation"],
            cleaned["contact_phone"],
            cleaned["notes"],
            now_str(),
            child_id,
        ),
    )
    log_activity(db, "child", "Updated", f"Updated child profile for {cleaned['full_name']} ({existing['child_code']})")
    db.commit()
    return True


def delete_child(db, child_id: int) -> dict | None:
    existing = get_child_by_id(db, child_id)
    if not existing:
        return None
    db.execute("DELETE FROM children WHERE id = ?", (child_id,))
    log_activity(db, "child", "Removed", f"Deleted child record for {existing['full_name']} ({existing['child_code']})")
    db.commit()
    return existing


def get_age_bracket_distribution(db) -> dict:
    children = list_children(db)
    buckets = {
        "0–11 months": 0,
        "1–2 years": 0,
        "2–4 years": 0,
        "4–6+ years": 0,
    }
    for c in children:
        m = c["age_months"]
        if m < 12:
            buckets["0–11 months"] += 1
        elif m < 24:
            buckets["1–2 years"] += 1
        elif m < 48:
            buckets["2–4 years"] += 1
        else:
            buckets["4–6+ years"] += 1
    return buckets
