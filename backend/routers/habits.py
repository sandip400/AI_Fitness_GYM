"""
Module 4 — AI Fitness Habit Tracker (Behavioral AI)
----------------------------------------------------
- Extracts features from workout history (streak, sessions per week, etc.)
- Predicts skip probability using a trained Random Forest (or heuristics if no model yet)
- Returns a motivational nudge message and recommended workout time
- Provides streak and weekly summary data
"""
import os
import random
import numpy as np
import joblib
from datetime import datetime, timedelta, date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db, User, WorkoutSession
from schemas import HabitPrediction
from auth import get_current_user

router    = APIRouter()
MODEL_DIR = os.getenv("MODEL_DIR", "ml_models/saved")


# ── Feature Extraction ────────────────────────────────────

def extract_features(sessions: list, target_dt: datetime) -> dict | None:
    """
    Build feature vector from all sessions before target_dt.
    Returns None if there are no past sessions.
    """
    past = [s for s in sessions if s.started_at < target_dt]
    if not past:
        return None

    last         = max(past, key=lambda s: s.started_at)
    days_since   = (target_dt - last.started_at).days

    # Current streak: count consecutive days backwards from yesterday
    streak       = 0
    check_day    = target_dt.date() - timedelta(days=1)
    session_dates = {s.started_at.date() for s in past}
    while check_day in session_dates:
        streak   += 1
        check_day -= timedelta(days=1)

    # Volume this week
    week_ago      = target_dt - timedelta(days=7)
    sessions_7d   = sum(1 for s in past if s.started_at >= week_ago)

    # Preferred hour (mode of recent session start hours)
    hours         = [s.started_at.hour for s in past[-20:]]
    preferred_hr  = int(np.bincount(hours).argmax()) if hours else 8

    # Average session duration (engagement proxy)
    avg_duration  = float(np.mean([s.duration_sec for s in past[-10:]])) if past else 0.0

    return {
        "days_since_last":  days_since,
        "streak":           streak,
        "sessions_7d":      sessions_7d,
        "preferred_hour":   preferred_hr,
        "avg_duration_sec": avg_duration,
        "day_of_week":      target_dt.weekday(),   # 0=Mon, 6=Sun
    }


# ── Skip Probability ──────────────────────────────────────

def predict_skip_prob(features: dict, user_id: int) -> float:
    """
    Use trained Random Forest model if saved, else use heuristic scoring.
    """
    model_path = os.path.join(MODEL_DIR, f"habit_model_user_{user_id}.pkl")

    if os.path.exists(model_path):
        model = joblib.load(model_path)
        X = np.array([[
            features["days_since_last"],
            features["streak"],
            features["sessions_7d"],
            features["avg_duration_sec"],
            features["day_of_week"],
        ]])
        return float(model.predict_proba(X)[0][1])   # prob of class 1 = "will skip"

    # ── Heuristic fallback ────────────────────────────────
    p = 0.30
    p += 0.20 * min(features["days_since_last"] / 5, 1.0)   # longer gap → higher skip risk
    p -= 0.15 * min(features["streak"] / 10, 1.0)            # streak → more motivated
    p -= 0.12 * (features["sessions_7d"] / 7)                # high weekly volume → committed
    p += 0.08 * int(features["day_of_week"] in [5, 6])       # weekends slightly higher risk
    p -= 0.06 * min(features["avg_duration_sec"] / 3600, 1)  # longer sessions → more dedicated
    return float(np.clip(p, 0.05, 0.95))


# ── Nudge Messages ────────────────────────────────────────

NUDGES = {
    "low": [
        "You're on fire! 🔥 Keep that streak alive today.",
        "You've been incredibly consistent — don't stop now!",
        "Look at you go! Another great week in progress. 💪",
    ],
    "medium": [
        "Hey, don't let the streak slip! Just 20 minutes today counts.",
        "A short workout is always better than no workout. Let's go!",
        "Your future self will thank you. One session at a time.",
    ],
    "high": [
        "It's been a while! Your muscles miss the movement. Even a walk helps.",
        "Remember why you started. One session can restart the momentum.",
        "You've come too far to stop now. Just show up — that's all it takes.",
    ],
}


def get_recommended_time(preferred_hour: int) -> str:
    if preferred_hour < 6:   return "Early morning (5:00–6:00 AM)"
    if preferred_hour < 10:  return f"Morning ({preferred_hour}:00 AM)"
    if preferred_hour < 12:  return f"Late morning ({preferred_hour}:00 AM)"
    if preferred_hour < 14:  return "Lunchtime (12:00–1:00 PM)"
    if preferred_hour < 17:  return f"Afternoon ({preferred_hour % 12}:00 PM)"
    if preferred_hour < 20:  return f"Evening ({preferred_hour % 12}:00 PM)"
    return "Night (8:00–9:00 PM)"


