CREATE TABLE IF NOT EXISTS children (
    id SERIAL PRIMARY KEY,
    child_code TEXT UNIQUE NOT NULL,
    full_name TEXT NOT NULL,
    dob TEXT NOT NULL,
    sex TEXT NOT NULL CHECK (sex IN ('Female', 'Male', 'Prefer not to say')),
    caregiver_name TEXT NOT NULL,
    caregiver_relation TEXT NOT NULL DEFAULT 'Parent / Guardian',
    contact_phone TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS growth_records (
    id SERIAL PRIMARY KEY,
    child_id INTEGER NOT NULL,
    recorded_date TEXT NOT NULL,
    weight_kg REAL NOT NULL CHECK (weight_kg > 0 AND weight_kg <= 60),
    height_cm REAL NOT NULL CHECK (height_cm > 0 AND height_cm <= 160),
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (child_id) REFERENCES children(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS inventory_items (
    id SERIAL PRIMARY KEY,
    item_name TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('Grains', 'Pulses', 'Vegetables', 'Fruits', 'Dairy', 'Other')),
    quantity REAL NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    unit TEXT NOT NULL,
    min_stock REAL NOT NULL DEFAULT 0 CHECK (min_stock >= 0),
    notes TEXT DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS inventory_logs (
    id SERIAL PRIMARY KEY,
    item_id INTEGER NOT NULL,
    item_name TEXT NOT NULL,
    change_type TEXT NOT NULL CHECK (change_type IN ('initial', 'restock', 'usage', 'adjustment', 'edit')),
    delta REAL NOT NULL,
    previous_qty REAL NOT NULL,
    new_qty REAL NOT NULL,
    note TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (item_id) REFERENCES inventory_items(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS activity_logs (
    id SERIAL PRIMARY KEY,
    entity_type TEXT NOT NULL CHECK (entity_type IN ('child', 'growth', 'inventory', 'settings', 'backup')),
    action TEXT NOT NULL,
    summary TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_growth_child_date ON growth_records(child_id, recorded_date);
CREATE INDEX IF NOT EXISTS idx_inventory_category ON inventory_items(category);
CREATE INDEX IF NOT EXISTS idx_activity_created ON activity_logs(created_at DESC);
