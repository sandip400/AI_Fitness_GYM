"""
Module 6 — Pose-to-Performance Analyzer
----------------------------------------
- Calculates a composite performance score (0–100) per session
- Tracks trends across sessions (improving / stable / declining)
- Generates a weekly progress report with per-exercise breakdown
- Provides recommendations for the weakest exercise
"""
import numpy as np
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database import get_db, User, WorkoutSession
from auth import get_current_user

router = APIRouter()


# ── Scoring Logic ─────────────────────────────────────────

def score_session(session: WorkoutSession) -> float:
    """
    Composite score from form quality, rep volume, and session duration.
    - Form score (0–100) from MediaPipe analysis:    70% weight
    - Rep volume bonus (max +10 points):             15% weight
    - Duration bonus (max +5 points):                15% weight
    """
    base         = session.avg_form_score or 50.0
    rep_bonus    = min(10.0, session.rep_count * 0.3)
    dur_bonus    = min(5.0, (session.duration_sec / 60) * 0.2)
    return round(min(100.0, base + rep_bonus + dur_bonus), 1)


def compute_trend(scores: list[float]) -> str:
    """Linear trend over last N scores."""
    if len(scores) < 3:
        return "stable"
    diffs    = [scores[i] - scores[i - 1] for i in range(1, len(scores))]
    avg_diff = np.mean(diffs)
    if avg_diff > 1.5:   return "improving"
    if avg_diff < -1.5:  return "declining"
    return "stable"


EXERCISE_TIPS = {
    "squat": [
        "Work on squat depth — try box squats to build depth confidence.",
        "Strengthen your hip flexors to achieve better squat form.",
    ],
    "bicep_curl": [
        "Slow down the eccentric phase (lowering) for more muscle activation.",
        "Focus on keeping your elbows pinned — use a wall for reference.",
    ],
    "pushup": [
        "Add planks to your warm-up to build the core stability needed for pushups.",
        "Try incline pushups to fix your body-line before going back to flat.",
    ],
    "deadlift": [
        "Film your deadlift from the side to check your back angle.",
        "Start lighter and focus on hinging at the hips correctly.",
    ],
}


# ── Endpoints ─────────────────────────────────────────────

@router.get("/score")
def get_performance_score(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /pose/score
    Returns overall performance score, per-exercise breakdown, and trend.
    """
    sessions = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id)
        .order_by(WorkoutSession.started_at.asc())
        .all()
    )

    if not sessions:
        return {"message": "No workout sessions found. Start working out to see your score!"}

    # Score every session
    scored = [(s, score_session(s)) for s in sessions]

    # Group by exercise
    by_exercise: dict = {}
    for s, sc in scored:
        by_exercise.setdefault(s.exercise, []).append(sc)

    exercise_avgs = {ex: round(float(np.mean(sc_list)), 1)
                     for ex, sc_list in by_exercise.items()}

    best_ex   = max(exercise_avgs, key=exercise_avgs.get)
    worst_ex  = min(exercise_avgs, key=exercise_avgs.get)

    all_scores    = [sc for _, sc in scored]
    overall_score = round(float(np.mean(all_scores)), 1)
    trend         = compute_trend(all_scores[-10:])

    return {
        "overall_performance_score": overall_score,
        "trend":                     trend,
        "best_exercise":             best_ex,
        "best_score":                exercise_avgs[best_ex],
        "weakest_exercise":          worst_ex,
        "weakest_score":             exercise_avgs[worst_ex],
        "exercise_breakdown":        exercise_avgs,
        "total_sessions":            len(sessions),
        "score_history":             [round(sc, 1) for _, sc in scored[-20:]],
    }


@router.get("/weekly-report")
def get_weekly_report(
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /pose/weekly-report
    Full weekly progress report with per-day scores, trends,
    week-over-week comparison, and personalised recommendations.
    """
    week_ago   = datetime.utcnow() - timedelta(days=7)
    prev_start = week_ago - timedelta(days=7)

    this_week = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id,
                WorkoutSession.started_at >= week_ago)
        .order_by(WorkoutSession.started_at.asc())
        .all()
    )
    prev_week = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id,
                WorkoutSession.started_at >= prev_start,
                WorkoutSession.started_at < week_ago)
        .all()
    )

    if not this_week:
        return {"message": "No workouts this week. Time to get back at it! 💪"}

    this_scores = [score_session(s) for s in this_week]
    prev_scores = [score_session(s) for s in prev_week] if prev_week else []

    avg_this  = round(float(np.mean(this_scores)), 1)
    avg_prev  = round(float(np.mean(prev_scores)), 1) if prev_scores else None
    improvement = round(avg_this - avg_prev, 1) if avg_prev is not None else None

    # Per-exercise averages
    by_exercise: dict = {}
    for s in this_week:
        by_exercise.setdefault(s.exercise, []).append(score_session(s))
    ex_breakdown = {ex: round(float(np.mean(sc)), 1) for ex, sc in by_exercise.items()}

    # Recommendations for weaker exercises
    recommendations = []
    for ex, avg_sc in ex_breakdown.items():
        if avg_sc < 72 and ex in EXERCISE_TIPS:
            recommendations.append(EXERCISE_TIPS[ex][0])

    return {
        "week_of":               datetime.utcnow().strftime("%B %d, %Y"),
        "sessions_this_week":    len(this_week),
        "avg_performance_score": avg_this,
        "prev_week_score":       avg_prev,
        "improvement":           improvement,
        "trend":                 compute_trend(this_scores),
        "total_reps":            sum(s.rep_count for s in this_week),
        "total_duration_min":    round(sum(s.duration_sec for s in this_week) / 60, 1),
        "exercise_breakdown":    ex_breakdown,
        "recommendations":       recommendations or ["Great work this week! Keep the consistency going."],
        "score_by_day": [
            {
                "date":     s.started_at.strftime("%a %d"),
                "score":    score_session(s),
                "exercise": s.exercise,
                "reps":     s.rep_count,
            }
            for s in this_week
        ],
    }


@router.get("/history")
def get_score_history(
    weeks:        int     = 4,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    GET /pose/history?weeks=4
    Returns per-session scores over the last N weeks for charting.
    """
    since = datetime.utcnow() - timedelta(weeks=weeks)
    sessions = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id,
                WorkoutSession.started_at >= since)
        .order_by(WorkoutSession.started_at.asc())
        .all()
    )
    return [
        {
            "date":     s.started_at.strftime("%Y-%m-%d"),
            "exercise": s.exercise,
            "score":    score_session(s),
            "reps":     s.rep_count,
            "duration_min": round(s.duration_sec / 60, 1),
        }
        for s in sessions
    ]