# ── Endpoints ─────────────────────────────────────────────

@router.get("/predict", response_model=HabitPrediction)
def predict_habit(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /habits/predict
    Predicts how likely the user is to skip today's workout.
    Returns risk level, nudge message, and recommended workout time.
    """
    sessions = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id)
        .order_by(WorkoutSession.started_at.asc())
        .all()
    )

    features = extract_features(sessions, datetime.utcnow())

    if not features:
        return HabitPrediction(
            skip_probability = 0.5,
            risk_level       = "medium",
            nudge_message    = "Log your first workout to build a habit profile! 🏋️",
            recommended_time = "Morning (7:00 AM)",
        )

    prob = predict_skip_prob(features, current_user.id)
    risk = "low" if prob < 0.35 else ("medium" if prob < 0.65 else "high")

    return HabitPrediction(
        skip_probability = round(prob, 2),
        risk_level       = risk,
        nudge_message    = random.choice(NUDGES[risk]),
        recommended_time = get_recommended_time(features["preferred_hour"]),
    )


@router.get("/streak")
def get_streak(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """GET /habits/streak — Returns current streak, total sessions, last session date."""
    sessions      = db.query(WorkoutSession).filter(WorkoutSession.user_id == current_user.id).all()
    session_dates = sorted({s.started_at.date() for s in sessions}, reverse=True)

    streak     = 0
    check_date = date.today()
    for d in session_dates:
        if d >= check_date - timedelta(days=1):
            streak    += 1
            check_date = d - timedelta(days=1)
        else:
            break

    return {
        "streak_days":    streak,
        "total_sessions": len(sessions),
        "last_session":   session_dates[0].isoformat() if session_dates else None,
    }


@router.get("/weekly-summary")
def weekly_summary(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """GET /habits/weekly-summary — Returns this week's training volume."""
    week_ago = datetime.utcnow() - timedelta(days=7)
    sessions = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id,
                WorkoutSession.started_at >= week_ago)
        .all()
    )

    by_exercise: dict = {}
    for s in sessions:
        by_exercise.setdefault(s.exercise, []).append(s)

    avg_form = (
        round(float(np.mean([s.avg_form_score for s in sessions if s.avg_form_score])), 1)
        if sessions else 0
    )

    return {
        "total_sessions":      len(sessions),
        "total_reps":          sum(s.rep_count for s in sessions),
        "total_duration_min":  round(sum(s.duration_sec for s in sessions) / 60, 1),
        "avg_form_score":      avg_form,
        "exercises_done":      list(by_exercise.keys()),
        "sessions_per_exercise": {ex: len(s_list) for ex, s_list in by_exercise.items()},
    }


@router.get("/schedule-suggestion")
def schedule_suggestion(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /habits/schedule-suggestion
    Returns a personalised weekly workout schedule based on the user's goal.
    """
    SCHEDULES = {
        "lose_weight": {
            "plan": "5 days/week — Cardio + Strength",
            "days": {
                "Monday":    "Full body strength (squats, pushups, rows) 40 min",
                "Tuesday":   "Cardio — run or cycle 30 min",
                "Wednesday": "Rest or light yoga/stretching",
                "Thursday":  "Upper body strength 40 min",
                "Friday":    "Cardio intervals (HIIT) 25 min",
                "Saturday":  "Lower body strength (squats, deadlifts) 40 min",
                "Sunday":    "Active rest — walk 30 min",
            },
        },
        "build_muscle": {
            "plan": "5 days/week — Push/Pull/Legs Split",
            "days": {
                "Monday":    "Push — chest, shoulders, triceps",
                "Tuesday":   "Pull — back, biceps",
                "Wednesday": "Legs — squats, Romanian deadlifts",
                "Thursday":  "Rest",
                "Friday":    "Push — heavier compound lifts",
                "Saturday":  "Pull — rows, pull-ups",
                "Sunday":    "Legs — lunges, leg press",
            },
        },
        "maintain": {
            "plan": "3–4 days/week — Full Body",
            "days": {
                "Monday":    "Full body workout 45 min",
                "Tuesday":   "Rest or walk",
                "Wednesday": "Cardio 30 min",
                "Thursday":  "Rest",
                "Friday":    "Full body workout 45 min",
                "Saturday":  "Active hobby (sport, hike, swim)",
                "Sunday":    "Rest",
            },
        },
    }
    return SCHEDULES.get(current_user.fitness_goal, SCHEDULES["maintain"])
