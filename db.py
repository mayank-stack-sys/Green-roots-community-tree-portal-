"""SQLite database connection management, schema creation, and initial seed data."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from flask import current_app, g

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'admin')),
    guardian_xp INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS trees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tree_code TEXT NOT NULL UNIQUE,
    species TEXT NOT NULL,
    nickname TEXT NOT NULL DEFAULT '',
    location_text TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    planted_date TEXT NOT NULL,
    condition TEXT NOT NULL DEFAULT 'Healthy' CHECK (condition IN ('Healthy', 'Needs Care', 'Critical')),
    notes TEXT NOT NULL DEFAULT '',
    photo_url TEXT NOT NULL DEFAULT '',
    cheers_count INTEGER NOT NULL DEFAULT 0,
    water_count INTEGER NOT NULL DEFAULT 0,
    last_watered_at TEXT,
    created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    adopted_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    adopted_at TEXT,
    adoption_note TEXT NOT NULL DEFAULT '',
    guardian_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    guardian_since TEXT,
    guardian_streak INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tree_cheers (
    tree_id INTEGER NOT NULL REFERENCES trees(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (tree_id, user_id)
);

CREATE TABLE IF NOT EXISTS watering_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tree_id INTEGER NOT NULL REFERENCES trees(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    notes TEXT NOT NULL DEFAULT '',
    watered_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS health_checks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tree_id INTEGER REFERENCES trees(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    score INTEGER NOT NULL,
    predicted_condition TEXT NOT NULL CHECK (predicted_condition IN ('Healthy', 'Needs Care', 'Critical')),
    issues_json TEXT NOT NULL DEFAULT '[]',
    recommendations_json TEXT NOT NULL DEFAULT '[]',
    symptoms_json TEXT NOT NULL DEFAULT '{}',
    photo_url TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'local-ai',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drives (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    location_text TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    drive_date TEXT NOT NULL,
    target_trees INTEGER NOT NULL DEFAULT 25,
    description TEXT NOT NULL DEFAULT '',
    host_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drive_attendees (
    drive_id INTEGER NOT NULL REFERENCES drives(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    joined_at TEXT NOT NULL,
    PRIMARY KEY (drive_id, user_id)
);

CREATE TABLE IF NOT EXISTS challenges (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    goal_count INTEGER NOT NULL DEFAULT 10,
    challenge_type TEXT NOT NULL DEFAULT 'plant_trees'
        CHECK (challenge_type IN ('plant_trees', 'water_trees', 'health_checks')),
    badge_name TEXT NOT NULL DEFAULT 'Green Champion',
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    created_by INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS challenge_participants (
    challenge_id INTEGER NOT NULL REFERENCES challenges(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    progress INTEGER NOT NULL DEFAULT 0,
    joined_at TEXT NOT NULL,
    completed_at TEXT,
    PRIMARY KEY (challenge_id, user_id)
);

CREATE TABLE IF NOT EXISTS incident_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_code TEXT NOT NULL UNIQUE,
    tree_id INTEGER REFERENCES trees(id) ON DELETE SET NULL,
    location_text TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    severity TEXT NOT NULL DEFAULT 'High' CHECK (severity IN ('Low', 'Medium', 'High', 'Emergency')),
    description TEXT NOT NULL,
    photo_url TEXT NOT NULL DEFAULT '',
    reporter_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reporter_name TEXT NOT NULL DEFAULT 'Anonymous',
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Investigating', 'Resolved', 'Dismissed')),
    admin_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def get_db() -> sqlite3.Connection:
    """Return a per-request SQLite connection with row dict access."""
    if "db" not in g:
        db_path = current_app.config["DATABASE_PATH"]
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        g.db = conn
    return g.db


def close_db(_exc: BaseException | None = None) -> None:
    """Close the per-request SQLite connection if opened."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db(seed: bool = True) -> None:
    """Initialize all database tables and optionally populate demo records."""
    db = get_db()
    db.executescript(SCHEMA_SQL)
    db.commit()
    if seed:
        existing = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing == 0:
            seed_database(db)


