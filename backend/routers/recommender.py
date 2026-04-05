"""
Module 7 — Gym Recommender & Planner
--------------------------------------
- Finds nearby gyms using OpenStreetMap Overpass API (100% free, no key)
- Recommends workout programs using cosine similarity against user's history
- Returns personalised fitness challenges based on fitness goal
"""
import math
import os
import httpx
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db, User, WorkoutSession
from schemas import GymSearchRequest, GymResult, WorkoutProgramRec
from auth import get_current_user

router       = APIRouter()
OVERPASS_URL = os.getenv("OVERPASS_URL", "https://overpass-api.de/api/interpreter")


# ── Distance ──────────────────────────────────────────────

def haversine(lat1, lon1, lat2, lon2) -> float:
    """Return distance in km between two lat/lon coordinates."""
    R    = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a    = math.sin(dlat / 2) ** 2 + \
           math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * \
           math.sin(dlon / 2) ** 2
    return round(R * 2 * math.asin(math.sqrt(a)), 2)


# ── OSM Gym Fetcher ───────────────────────────────────────

async def fetch_osm_gyms(lat: float, lon: float, radius_km: float) -> list:
    """
    Query OpenStreetMap Overpass API — completely free, no API key required.
    Returns raw OSM elements tagged as fitness centres.
    """
    radius_m = int(radius_km * 1000)
    # Overpass QL query: find nodes and ways tagged as gyms/fitness centres
    query = f"""
    [out:json][timeout:25];
    (
      node["leisure"="fitness_centre"](around:{radius_m},{lat},{lon});
      way["leisure"="fitness_centre"](around:{radius_m},{lat},{lon});
      node["sport"="fitness"](around:{radius_m},{lat},{lon});
      node["amenity"="gym"](around:{radius_m},{lat},{lon});
    );
    out center tags;
    """
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            resp = await client.post(OVERPASS_URL, data={"data": query})
        if resp.status_code != 200:
            return []
        return resp.json().get("elements", [])
    except Exception:
        return []


# ── Workout Programs Database ─────────────────────────────

PROGRAMS = [
    {
        "name":        "Beginner Full Body (3 days/week)",
        "difficulty":  "beginner",
        "weeks":       4,
        "goals":       ["lose_weight", "maintain"],
        "exercises":   ["squat", "pushup", "bicep_curl"],
        "description": "Builds foundational strength and burns fat. "
                       "3 full-body sessions/week with rest days between.",
    },
    {
        "name":        "Intermediate Strength Builder",
        "difficulty":  "intermediate",
        "weeks":       8,
        "goals":       ["build_muscle"],
        "exercises":   ["squat", "deadlift", "bicep_curl", "pushup"],
        "description": "Progressive overload 4 days/week. "
                       "Focuses on compound movements for maximum muscle gain.",
    },
    {
        "name":        "Fat Burn HIIT Circuit",
        "difficulty":  "intermediate",
        "weeks":       6,
        "goals":       ["lose_weight"],
        "exercises":   ["pushup", "squat", "burpee"],
        "description": "High-intensity circuit 5 days/week. "
                       "Combines strength and cardio for maximum calorie burn.",
    },
    {
        "name":        "30-Day Core Challenge",
        "difficulty":  "beginner",
        "weeks":       4,
        "goals":       ["maintain", "build_muscle"],
        "exercises":   ["pushup", "plank", "crunch"],
        "description": "Daily 20-minute core-focused workout. "
                       "Builds a strong midsection and improves posture.",
    },
    {
        "name":        "Advanced Hypertrophy Split (5 days)",
        "difficulty":  "advanced",
        "weeks":       12,
        "goals":       ["build_muscle"],
        "exercises":   ["squat", "deadlift", "bicep_curl", "pushup", "row"],
        "description": "Push/pull/legs split for maximum muscle hypertrophy. "
                       "Periodised with deload weeks every 4th week.",
    },
    {
        "name":        "Maintenance + Flexibility Program",
        "difficulty":  "beginner",
        "weeks":       8,
        "goals":       ["maintain"],
        "exercises":   ["squat", "pushup", "stretch"],
        "description": "3–4 days/week combining light strength work with "
                       "mobility training to maintain fitness and prevent injury.",
    },
]

CHALLENGES = {
    "lose_weight": [
        {"name": "7-Day Step Challenge",      "target": "10,000 steps per day for 7 days",    "difficulty": "easy"},
        {"name": "30-Day Pushup Ladder",       "target": "+1 pushup per day (start at 5)",      "difficulty": "medium"},
        {"name": "21-Day No Processed Food",   "target": "Zero junk food for 3 weeks",          "difficulty": "hard"},
        {"name": "Plank Every Day (2 weeks)",  "target": "Hold a plank for 1 min daily",        "difficulty": "easy"},
    ],
    "build_muscle": [
        {"name": "100 Reps/Day Challenge",     "target": "100 reps of one exercise daily",      "difficulty": "medium"},
        {"name": "Progressive Overload Month", "target": "Increase weight/reps every session",  "difficulty": "hard"},
        {"name": "Protein Goal Streak",        "target": "Hit your protein target for 14 days", "difficulty": "medium"},
        {"name": "Pull-up Progression",        "target": "Add 1 pull-up per week for 8 weeks",  "difficulty": "hard"},
    ],
    "maintain": [
        {"name": "4x/Week Consistency",        "target": "Work out 4 days/week for 4 weeks",    "difficulty": "medium"},
        {"name": "Daily 10-Min Stretch",        "target": "Stretch every day for 2 weeks",       "difficulty": "easy"},
        {"name": "Active Rest Challenge",       "target": "No full rest days — active recovery", "difficulty": "medium"},
        {"name": "Step Count Streak",           "target": "8,000+ steps every day for 2 weeks",  "difficulty": "easy"},
    ],
}


