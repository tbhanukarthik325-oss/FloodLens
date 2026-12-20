from __future__ import annotations

from collections import defaultdict, deque
from datetime import datetime, timezone
import hashlib
import hmac
import re
import secrets
from threading import Lock
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.database.store import (
    create_report,
    create_session,
    create_user,
    delete_session,
    find_user_by_email,
    get_session_user,
    get_user_profile,
    list_reports,
    update_alert_preferences,
    update_report_status,
)
from backend.services.weather import get_weather
from ml.flood_prediction.model import ZONES, score_zones


router = APIRouter(prefix="/api")
_request_times: dict[str, deque[float]] = defaultdict(deque)
_rate_lock = Lock()
_auth_request_times: dict[str, deque[float]] = defaultdict(deque)
_auth_rate_lock = Lock()
SESSION_COOKIE = "floodlens_session"
PASSWORD_ITERATIONS = 600_000


class ReportInput(BaseModel):
    zone_id: str = Field(min_length=2, max_length=48)
    issue_type: Literal[
        "Waterlogging", "Blocked drain", "Rising water", "Extreme heat",
        "Strong winds", "Cold night concern", "Other"
    ]
    severity: Literal["Low", "Medium", "High"]
    details: str = Field(min_length=5, max_length=600)


class ReportStatusInput(BaseModel):
    status: Literal["Received", "Reviewing", "Team dispatched", "Resolved"]


class SimulationInput(BaseModel):
    rainfall_mm_h: float = Field(ge=0, le=50)


class RegisterInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    display_name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    zone_id: str = Field(min_length=2, max_length=48)


class LoginInput(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


class AlertPreferencesInput(BaseModel):
    zone_id: str = Field(min_length=2, max_length=48)
    rain_enabled: bool
    heat_enabled: bool
    rain_threshold_mm_6h: float = Field(ge=5, le=100)
    heat_threshold_c: float = Field(ge=30, le=50)


def _allow_report(ip_address: str) -> bool:
    now = time.monotonic()
    with _rate_lock:
        bucket = _request_times[ip_address]
        while bucket and now - bucket[0] > 60:
            bucket.popleft()
        if len(bucket) >= 12:
            return False
        bucket.append(now)
        return True


def _allow_auth(ip_address: str) -> bool:
    now = time.monotonic()
    with _auth_rate_lock:
        bucket = _auth_request_times[ip_address]
        while bucket and now - bucket[0] > 60:
            bucket.popleft()
        if len(bucket) >= 8:
            return False
        bucket.append(now)
        return True


def _password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def _password_matches(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt_hex, expected_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations_text)
        ).hex()
        return hmac.compare_digest(actual, expected_hex)
    except (ValueError, TypeError):
        return False


def _email_or_422(email: str) -> str:
    normalised = email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalised):
        raise HTTPException(status_code=422, detail="Enter a valid email address.")
    return normalised


def _zone_or_422(zone_id: str) -> dict:
    zone = next((item for item in ZONES if item["id"] == zone_id.strip().lower()), None)
    if zone is None:
        raise HTTPException(status_code=422, detail="Choose a listed Telangana district.")
    return zone


def _authenticated_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    user = get_session_user(token) if token else None
    if user is None:
        raise HTTPException(status_code=401, detail="Sign in to manage your alert settings.")
    return user


def _set_session_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=30 * 24 * 60 * 60,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="lax",
        path="/",
    )


def _summary(zones: list[dict]) -> dict:
    counts = {"low": 0, "elevated": 0, "high": 0, "severe": 0}
    for zone in zones:
        counts[zone["risk_level"].lower()] += 1
    return {
        "zone_count": len(zones),
        "high_attention_count": counts["high"] + counts["severe"],
        "elevated_count": counts["elevated"],
        "counts": counts,
        "highest_zone": zones[0] if zones else None,
    }


