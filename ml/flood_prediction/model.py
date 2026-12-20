from __future__ import annotations

from typing import Any


# Approximate district-headquarters reference coordinates, used to place map
# nodes and request grid weather. These are not administrative boundary data.
ZONES: list[dict[str, Any]] = [
    {"id": "adilabad", "name": "Adilabad", "latitude": 19.6641, "longitude": 78.5320, "vulnerability": 0.58, "drainage_stress": 0.42},
    {"id": "bhadradri-kothagudem", "name": "Bhadradri Kothagudem", "latitude": 17.5515, "longitude": 80.6178, "vulnerability": 0.61, "drainage_stress": 0.43},
    {"id": "hanumakonda", "name": "Hanumakonda", "latitude": 18.0001, "longitude": 79.5881, "vulnerability": 0.58, "drainage_stress": 0.62},
    {"id": "hyderabad", "name": "Hyderabad", "latitude": 17.3850, "longitude": 78.4867, "vulnerability": 0.62, "drainage_stress": 0.66},
    {"id": "jagtial", "name": "Jagtial", "latitude": 18.7947, "longitude": 78.9120, "vulnerability": 0.54, "drainage_stress": 0.45},
    {"id": "jangaon", "name": "Jangaon", "latitude": 17.7260, "longitude": 79.1520, "vulnerability": 0.51, "drainage_stress": 0.41},
    {"id": "jayashankar-bhupalpally", "name": "Jayashankar Bhupalpally", "latitude": 18.4300, "longitude": 79.8600, "vulnerability": 0.57, "drainage_stress": 0.44},
    {"id": "jogulamba-gadwal", "name": "Jogulamba Gadwal", "latitude": 16.2300, "longitude": 77.8050, "vulnerability": 0.56, "drainage_stress": 0.40},
    {"id": "kamareddy", "name": "Kamareddy", "latitude": 18.3229, "longitude": 78.3347, "vulnerability": 0.52, "drainage_stress": 0.42},
    {"id": "karimnagar", "name": "Karimnagar", "latitude": 18.4386, "longitude": 79.1288, "vulnerability": 0.57, "drainage_stress": 0.57},
    {"id": "khammam", "name": "Khammam", "latitude": 17.2473, "longitude": 80.1514, "vulnerability": 0.59, "drainage_stress": 0.55},
    {"id": "kumuram-bheem", "name": "Kumuram Bheem", "latitude": 19.3619, "longitude": 79.2842, "vulnerability": 0.58, "drainage_stress": 0.43},
    {"id": "mahabubabad", "name": "Mahabubabad", "latitude": 17.5974, "longitude": 80.0022, "vulnerability": 0.53, "drainage_stress": 0.42},
    {"id": "mahabubnagar", "name": "Mahabubnagar", "latitude": 16.7488, "longitude": 77.9851, "vulnerability": 0.58, "drainage_stress": 0.49},
    {"id": "mancherial", "name": "Mancherial", "latitude": 18.8756, "longitude": 79.4591, "vulnerability": 0.56, "drainage_stress": 0.53},
    {"id": "medak", "name": "Medak", "latitude": 18.0457, "longitude": 78.2608, "vulnerability": 0.54, "drainage_stress": 0.42},
    {"id": "medchal-malkajgiri", "name": "Medchal-Malkajgiri", "latitude": 17.4474, "longitude": 78.5261, "vulnerability": 0.63, "drainage_stress": 0.65},
    {"id": "mulugu", "name": "Mulugu", "latitude": 18.1900, "longitude": 79.9431, "vulnerability": 0.54, "drainage_stress": 0.42},
    {"id": "nagarkurnool", "name": "Nagarkurnool", "latitude": 16.4827, "longitude": 78.3244, "vulnerability": 0.56, "drainage_stress": 0.43},
    {"id": "nalgonda", "name": "Nalgonda", "latitude": 17.0575, "longitude": 79.2684, "vulnerability": 0.58, "drainage_stress": 0.49},
    {"id": "narayanpet", "name": "Narayanpet", "latitude": 16.7420, "longitude": 77.4950, "vulnerability": 0.54, "drainage_stress": 0.40},
    {"id": "nirmal", "name": "Nirmal", "latitude": 19.0964, "longitude": 78.3436, "vulnerability": 0.55, "drainage_stress": 0.43},
    {"id": "nizamabad", "name": "Nizamabad", "latitude": 18.6725, "longitude": 78.0941, "vulnerability": 0.59, "drainage_stress": 0.55},
    {"id": "peddapalli", "name": "Peddapalli", "latitude": 18.6131, "longitude": 79.3747, "vulnerability": 0.55, "drainage_stress": 0.48},
    {"id": "rajanna-sircilla", "name": "Rajanna Sircilla", "latitude": 18.3881, "longitude": 78.8147, "vulnerability": 0.53, "drainage_stress": 0.42},
    {"id": "rangareddy", "name": "Rangareddy", "latitude": 17.1900, "longitude": 78.6300, "vulnerability": 0.61, "drainage_stress": 0.56},
    {"id": "sangareddy", "name": "Sangareddy", "latitude": 17.6193, "longitude": 78.0867, "vulnerability": 0.55, "drainage_stress": 0.48},
    {"id": "siddipet", "name": "Siddipet", "latitude": 18.1018, "longitude": 78.8520, "vulnerability": 0.53, "drainage_stress": 0.42},
    {"id": "suryapet", "name": "Suryapet", "latitude": 17.1415, "longitude": 79.6236, "vulnerability": 0.57, "drainage_stress": 0.47},
    {"id": "vikarabad", "name": "Vikarabad", "latitude": 17.3384, "longitude": 77.9044, "vulnerability": 0.56, "drainage_stress": 0.42},
    {"id": "wanaparthy", "name": "Wanaparthy", "latitude": 16.3623, "longitude": 78.0622, "vulnerability": 0.53, "drainage_stress": 0.40},
    {"id": "warangal", "name": "Warangal", "latitude": 17.9689, "longitude": 79.5941, "vulnerability": 0.60, "drainage_stress": 0.63},
    {"id": "yadadri-bhuvanagiri", "name": "Yadadri Bhuvanagiri", "latitude": 17.5153, "longitude": 78.8856, "vulnerability": 0.54, "drainage_stress": 0.45},
]


def _label(score: int) -> str:
    if score >= 75:
        return "Severe"
    if score >= 55:
        return "High"
    if score >= 35:
        return "Elevated"
    return "Low"


def score_zones(
    rainfall_mm_h: float,
    observations: dict[str, dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Return a transparent demo flood-screen score for each district node."""
    rainfall = max(0.0, min(100.0, float(rainfall_mm_h)))
    observed = observations or {}
    scored: list[dict[str, Any]] = []
    for zone in ZONES:
        local = observed.get(zone["id"], {})
        local_rain = max(rainfall, float(local.get("rainfall_intensity_mm_h") or 0))
        score = round(
            12 + zone["vulnerability"] * 38 + zone["drainage_stress"] * 24 + local_rain * 1.25
        )
        bounded = min(100, score)
        scored.append(
            {
                **zone,
                "score": bounded,
                "risk_level": _label(bounded),
                "data_quality": "illustrative susceptibility + weather model",
                "weather": local,
            }
        )
    return sorted(scored, key=lambda item: item["score"], reverse=True)
