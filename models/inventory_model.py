from models.activity_model import log_activity, now_str

INVENTORY_CATEGORIES = ("Grains", "Pulses", "Vegetables", "Fruits", "Dairy", "Other")
VALID_UNITS = ("kg", "g", "L", "mL", "units", "packets")


def validate_inventory_payload(data: dict) -> tuple[dict, dict]:
    errors = {}
    item_name = (data.get("item_name") or "").strip()
    category = (data.get("category") or "").strip()
    unit = (data.get("unit") or "").strip()
    qty_raw = str(data.get("quantity") or "").strip()
    min_raw = str(data.get("min_stock") or "").strip()
    notes = (data.get("notes") or "").strip()

    if not item_name or len(item_name) < 2:
        errors["item_name"] = "Enter the food item name (at least 2 characters)."
    elif len(item_name) > 100:
        errors["item_name"] = "Item name must be 100 characters or fewer."

    if category not in INVENTORY_CATEGORIES:
        errors["category"] = "Select a valid food category."

    if not unit or len(unit) > 20:
        errors["unit"] = "Select or enter a valid unit (e.g. kg, L, units)."

    quantity = None
    try:
        quantity = round(float(qty_raw), 2)
        if quantity < 0 or quantity > 100000:
            errors["quantity"] = "Quantity must be 0 or greater."
    except (ValueError, TypeError):
        errors["quantity"] = "Enter a valid numeric quantity."

    min_stock = None
    try:
        min_stock = round(float(min_raw), 2)
        if min_stock < 0 or min_stock > 100000:
            errors["min_stock"] = "Minimum stock threshold must be 0 or greater."
    except (ValueError, TypeError):
        errors["min_stock"] = "Enter a valid numeric minimum stock threshold."

    if len(notes) > 300:
        errors["notes"] = "Notes must be 300 characters or fewer."

    cleaned = {
        "item_name": item_name,
        "category": category,
        "quantity": quantity,
        "unit": unit,
        "min_stock": min_stock,
        "notes": notes,
    }
    return cleaned, errors


def _enrich_item(row) -> dict:
    item = dict(row)
    item["is_low_stock"] = item["quantity"] <= item["min_stock"]
    return item


def list_inventory_items(db, search: str = "", category: str = "", status: str = "") -> list[dict]:
    query = "SELECT * FROM inventory_items WHERE 1=1"
    params = []

    if search:
        like_q = f"%{search.strip()}%"
        query += " AND (item_name LIKE ? OR notes LIKE ?)"
        params.extend([like_q, like_q])

    if category in INVENTORY_CATEGORIES:
        query += " AND category = ?"
        params.append(category)

    if status == "low":
        query += " AND quantity <= min_stock"
    elif status == "adequate":
        query += " AND quantity > min_stock"

    query += " ORDER BY (CASE WHEN quantity <= min_stock THEN 0 ELSE 1 END), category ASC, LOWER(item_name) ASC"
    rows = db.execute(query, params).fetchall()
    return [_enrich_item(r) for r in rows]


def get_inventory_item(db, item_id: int) -> dict | None:
    row = db.execute("SELECT * FROM inventory_items WHERE id = ?", (item_id,)).fetchone()
    return _enrich_item(row) if row else None


def create_inventory_item(db, cleaned: dict) -> int:
    ts = now_str()
    cur = db.execute(
        """
        INSERT INTO inventory_items (item_name, category, quantity, unit, min_stock, notes, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id
        """,
        (
            cleaned["item_name"],
            cleaned["category"],
            cleaned["quantity"],
            cleaned["unit"],
            cleaned["min_stock"],
            cleaned["notes"],
            ts,
        ),
    )
    item_id = cur.fetchone()["id"]
    db.execute(
        """
        INSERT INTO inventory_logs (item_id, item_name, change_type, delta, previous_qty, new_qty, note, created_at)
        VALUES (?, ?, 'initial', ?, 0, ?, 'Item added to inventory', ?)
        """,
        (item_id, cleaned["item_name"], cleaned["quantity"], cleaned["quantity"], ts),
    )
    log_activity(
        db,
        "inventory",
        "Added",
        f"Added {cleaned['item_name']} ({cleaned['quantity']} {cleaned['unit']}) under {cleaned['category']}",
    )
    db.commit()
    return item_id