# ── Cosine Similarity Program Recommender ────────────────

def recommend_programs(user: User, past_exercises: list[str]) -> list[WorkoutProgramRec]:
    """
    Content-based filtering:
      - 60% weight on fitness goal match
      - 40% weight on exercise overlap (cosine similarity)
    """
    results = []
    user_vec = {ex: 1 for ex in past_exercises}

    for prog in PROGRAMS:
        goal_match  = int(user.fitness_goal in prog["goals"])
        prog_vec    = {ex: 1 for ex in prog["exercises"]}
        all_exs     = set(user_vec) | set(prog_vec)
        u = np.array([user_vec.get(e, 0) for e in all_exs])
        p = np.array([prog_vec.get(e, 0) for e in all_exs])
        denom       = np.linalg.norm(u) * np.linalg.norm(p)
        similarity  = float(np.dot(u, p) / denom) if denom > 0 else 0.5

        match_score = (0.60 * goal_match) + (0.40 * similarity)

        results.append(WorkoutProgramRec(
            program_name   = prog["name"],
            difficulty     = prog["difficulty"],
            duration_weeks = prog["weeks"],
            match_score    = round(match_score, 2),
            description    = prog["description"],
        ))

    return sorted(results, key=lambda x: x.match_score, reverse=True)


# ── Endpoints ─────────────────────────────────────────────

@router.post("/gyms", response_model=list[GymResult])
async def find_gyms(req: GymSearchRequest):
    """
    POST /recommend/gyms
    Find gyms near the user's location using OpenStreetMap.
    No API key needed — completely free.

    Body: { "latitude": 13.08, "longitude": 80.27, "radius_km": 5.0 }
    """
    elements = await fetch_osm_gyms(req.latitude, req.longitude, req.radius_km)

    gyms = []
    for el in elements[:20]:
        # Nodes have lat/lon directly; ways expose them in "center"
        lat  = el.get("lat") or el.get("center", {}).get("lat")
        lon  = el.get("lon") or el.get("center", {}).get("lon")
        if not lat or not lon:
            continue

        tags = el.get("tags", {})
        name = (tags.get("name") or tags.get("brand") or "Unnamed Gym")[:60]

        # Build address string from available OSM tags
        addr_parts = [tags.get("addr:housenumber", ""),
                      tags.get("addr:street", ""),
                      tags.get("addr:suburb", "")]
        address    = " ".join(p for p in addr_parts if p).strip() or "Address not listed"

        amenities = []
        if tags.get("opening_hours"): amenities.append(f"Hours: {tags['opening_hours']}")
        if tags.get("phone"):         amenities.append(f"Tel: {tags['phone']}")
        if tags.get("website"):       amenities.append(f"Web: {tags['website']}")
        if tags.get("fee") == "yes":  amenities.append("Paid membership")
        if tags.get("fee") == "no":   amenities.append("Free access")
        if not amenities:             amenities.append("Gym / Fitness Centre")

        gyms.append(GymResult(
            name        = name,
            address     = address,
            distance_km = haversine(req.latitude, req.longitude, lat, lon),
            lat         = lat,
            lon         = lon,
            amenities   = amenities,
        ))

    if not gyms:
        raise HTTPException(
            status_code=404,
            detail=f"No gyms found within {req.radius_km} km. Try increasing the radius."
        )

    # Sort by distance
    return sorted(gyms, key=lambda g: g.distance_km)


@router.get("/programs", response_model=list[WorkoutProgramRec])
def get_programs(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /recommend/programs
    Returns ranked workout programs based on the user's goal and past exercises.
    """
    sessions       = db.query(WorkoutSession).filter(WorkoutSession.user_id == current_user.id).all()
    past_exercises = list({s.exercise for s in sessions})
    return recommend_programs(current_user, past_exercises)


@router.get("/challenges")
def get_challenges(current_user: User = Depends(get_current_user)):
    """
    GET /recommend/challenges
    Returns personalised fitness challenges for the user's goal.
    """
    return {
        "goal":       current_user.fitness_goal,
        "challenges": CHALLENGES.get(current_user.fitness_goal, CHALLENGES["maintain"])
    }


@router.get("/next-workout")
def get_next_workout(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /recommend/next-workout
    Suggests the best exercise for the user's next session
    based on what they haven't done recently.
    """
    from datetime import timedelta, datetime
    week_ago = datetime.utcnow() - timedelta(days=7)
    recent   = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id,
                WorkoutSession.started_at >= week_ago)
        .all()
    )
    done_recently = {s.exercise for s in recent}

    # Suggest from standard exercises not done this week
    all_exercises = ["squat", "pushup", "bicep_curl", "deadlift"]
    missing       = [ex for ex in all_exercises if ex not in done_recently]

    if not missing:
        return {"suggestion": "squat",
                "reason":     "You've done all exercises this week. Start with squats again!"}

    suggestion = missing[0]
    tips = {
        "squat":      "Focus on depth today — try 4 sets of 8–12 reps.",
        "pushup":     "Great for chest and triceps. Aim for 3 sets to failure.",
        "bicep_curl": "Time for some arm work! Try 3×12 with controlled tempo.",
        "deadlift":   "Compound movement day. Warm up well and focus on form.",
    }
    return {
        "suggestion": suggestion,
        "reason":     f"You haven't done {suggestion.replace('_', ' ')} this week.",
        "tip":        tips.get(suggestion, "Focus on good form over heavy weight."),
    }
