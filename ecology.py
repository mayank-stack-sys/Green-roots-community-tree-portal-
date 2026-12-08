"""Species ecology traits, Carbon/Oxygen impact math, and Smart Watering schedule engine."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

# Species traits:
# - co2_kg_yr: mature annual CO2 absorption (kg/year)
# - o2_kg_yr: mature annual O2 output (kg/year)
# - water_days: baseline interval in days for an established tree
# - drought_tolerance: 'high' | 'medium' | 'low'
SPECIES_TRAITS: dict[str, dict[str, Any]] = {
    "neem": {"co2_kg_yr": 26.0, "o2_kg_yr": 19.0, "water_days": 7, "drought_tolerance": "high"},
    "banyan": {"co2_kg_yr": 38.0, "o2_kg_yr": 27.5, "water_days": 6, "drought_tolerance": "high"},
    "peepal": {"co2_kg_yr": 34.0, "o2_kg_yr": 25.0, "water_days": 6, "drought_tolerance": "high"},
    "mango": {"co2_kg_yr": 24.0, "o2_kg_yr": 17.5, "water_days": 4, "drought_tolerance": "medium"},
    "ashoka": {"co2_kg_yr": 21.0, "o2_kg_yr": 15.2, "water_days": 5, "drought_tolerance": "medium"},
    "gulmohar": {"co2_kg_yr": 23.0, "o2_kg_yr": 16.8, "water_days": 5, "drought_tolerance": "medium"},
    "teak": {"co2_kg_yr": 29.0, "o2_kg_yr": 21.0, "water_days": 6, "drought_tolerance": "medium"},
    "oak": {"co2_kg_yr": 28.0, "o2_kg_yr": 20.5, "water_days": 5, "drought_tolerance": "medium"},
    "bamboo": {"co2_kg_yr": 35.0, "o2_kg_yr": 26.0, "water_days": 3, "drought_tolerance": "low"},
    "jamun": {"co2_kg_yr": 25.0, "o2_kg_yr": 18.2, "water_days": 4, "drought_tolerance": "medium"},
    "pongamia": {"co2_kg_yr": 22.0, "o2_kg_yr": 16.0, "water_days": 7, "drought_tolerance": "high"},
}

DEFAULT_TRAITS: dict[str, Any] = {
    "co2_kg_yr": 22.0,
    "o2_kg_yr": 16.0,
    "water_days": 5,
    "drought_tolerance": "medium",
}

CONDITION_MULTIPLIER: dict[str, float] = {
    "Healthy": 1.0,
    "Needs Care": 0.65,
    "Critical": 0.25,
}


def get_species_traits(species: str) -> dict[str, Any]:
    """Match a species string against known ecological profiles."""
    normalized = (species or "").strip().lower()
    for key, traits in SPECIES_TRAITS.items():
        if key in normalized:
            return traits
    return DEFAULT_TRAITS


def parse_date_safe(value: str | None) -> date | None:
    """Parse an ISO date or timestamp prefix (`YYYY-MM-DD`) safely."""
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def parse_datetime_safe(value: str | None) -> datetime | None:
    """Parse an ISO datetime string into a timezone-aware UTC datetime."""
    if not value:
        return None
    try:
        cleaned = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def compute_tree_age_years(planted_date: str | None, today: date | None = None) -> float:
    """Compute tree age in years (minimum 0.1 so newly planted saplings count)."""
    ref = today or date.today()
    planted = parse_date_safe(planted_date)
    if planted is None:
        return 1.0
    days = max((ref - planted).days, 1)
    return round(days / 365.25, 2)


def compute_tree_impact(
    species: str,
    planted_date: str | None,
    condition: str,
    today: date | None = None,
) -> dict[str, float]:
    """Estimate annual and cumulative CO2 absorbed and O2 produced (kg)."""
    traits = get_species_traits(species)
    age_years = compute_tree_age_years(planted_date, today=today)

    # Saplings ramp up from ~35% capacity in year 1 to 100% by year 5.
    maturity_factor = min(1.0, 0.35 + (age_years / 5.0) * 0.65)
    cond_factor = CONDITION_MULTIPLIER.get(condition, 0.75)

    annual_co2 = round(traits["co2_kg_yr"] * maturity_factor * cond_factor, 2)
    annual_o2 = round(traits["o2_kg_yr"] * maturity_factor * cond_factor, 2)

    # Cumulative estimate over active years with an average ramp factor.
    avg_ramp = (0.35 + maturity_factor) / 2.0
    lifetime_co2 = round(traits["co2_kg_yr"] * age_years * avg_ramp * cond_factor, 2)
    lifetime_o2 = round(traits["o2_kg_yr"] * age_years * avg_ramp * cond_factor, 2)

    return {
        "age_years": age_years,
        "annual_co2_kg": annual_co2,
        "annual_o2_kg": annual_o2,
        "lifetime_co2_kg": lifetime_co2,
        "lifetime_o2_kg": lifetime_o2,
        "maturity_pct": round(maturity_factor * 100, 1),
    }


def compute_watering_status(
    species: str,
    planted_date: str | None,
    condition: str,
    last_watered_at: str | None,
    weather_temp_c: float | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Calculate smart watering interval, next due date, and urgency level."""
    ref_now = now or datetime.now(timezone.utc)
    traits = get_species_traits(species)
    base_days = float(traits["water_days"])
    age_years = compute_tree_age_years(planted_date, today=ref_now.date())

    # Saplings (< 1 yr) require water roughly twice as often; trees 1-3 yr ~1.4x.
    if age_years < 1.0:
        base_days *= 0.5
    elif age_years < 3.0:
        base_days *= 0.75

    # Stressed trees need closer attention.
    if condition == "Critical":
        base_days *= 0.6
    elif condition == "Needs Care":
        base_days *= 0.8

    # Optional hot-weather adjustment (> 33°C reduces interval by 25%).
    if weather_temp_c is not None and weather_temp_c >= 33.0:
        base_days *= 0.75

    interval_days = max(1, round(base_days))

    last_dt = parse_datetime_safe(last_watered_at) or parse_datetime_safe(planted_date)
    if last_dt is None:
        last_dt = ref_now - timedelta(days=interval_days + 1)

    next_due = last_dt + timedelta(days=interval_days)
    hours_until_due = (next_due - ref_now).total_seconds() / 3600.0
    days_since = max(0.0, (ref_now - last_dt).total_seconds() / 86400.0)

    if hours_until_due < -12:
        urgency = "Overdue"
    elif hours_until_due <= 24:
        urgency = "Due Today"
    elif hours_until_due <= 48:
        urgency = "Upcoming"
    else:
        urgency = "Hydrated"

    return {
        "interval_days": interval_days,
        "drought_tolerance": traits["drought_tolerance"],
        "days_since_watered": round(days_since, 1),
        "next_water_due": next_due.isoformat(),
        "urgency": urgency,
        "hours_until_due": round(hours_until_due, 1),
    }


def guardian_tier(xp: int) -> dict[str, Any]:
    """Map guardian XP points to badge tier and next milestone."""
    if xp >= 250:
        return {"tier": "Forest Guardian", "badge": "Canopy Legend", "next_xp": None}
    if xp >= 100:
        return {"tier": "Canopy Keeper", "badge": "Root Protector", "next_xp": 250}
    if xp >= 30:
        return {"tier": "Sapling Steward", "badge": "Water Bearer", "next_xp": 100}
    return {"tier": "New Steward", "badge": "First Sprout", "next_xp": 30}