def update_inventory_item(db, item_id: int, cleaned: dict) -> bool:
    existing = get_inventory_item(db, item_id)
    if not existing:
        return False
    ts = now_str()
    prev_qty = existing["quantity"]
    new_qty = cleaned["quantity"]
    delta = round(new_qty - prev_qty, 2)

    db.execute(
        """
        UPDATE inventory_items
        SET item_name = ?, category = ?, quantity = ?, unit = ?, min_stock = ?, notes = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            cleaned["item_name"],
            cleaned["category"],
            new_qty,
            cleaned["unit"],
            cleaned["min_stock"],
            cleaned["notes"],
            ts,
            item_id,
        ),
    )
    if delta != 0:
        db.execute(
            """
            INSERT INTO inventory_logs (item_id, item_name, change_type, delta, previous_qty, new_qty, note, created_at)
            VALUES (?, ?, 'edit', ?, ?, ?, 'Quantity adjusted during item edit', ?)
            """,
            (item_id, cleaned["item_name"], delta, prev_qty, new_qty, ts),
        )
    log_activity(db, "inventory", "Updated", f"Updated inventory details for {cleaned['item_name']}")
    db.commit()
    return True


def adjust_inventory_stock(db, item_id: int, mode: str, amount: float, note: str = "") -> tuple[bool, str]:
    existing = get_inventory_item(db, item_id)
    if not existing:
        return False, "Inventory item not found."
    if amount <= 0:
        return False, "Adjustment amount must be greater than zero."

    prev_qty = existing["quantity"]
    if mode == "restock":
        new_qty = round(prev_qty + amount, 2)
        delta = round(amount, 2)
        change_type = "restock"
        action_label = "Restocked"
    elif mode == "usage":
        if amount > prev_qty:
            return False, f"Cannot deduct {amount} {existing['unit']} when only {prev_qty} {existing['unit']} is in stock."
        new_qty = round(prev_qty - amount, 2)
        delta = round(-amount, 2)
        change_type = "usage"
        action_label = "Issued"
    else:
        return False, "Invalid stock adjustment mode."

    ts = now_str()
    db.execute(
        "UPDATE inventory_items SET quantity = ?, updated_at = ? WHERE id = ?",
        (new_qty, ts, item_id),
    )
    db.execute(
        """
        INSERT INTO inventory_logs (item_id, item_name, change_type, delta, previous_qty, new_qty, note, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (item_id, existing["item_name"], change_type, delta, prev_qty, new_qty, note.strip() or f"{action_label} via quick update", ts),
    )
    log_activity(
        db,
        "inventory",
        action_label,
        f"{action_label} {existing['item_name']}: {prev_qty} -> {new_qty} {existing['unit']}",
    )
    db.commit()
    return True, f"Updated {existing['item_name']} stock to {new_qty} {existing['unit']}."


def delete_inventory_item(db, item_id: int) -> dict | None:
    existing = get_inventory_item(db, item_id)
    if not existing:
        return None
    db.execute("DELETE FROM inventory_items WHERE id = ?", (item_id,))
    log_activity(db, "inventory", "Removed", f"Deleted inventory item {existing['item_name']}")
    db.commit()
    return existing


def get_category_summaries(db) -> list[dict]:
    rows = db.execute(
        """
        SELECT category,
               COUNT(*) AS item_count,
               SUM(CASE WHEN quantity <= min_stock THEN 1 ELSE 0 END) AS low_count,
               ROUND(SUM(quantity), 2) AS total_qty,
               ROUND(SUM(min_stock), 2) AS total_min
        FROM inventory_items
        GROUP BY category
        """
    ).fetchall()
    by_cat = {r["category"]: dict(r) for r in rows}
    summary = []
    for cat in INVENTORY_CATEGORIES:
        entry = by_cat.get(
            cat,
            {"category": cat, "item_count": 0, "low_count": 0, "total_qty": 0.0, "total_min": 0.0},
        )
        summary.append(entry)
    return summary


def list_inventory_logs(db, limit: int = 25) -> list[dict]:
    rows = db.execute(
        "SELECT * FROM inventory_logs ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]