def _zones_for_current_weather(weather: dict) -> tuple[list[dict], float]:
    observations = {
        item["zone_id"]: {key: value for key, value in item.items() if key != "hours"}
        for item in weather.get("districts", [])
        if item.get("zone_id")
    }
    effective_rain = max(
        (float(item.get("rainfall_intensity_mm_h") or 0) for item in observations.values()),
        default=0.0,
    )
    return score_zones(0, observations), round(effective_rain, 1)


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "service": "FloodLens",
        "time": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/auth/me")
def auth_me(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    user = get_session_user(token) if token else None
    return {"user": user}


@router.post("/auth/register", status_code=201)
def register(payload: RegisterInput, request: Request, response: Response) -> dict:
    ip_address = request.client.host if request.client else "unknown"
    if not _allow_auth(ip_address):
        raise HTTPException(status_code=429, detail="Please wait a minute before trying again.")
    zone = _zone_or_422(payload.zone_id)
    email = _email_or_422(payload.email)
    display_name = payload.display_name.strip()
    if not display_name:
        raise HTTPException(status_code=422, detail="Enter a display name.")
    user = create_user(
        email=email,
        display_name=display_name,
        password_hash=_password_hash(payload.password),
        zone_id=zone["id"],
    )
    if user is None:
        raise HTTPException(status_code=409, detail="An account already uses that email address.")
    token = secrets.token_urlsafe(32)
    create_session(int(user["id"]), token)
    _set_session_cookie(response, request, token)
    return {"user": user, "message": "Your FloodLens account is ready."}


@router.post("/auth/login")
def login(payload: LoginInput, request: Request, response: Response) -> dict:
    ip_address = request.client.host if request.client else "unknown"
    if not _allow_auth(ip_address):
        raise HTTPException(status_code=429, detail="Please wait a minute before trying again.")
    email = _email_or_422(payload.email)
    account = find_user_by_email(email)
    if account is None or not _password_matches(payload.password, account["password_hash"]):
        raise HTTPException(status_code=401, detail="Email or password did not match.")
    token = secrets.token_urlsafe(32)
    create_session(int(account["id"]), token)
    _set_session_cookie(response, request, token)
    return {"user": get_user_profile(int(account["id"])), "message": "Signed in to FloodLens."}


@router.post("/auth/logout")
def logout(request: Request, response: Response) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        delete_session(token)
    response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="lax")
    return {"message": "Signed out."}