def seed_database(db: sqlite3.Connection) -> None:
    """Insert realistic community demo users, trees, drives, challenges, and reports."""
    from auth import hash_password

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    today = date.today()

    users_seed = [
        ("admin", "Kartikey Krishna", "admin@greenroots.local", "admin123", "admin", 320),
        ("mayank", "Mayank Kumar", "mayank@greenroots.local", "member123", "member", 145),
        ("manish", "Manish Yadav", "manish@greenroots.local", "member123", "member", 85),
    ]
    user_ids: dict[str, int] = {}
    for uname, dname, email, pw, role, xp in users_seed:
        cur = db.execute(
            "INSERT INTO users (username, display_name, email, password_hash, role, guardian_xp, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (uname, dname, email, hash_password(pw), role, xp, now_iso),
        )
        user_ids[uname] = int(cur.lastrowid)

    # Coordinates centered around Bengaluru / CMRIT Brookefield campus neighbourhood
    trees_seed = [
        (
            "GR-1001",
            "Neem",
            "Sentinel Neem",
            "CMRIT Main Avenue Gate",
            12.9665,
            77.7118,
            (today - timedelta(days=760)).isoformat(),
            "Healthy",
            "Thriving shade tree planted near the south entrance.",
            6,
            18,
            (now - timedelta(days=2)).isoformat(),
            user_ids["admin"],
            user_ids["mayank"],
            (now - timedelta(days=90)).isoformat(),
            "Checking soil moisture every weekend!",
            user_ids["mayank"],
            (now - timedelta(days=90)).isoformat(),
            7,
        ),
        (
            "GR-1002",
            "Peepal",
            "Corner Peepal",
            "AECS Layout Park North",
            12.9688,
            77.7145,
            (today - timedelta(days=520)).isoformat(),
            "Healthy",
            "Strong canopy; birds nesting on upper branches.",
            4,
            12,
            (now - timedelta(days=1)).isoformat(),
            user_ids["mayank"],
            None,
            None,
            "",
            user_ids["admin"],
            (now - timedelta(days=120)).isoformat(),
            11,
        ),
        (
            "GR-1003",
            "Mango",
            "Alphonso Sapling",
            "Kundalahalli Lake Trail",
            12.9642,
            77.7165,
            (today - timedelta(days=140)).isoformat(),
            "Needs Care",
            "Young sapling showing slight dry soil near roots; needs extra mulching.",
            5,
            7,
            (now - timedelta(days=4)).isoformat(),
            user_ids["manish"],
            user_ids["manish"],
            (now - timedelta(days=30)).isoformat(),
            "Adopting for summer watering support.",
            user_ids["manish"],
            (now - timedelta(days=30)).isoformat(),
            3,
        ),
        (
            "GR-1004",
            "Banyan",
            "Heritage Banyan",
            "Brookefield Community Circle",
            12.9695,
            77.7102,
            (today - timedelta(days=1450)).isoformat(),
            "Healthy",
            "Community landmark sapling growing rapidly with bamboo guard.",
            11,
            24,
            (now - timedelta(days=5)).isoformat(),
            user_ids["admin"],
            None,
            None,
            "",
            None,
            None,
            0,
        ),
        (
            "GR-1005",
            "Bamboo",
            "Lakeside Cluster",
            "Kundalahalli East Bund",
            12.9631,
            77.7191,
            (today - timedelta(days=95)).isoformat(),
            "Critical",
            "Leaves yellowing on outer culms; urgent watering and compost needed.",
            2,
            3,
            (now - timedelta(days=6)).isoformat(),
            user_ids["mayank"],
            None,
            None,
            "",
            None,
            None,
            0,
        ),
        (
            "GR-1006",
            "Gulmohar",
            "Library Flame",
            "ITPL Backroad Median",
            12.9712,
            77.7152,
            (today - timedelta(days=410)).isoformat(),
            "Healthy",
            "Recently pruned lower shoots for pedestrian clearance.",
            3,
            9,
            (now - timedelta(days=3)).isoformat(),
            user_ids["manish"],
            user_ids["admin"],
            (now - timedelta(days=45)).isoformat(),
            "Adopted by campus eco-club.",
            user_ids["admin"],
            (now - timedelta(days=45)).isoformat(),
            5,
        ),
    ]

    tree_ids: list[int] = []
    for row in trees_seed:
        cur = db.execute(
            """
            INSERT INTO trees (
                tree_code, species, nickname, location_text, latitude, longitude,
                planted_date, condition, notes, photo_url, cheers_count, water_count,
                last_watered_at, created_by, adopted_by, adopted_at, adoption_note,
                guardian_id, guardian_since, guardian_streak, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (*row, now_iso, now_iso),
        )
        tid = int(cur.lastrowid)
        tree_ids.append(tid)
        db.execute(
            "INSERT INTO watering_logs (tree_id, user_id, notes, watered_at) VALUES (?, ?, ?, ?)",
            (tid, row[12], "Initial watering log", row[11]),
        )

    # Seed a sample AI health check for GR-1005 (Critical)
    db.execute(
        """
        INSERT INTO health_checks (
            tree_id, user_id, score, predicted_condition, issues_json,
            recommendations_json, symptoms_json, photo_url, source, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?)
        """,
        (
            tree_ids[4],
            user_ids["mayank"],
            42,
            "Critical",
            json.dumps(["Severe Moisture Deficit", "Chlorosis / Nutrient Stress"]),
            json.dumps([
                "Deep-water 15-20L around root zone immediately.",
                "Apply organic compost and 5cm mulch ring to retain moisture.",
                "Re-check leaf turgor in 48 hours.",
            ]),
            json.dumps({"leaf_yellowing": True, "soil_dry": True, "wilting": True}),
            "local-ai",
            (now - timedelta(days=1)).isoformat(),
        ),
    )

    # Seed plantation drives
    d1 = db.execute(
        """
        INSERT INTO drives (title, location_text, latitude, longitude, drive_date, target_trees, description, host_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Brookefield Monsoon Canopy Drive",
            "AECS Layout Green Belt",
            12.9685,
            77.7138,
            (today + timedelta(days=6)).isoformat(),
            40,
            "Planting 40 native Neem, Pongamia, and Jamun saplings with tree guards.",
            user_ids["admin"],
            now_iso,
        ),
    ).lastrowid
    d2 = db.execute(
        """
        INSERT INTO drives (title, location_text, latitude, longitude, drive_date, target_trees, description, host_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Kundalahalli Lake Restoration Morning",
            "Kundalahalli Lake South Walk",
            12.9638,
            77.7172,
            (today + timedelta(days=14)).isoformat(),
            60,
            "Community mulching, weeding, and lakeside bamboo & banyan planting.",
            user_ids["mayank"],
            now_iso,
        ),
    ).lastrowid

    db.execute(
        "INSERT INTO drive_attendees (drive_id, user_id, joined_at) VALUES (?, ?, ?)",
        (d1, user_ids["admin"], now_iso),
    )
    db.execute(
        "INSERT INTO drive_attendees (drive_id, user_id, joined_at) VALUES (?, ?, ?)",
        (d1, user_ids["mayank"], now_iso),
    )
    db.execute(
        "INSERT INTO drive_attendees (drive_id, user_id, joined_at) VALUES (?, ?, ?)",
        (d2, user_ids["mayank"], now_iso),
    )
    db.execute(
        "INSERT INTO drive_attendees (drive_id, user_id, joined_at) VALUES (?, ?, ?)",
        (d2, user_ids["manish"], now_iso),
    )

    # Seed community plantation challenges
    c1 = db.execute(
        """
        INSERT INTO challenges (title, description, goal_count, challenge_type, badge_name, start_date, end_date, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Neighbourhood 5-Tree Planter",
            "Register 5 newly planted native trees with GPS pins and QR tags.",
            5,
            "plant_trees",
            "Canopy Pioneer",
            (today - timedelta(days=15)).isoformat(),
            (today + timedelta(days=45)).isoformat(),
            user_ids["admin"],
            now_iso,
        ),
    ).lastrowid
    c2 = db.execute(
        """
        INSERT INTO challenges (title, description, goal_count, challenge_type, badge_name, start_date, end_date, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "10-Day Hydration Hero",
            "Log 10 watering visits across community saplings in need of care.",
            10,
            "water_trees",
            "Hydration Hero",
            (today - timedelta(days=10)).isoformat(),
            (today + timedelta(days=30)).isoformat(),
            user_ids["mayank"],
            now_iso,
        ),
    ).lastrowid
    c3 = db.execute(
        """
        INSERT INTO challenges (title, description, goal_count, challenge_type, badge_name, start_date, end_date, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "AI Tree Doctor Patrol",
            "Run 4 AI Tree Health Checks across your ward to spot pests or drought early.",
            4,
            "health_checks",
            "Forest Medic",
            (today - timedelta(days=5)).isoformat(),
            (today + timedelta(days=30)).isoformat(),
            user_ids["admin"],
            now_iso,
        ),
    ).lastrowid

    db.execute(
        "INSERT INTO challenge_participants (challenge_id, user_id, progress, joined_at) VALUES (?, ?, ?, ?)",
        (c1, user_ids["admin"], 2, now_iso),
    )
    db.execute(
        "INSERT INTO challenge_participants (challenge_id, user_id, progress, joined_at) VALUES (?, ?, ?, ?)",
        (c1, user_ids["mayank"], 2, now_iso),
    )
    db.execute(
        "INSERT INTO challenge_participants (challenge_id, user_id, progress, joined_at) VALUES (?, ?, ?, ?)",
        (c2, user_ids["mayank"], 4, now_iso),
    )
    db.execute(
        "INSERT INTO challenge_participants (challenge_id, user_id, progress, joined_at) VALUES (?, ?, ?, ?)",
        (c3, user_ids["manish"], 1, now_iso),
    )

    # Seed an illegal tree-cutting / limb-lopping incident report
    db.execute(
        """
        INSERT INTO incident_reports (
            report_code, tree_id, location_text, latitude, longitude, severity,
            description, photo_url, reporter_id, reporter_name, status, admin_notes,
            created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?)
        """,
        (
            "INC-201",
            tree_ids[3],
            "Brookefield Community Circle East Corner",
            12.9697,
            77.7106,
            "High",
            "Unauthorized lower-branch cutting noticed near roadside hoarding sign.",
            user_ids["manish"],
            "Manish Yadav",
            "Investigating",
            "Forwarded to ward tree officer with GPS pin.",
            (now - timedelta(days=1)).isoformat(),
            now_iso,
        ),
    )

    db.commit()
