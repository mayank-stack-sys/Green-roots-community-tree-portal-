# GreenRoots – Community Tree Portal

A full-stack **Python + Flask + SQLite** web portal for registering planted trees, tracking health, coordinating drives, and protecting neighbourhood green cover.

## Implemented Features

1. **SQLite & Python Backend (`app.py`, `db.py`, `auth.py`)**
   - SQLite with `PRAGMA foreign_keys = ON` and WAL mode.
   - Salted `PBKDF2-HMAC-SHA256` password hashing, signed `HTTPOnly` session cookies, login rate-limiting, and server-side RBAC (`Visitor`, `Member`, `Administrator`).
2. **Interactive Tree Map & Registry (`/`, `/api/trees`)**
   - Leaflet + OpenStreetMap interactive map with color-coded condition & adoption markers and click-to-fill GPS coordinates.
   - Search, filter (condition, adoption, watering urgency), sort, photo uploads, JSON export, and Admin JSON bulk import.
3. **Tree Adoption System (`/api/trees/<id>/adopt`)**
   - Members can adopt available trees with custom dedication notes or release adoption.
4. **QR Code Tree Identity (`/tree/<tree_code>`, `/api/trees/<tree_code>/qr.svg`)**
   - Every tree receives a unique `GR-XXXX` code, downloadable SVG QR code, and printable public Tree Plaque page showing care & AI check history.
5. **AI-Based Tree Health Checker (`health_ai.py`, `/api/health-check`)**
   - Dual-mode analyzer: client-side `<canvas>` leaf chlorophyll/chlorosis/necrosis color scanning + weighted symptom diagnostics out of the box, plus optional **Gemini Vision** (`GEMINI_API_KEY`) when configured.
6. **Community Plantation Challenges & Drives (`/api/challenges`, `/api/drives`)**
   - Create and join challenges (`plant_trees`, `water_trees`, `health_checks`) with automatic progress tracking and badge completion; host & RSVP to plantation drives with real per-person attendance.
7. **Tree Guardian System (`/api/trees/<id>/guardian`, `/api/guardians`)**
   - Claim stewardship, build watering streaks, earn Guardian XP, and unlock tiers (`New Steward`, `Sapling Steward`, `Canopy Keeper`, `Forest Guardian`).
8. **Carbon Footprint & Oxygen Impact Dashboard (`/api/dashboard`, `ecology.py`)**
   - Species-, age-, and health-adjusted annual/lifetime CO₂ absorption and O₂ production estimates, car-km equivalents, personal impact stats, and contributor leaderboard.
9. **Report Illegal Tree Cutting (`/api/incidents`)**
   - GPS-pinned, photo-backed incident reporting (anonymous or signed-in) with an Administrator triage workflow (`Open`, `Investigating`, `Resolved`, `Dismissed`).
10. **Smart Watering Reminders (`/api/reminders`, `/api/trees/<tree_code>/watering.ics`)**
    - Species drought tolerance + sapling age + condition + ambient temperature interval calculator, browser notification support, and `.ics` calendar reminder export.

## Setup & Run (Python 3.10+)

### Windows (PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

### macOS / Linux
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

### Demo Accounts (Seeded Automatically on First Run)
- **Administrator:** `admin` / `admin123`
- **Member:** `mayank` / `member123` or `manish` / `member123`

### Optional Gemini Vision Integration
Set `GEMINI_API_KEY` in your environment before running `python app.py` to upgrade photo-based AI Tree Health Checks with Gemini multimodal analysis.

## Running Automated Tests
```powershell
pytest -v
```