@router.patch("/auth/preferences")
def save_alert_preferences(
    payload: AlertPreferencesInput,
    user: dict = Depends(_authenticated_user),
) -> dict:
    zone = _zone_or_422(payload.zone_id)
    updated = update_alert_preferences(
        user_id=int(user["id"]),
        zone_id=zone["id"],
        rain_enabled=payload.rain_enabled,
        heat_enabled=payload.heat_enabled,
        rain_threshold_mm_6h=payload.rain_threshold_mm_6h,
        heat_threshold_c=payload.heat_threshold_c,
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Account was not found.")
    return {"user": updated, "message": "Alert preferences saved."}


@router.get("/auth/alerts")
def account_alerts(user: dict = Depends(_authenticated_user)) -> dict:
    preferences = user["alerts"]
    zone = _zone_or_422(preferences["zone_id"])
    weather = get_weather()
    if not weather.get("available"):
        return {"available": False, "alerts": [], "message": "Live weather is temporarily unavailable."}
    district = next(
        (item for item in weather.get("districts", []) if item.get("zone_id") == zone["id"]),
        None,
    )
    if district is None:
        return {"available": False, "alerts": [], "message": "No current model output for this district."}
    alerts: list[dict] = []
    observed_at = district.get("observed_at") or weather.get("observed_at")
    rain_total = float(district.get("next_6h_mm") or 0)
    feels_like = district.get("apparent_temperature_c")
    if preferences["rain_enabled"] and rain_total >= preferences["rain_threshold_mm_6h"]:
        alerts.append(
            {
                "id": f"rain:{zone['id']}:{observed_at}",
                "type": "heavy-rain",
                "zone_id": zone["id"],
                "zone_name": zone["name"],
                "title": f"Heavy rain possible in {zone['name']}",
                "detail": f"The next 6 hours show {rain_total:.1f} mm of modeled rain (your alert line is {preferences['rain_threshold_mm_6h']:.0f} mm).",
                "metric": rain_total,
                "threshold": preferences["rain_threshold_mm_6h"],
                "observed_at": observed_at,
            }
        )
    if (
        preferences["heat_enabled"]
        and feels_like is not None
        and float(feels_like) >= preferences["heat_threshold_c"]
    ):
        alerts.append(
            {
                "id": f"heat:{zone['id']}:{observed_at}",
                "type": "high-heat",
                "zone_id": zone["id"],
                "zone_name": zone["name"],
                "title": f"High heat possible in {zone['name']}",
                "detail": f"Modeled feels-like temperature is {float(feels_like):.1f}°C (your alert line is {preferences['heat_threshold_c']:.0f}°C).",
                "metric": float(feels_like),
                "threshold": preferences["heat_threshold_c"],
                "observed_at": observed_at,
            }
        )
    return {"available": True, "alerts": alerts, "district": zone["name"], "observed_at": observed_at}


@router.get("/overview")
def overview() -> dict:
    weather = get_weather()
    zones, rainfall = _zones_for_current_weather(weather)
    recent_reports = list_reports(limit=30)
    open_reports = sum(report["status"] != "Resolved" for report in recent_reports)
    return {
        "city": "Telangana",
        "region": "All 33 districts, India",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "weather": weather,
        "rainfall_intensity_used_mm_h": rainfall,
        "zones": zones,
        "summary": _summary(zones),
        "reports": recent_reports,
        "open_reports_count": open_reports,
        "district_count": len(ZONES),
        "mode": "live district weather + prototype screening" if weather["available"] else "offline prototype",
    }


@router.get("/zones")
def zones() -> dict:
    weather = get_weather()
    scored, rainfall = _zones_for_current_weather(weather)
    return {
        "zones": scored,
        "weather_available": weather["available"],
        "rainfall_intensity_used_mm_h": rainfall,
        "geography_note": "Approximate district headquarters reference points; not district boundaries.",
    }


@router.get("/reports")
def reports() -> dict:
    return {"reports": list_reports(limit=50)}


@router.post("/reports", status_code=201)
def submit_report(payload: ReportInput, request: Request) -> dict:
    if not _allow_report(request.client.host if request.client else "unknown"):
        raise HTTPException(status_code=429, detail="Please wait a minute before sending another report.")

    zone_id = payload.zone_id.strip().lower()
    if zone_id not in {zone["id"] for zone in ZONES}:
        raise HTTPException(status_code=422, detail="Choose one of the listed Telangana districts.")
    details = payload.details.strip()
    if len(details) < 5:
        raise HTTPException(status_code=422, detail="Please add a little more detail.")
    report = create_report(
        zone_id=zone_id,
        issue_type=payload.issue_type,
        severity=payload.severity,
        details=details,
    )
    return {"report": report, "message": "Your report was added to the community queue."}


@router.patch("/reports/{report_id}/status")
def change_report_status(report_id: int, payload: ReportStatusInput) -> dict:
    report = update_report_status(report_id, payload.status)
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found.")
    return {"report": report, "message": "Report status updated."}


@router.post("/simulation")
def simulate(payload: SimulationInput) -> dict:
    zones = score_zones(payload.rainfall_mm_h)
    return {
        "scenario": True,
        "rainfall_mm_h": payload.rainfall_mm_h,
        "zones": zones,
        "summary": _summary(zones),
        "notice": "What-if screening only. This is not a flood forecast or warning.",
    }
