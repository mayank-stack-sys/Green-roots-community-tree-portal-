"""AI-based Tree Health Checker (symptom + leaf-color heuristic engine + optional Gemini Vision)."""

from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from typing import Any


def _call_gemini_vision(
    api_key: str,
    species: str,
    symptoms: dict[str, Any],
    image_bytes: bytes,
    mime_type: str,
) -> dict[str, Any] | None:
    """Optionally query Gemini multimodal REST API if GEMINI_API_KEY is configured."""
    if not api_key or not image_bytes:
        return None
    prompt = (
        "You are an urban forestry arborist AI. Analyze this tree/leaf image "
        f"(species hint: {species or 'Unknown'}) along with reported symptoms: "
        f"{json.dumps(symptoms)}. Respond strictly as JSON with keys: "
        '"score" (integer 0-100), '
        '"predicted_condition" ("Healthy" | "Needs Care" | "Critical"), '
        '"issues" (array of short strings), '
        '"recommendations" (array of 3-4 actionable strings), '
        '"summary" (1 concise sentence).'
    )
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": base64.b64encode(image_bytes).decode("ascii"),
                        }
                    },
                ]
            }
        ],
        "generationConfig": {"response_mime_type": "application/json"},
    }
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"gemini-2.5-flash:generateContent?key={api_key}"
    )
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        text = body["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        condition = parsed.get("predicted_condition", "Needs Care")
        if condition not in ("Healthy", "Needs Care", "Critical"):
            condition = "Needs Care"
        score = max(0, min(100, int(parsed.get("score", 70))))
        return {
            "score": score,
            "predicted_condition": condition,
            "issues": list(parsed.get("issues", []))[:6],
            "recommendations": list(parsed.get("recommendations", []))[:5],
            "summary": str(parsed.get("summary", "AI visual tree health assessment completed.")),
            "source": "gemini-vision",
        }
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
        return None


def analyze_tree_health(
    species: str = "",
    symptoms: dict[str, Any] | None = None,
    image_metrics: dict[str, Any] | None = None,
    image_bytes: bytes | None = None,
    mime_type: str = "image/jpeg",
    gemini_api_key: str = "",
) -> dict[str, Any]:
    """Run tree health diagnostics using Gemini Vision (if available) or local CV/symptom AI."""
    symptoms = symptoms or {}
    image_metrics = image_metrics or {}

    key = gemini_api_key or os.environ.get("GEMINI_API_KEY", "").strip()
    if key and image_bytes:
        remote = _call_gemini_vision(key, species, symptoms, image_bytes, mime_type)
        if remote is not None:
            return remote

    score = 94
    issues: list[str] = []
    recommendations: list[str] = []

    # 1. Visual color-spectrum analysis (extracted by client canvas from uploaded leaf/bark photo)
    green_ratio = float(image_metrics.get("green_ratio", 0.0) or 0.0)
    yellow_ratio = float(image_metrics.get("yellow_ratio", 0.0) or 0.0)
    brown_ratio = float(image_metrics.get("brown_ratio", 0.0) or 0.0)
    has_image_metrics = bool(image_metrics.get("analyzed"))

    if has_image_metrics:
        if yellow_ratio >= 0.18:
            penalty = min(28, int(yellow_ratio * 85))
            score -= penalty
            issues.append(
                f"Leaf Chlorosis Detected ({round(yellow_ratio * 100)}% yellow foliage tone)"
            )
            recommendations.append(
                "Check nitrogen/iron levels; enrich root basin with vermicompost or balanced organic fertilizer."
            )
        if brown_ratio >= 0.14:
            penalty = min(32, int(brown_ratio * 95))
            score -= penalty
            issues.append(
                f"Leaf Necrosis / Scorch Detected ({round(brown_ratio * 100)}% brown/dry pixels)"
            )
            recommendations.append(
                "Prune dead/spotted leaves cleanly and inspect for fungal blight or heat scorch."
            )
        if green_ratio < 0.18 and (yellow_ratio + brown_ratio) > 0.25:
            score -= 10
            issues.append("Low Chlorophyll Density in Sampled Canopy Photo")

    # 2. Structured symptom diagnostics
    symptom_rules = [
        (
            "leaf_yellowing",
            16,
            "Chlorosis / Nutrient Deficiency",
            "Apply nitrogen-rich compost tea and ensure soil drains properly without waterlogging.",
        ),
        (
            "brown_spots",
            18,
            "Fungal / Bacterial Leaf Spot",
            "Remove heavily spotted leaves from the ground and avoid overhead watering at dusk.",
        ),
        (
            "wilting",
            22,
            "Acute Drought / Root Stress",
            "Deep-water slowly at the drip line (10-20L) and add a 5cm organic mulch ring.",
        ),
        (
            "pests_visible",
            18,
            "Sap-Sucking or Defoliating Pests",
            "Spray cold-pressed neem oil solution (5ml/L) on leaf undersides early morning.",
        ),
        (
            "bark_damage",
            20,
            "Mechanical Bark / Stem Injury",
            "Install a protective bamboo or mesh tree guard and avoid trimming live bark.",
        ),
        (
            "soil_dry",
            15,
            "Dry Topsoil & Moisture Deficit",
            "Create a shallow watering basin around the trunk and water every 2-3 days until stable.",
        ),
    ]

    for field, penalty, label, rec in symptom_rules:
        if symptoms.get(field):
            score -= penalty
            if label not in issues:
                issues.append(label)
            if rec not in recommendations:
                recommendations.append(rec)

    notes_text = str(symptoms.get("notes", "")).lower()
    if any(word in notes_text for word in ("termite", "borer", "fungus", "rot", "broken")):
        score -= 12
        issues.append("Field Note Flagged Structural or Pest Risk")
        recommendations.append(
            "Request an in-person inspection by a Canopy Keeper or municipal arborist."
        )

    score = max(5, min(100, score))

    if score >= 75:
        condition = "Healthy"
    elif score >= 48:
        condition = "Needs Care"
    else:
        condition = "Critical"

    if not issues:
        issues.append("No major leaf stress, pest, or moisture anomalies detected")
    if not recommendations:
        recommendations.extend([
            "Continue current watering schedule and log a photo check-in every 2 weeks.",
            "Keep a 30cm weed-free mulch circle around the base.",
        ])

    species_label = species.strip() or "Tree"
    summary = (
        f"{species_label} scored {score}/100 ({condition}). "
        + ("Immediate care advised." if condition == "Critical" else
           "Targeted preventive care recommended." if condition == "Needs Care" else
           "Foliage and vigour indicators look strong.")
    )

    return {
        "score": score,
        "predicted_condition": condition,
        "issues": issues,
        "recommendations": recommendations,
        "summary": summary,
        "image_metrics_used": has_image_metrics,
        "source": "local-cv-symptom-ai",
    }
