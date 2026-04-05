"""
Module 1 — AI Gym Trainer (Workout Detection & Feedback System)
---------------------------------------------------------------
Uses MediaPipe Pose to:
  - Detect 33 body landmarks from a webcam frame
  - Calculate joint angles (elbow, knee, shoulder, torso)
  - Count reps by tracking angle thresholds
  - Score form quality (0–100) with specific correction messages
  - Save completed sessions to PostgreSQL
"""
import base64
import json
import numpy as np
import cv2
import mediapipe as mp
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db, WorkoutSession, User
from schemas import WorkoutFrame, WorkoutFeedback, SessionCreate, SessionOut
from auth import get_current_user

router = APIRouter()

# ── MediaPipe setup ───────────────────────────────────────
mp_pose    = mp.solutions.pose
pose_model = mp_pose.Pose(
    static_image_mode       = False,   # video mode — tracks between frames
    model_complexity        = 1,       # 0=lite, 1=full, 2=heavy
    smooth_landmarks        = True,
    min_detection_confidence = 0.6,
    min_tracking_confidence  = 0.6,
)

# Per-user rep counter state (in-memory; resets on server restart)
_state: dict = {}


# ── Geometry Helpers ──────────────────────────────────────

def angle(a, b, c) -> float:
    """
    Returns the angle (degrees) at joint B formed by the points A–B–C.
    All points are [x, y] lists from MediaPipe landmark coordinates.
    """
    a, b, c = np.array(a), np.array(b), np.array(c)
    ba  = a - b
    bc  = c - b
    cos = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-8)
    return float(np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))))


def lm(landmarks, name: str) -> list:
    """Extract [x, y] from a named MediaPipe PoseLandmark."""
    p = landmarks[mp_pose.PoseLandmark[name].value]
    return [p.x, p.y]


# ── Per-exercise Analyzers ────────────────────────────────

def analyze_bicep_curl(landmarks) -> tuple:
    """
    Ideal curl:
      - Full extension at bottom: elbow angle > 155°
      - Full curl at top:         elbow angle < 50°
      - Shoulder swing penalty:   shoulder angle should stay < 30°
    Returns: (joint_angles dict, corrections list, form_score 0-100)
    """
    shoulder = lm(landmarks, "RIGHT_SHOULDER")
    elbow    = lm(landmarks, "RIGHT_ELBOW")
    wrist    = lm(landmarks, "RIGHT_WRIST")
    hip      = lm(landmarks, "RIGHT_HIP")

    elbow_angle    = angle(shoulder, elbow, wrist)
    shoulder_swing = angle(hip, shoulder, elbow)

    corrections = []
    score = 100.0

    if shoulder_swing > 35:
        corrections.append("Keep your elbow pinned to your side — don't swing!")
        score -= 25
    if shoulder_swing > 50:
        corrections.append("You are using momentum — slow down the movement.")
        score -= 15

    joint_angles = {
        "elbow_right":    round(elbow_angle, 1),
        "shoulder_swing": round(shoulder_swing, 1),
    }
    return joint_angles, corrections, max(0.0, score)


def analyze_squat(landmarks) -> tuple:
    """
    Ideal squat:
      - Knee angle 80–100° at the bottom (deep squat)
      - Torso upright: torso angle > 65°
      - Knees not caving in: left/right knee x-gap > 0.07
    """
    hip      = lm(landmarks, "RIGHT_HIP")
    knee     = lm(landmarks, "RIGHT_KNEE")
    ankle    = lm(landmarks, "RIGHT_ANKLE")
    shoulder = lm(landmarks, "RIGHT_SHOULDER")
    lknee    = lm(landmarks, "LEFT_KNEE")
    rknee    = lm(landmarks, "RIGHT_KNEE")

    knee_angle  = angle(hip, knee, ankle)
    torso_angle = angle(shoulder, hip, knee)
    knee_gap    = abs(lknee[0] - rknee[0])

    corrections = []
    score = 100.0

    if knee_gap < 0.07:
        corrections.append("Push your knees outward — don't let them cave in.")
        score -= 20
    if torso_angle < 60:
        corrections.append("Keep your chest up — you're leaning too far forward.")
        score -= 15
    if knee_angle > 105:
        corrections.append("Go deeper — aim for thighs parallel to the floor.")
        score -= 15

    joint_angles = {
        "knee_right":   round(knee_angle, 1),
        "torso_angle":  round(torso_angle, 1),
        "knee_gap":     round(knee_gap, 3),
    }
    return joint_angles, corrections, max(0.0, score)


def analyze_pushup(landmarks) -> tuple:
    """
    Ideal push-up:
      - Body in a straight line: body_line angle 165–195°
      - Elbow at 80–100° at the bottom of the movement
    """
    shoulder = lm(landmarks, "RIGHT_SHOULDER")
    elbow    = lm(landmarks, "RIGHT_ELBOW")
    wrist    = lm(landmarks, "RIGHT_WRIST")
    hip      = lm(landmarks, "RIGHT_HIP")
    ankle    = lm(landmarks, "RIGHT_ANKLE")

    elbow_angle = angle(shoulder, elbow, wrist)
    body_line   = angle(shoulder, hip, ankle)

    corrections = []
    score = 100.0

    if body_line < 160:
        corrections.append("Your hips are sagging — engage your core to keep a straight line.")
        score -= 20
    elif body_line > 200:
        corrections.append("Lower your hips — you're piking upward.")
        score -= 15

    joint_angles = {
        "elbow_right": round(elbow_angle, 1),
        "body_line":   round(body_line, 1),
    }
    return joint_angles, corrections, max(0.0, score)


def analyze_deadlift(landmarks) -> tuple:
    """
    Ideal deadlift:
      - Back straight: back_angle close to vertical (> 60° at bottom)
      - Hips hinge properly
    """
    shoulder = lm(landmarks, "RIGHT_SHOULDER")
    hip      = lm(landmarks, "RIGHT_HIP")
    knee     = lm(landmarks, "RIGHT_KNEE")
    ankle    = lm(landmarks, "RIGHT_ANKLE")

    back_angle = angle(shoulder, hip, ankle)
    hip_angle  = angle(shoulder, hip, knee)

    corrections = []
    score = 100.0

    if back_angle < 50:
        corrections.append("Keep your back straight — avoid rounding your lower back.")
        score -= 30
    if hip_angle < 70:
        corrections.append("Hinge at the hips more — push them back as you lower the bar.")
        score -= 15

    joint_angles = {
        "back_angle": round(back_angle, 1),
        "hip_angle":  round(hip_angle, 1),
    }
    return joint_angles, corrections, max(0.0, score)


# Map exercise name → analyzer function
ANALYZERS = {
    "bicep_curl": analyze_bicep_curl,
    "squat":      analyze_squat,
    "pushup":     analyze_pushup,
    "deadlift":   analyze_deadlift,
}

# Thresholds for detecting a completed rep
# (joint_key, angle_when_at_top, angle_when_at_bottom)
REP_THRESHOLDS = {
    "bicep_curl": {"joint": "elbow_right",  "up": 55,  "down": 155},
    "squat":      {"joint": "knee_right",   "up": 95,  "down": 160},
    "pushup":     {"joint": "elbow_right",  "up": 90,  "down": 155},
    "deadlift":   {"joint": "back_angle",   "up": 50,  "down": 160},
}


# ── Rep Counter ───────────────────────────────────────────

def count_rep(user_id: int, exercise: str, joint_angles: dict) -> bool:
    """
    Simple state machine: tracks 'up' and 'down' phases.
    Returns True the moment a full rep is completed.
    """
    thresh = REP_THRESHOLDS.get(exercise)
    if not thresh:
        return False

    angle_val = joint_angles.get(thresh["joint"])
    if angle_val is None:
        return False

    s = _state.setdefault(user_id, {"stage": "down", "reps": 0})

    if s["stage"] == "down" and angle_val < thresh["up"]:
        s["stage"] = "up"
    elif s["stage"] == "up" and angle_val > thresh["down"]:
        s["stage"] = "down"
        s["reps"] += 1
        return True
    return False


# ── Endpoints ─────────────────────────────────────────────

@router.post("/analyze", response_model=WorkoutFeedback)
def analyze_frame(
    frame_data: WorkoutFrame,
    current_user: User = Depends(get_current_user),
):
    """
    POST /workout/analyze
    Accepts a base64 JPEG frame from the webcam.
    Returns rep count, form score (0-100), and correction messages.

    Call this endpoint every ~200ms from the frontend (5 FPS is enough).
    """
    # 1. Decode base64 image
    try:
        img_bytes = base64.b64decode(frame_data.image_base64)
        arr       = np.frombuffer(img_bytes, np.uint8)
        frame     = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid base64 image data")

    # 2. Run MediaPipe pose detection
    rgb     = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = pose_model.process(rgb)

    if not results.pose_landmarks:
        raise HTTPException(status_code=422, detail="No person detected in frame — make sure your full body is visible")

    landmarks = results.pose_landmarks.landmark

    # 3. Run exercise-specific form analysis
    analyzer = ANALYZERS.get(frame_data.exercise)
    if not analyzer:
        raise HTTPException(status_code=400, detail=f"Unknown exercise '{frame_data.exercise}'. Valid options: {list(ANALYZERS)}")

    joint_angles, corrections, form_score = analyzer(landmarks)

    # 4. Check if this frame completes a rep
    rep_complete = count_rep(current_user.id, frame_data.exercise, joint_angles)
    rep_count    = _state.get(current_user.id, {}).get("reps", 0)

    return WorkoutFeedback(
        rep_count       = rep_count,
        form_score      = round(form_score, 1),
        corrections     = corrections if corrections else ["Good form! Keep going! 💪"],
        joint_angles    = joint_angles,
        is_rep_complete = rep_complete,
    )


@router.post("/session", response_model=SessionOut)
def save_session(
    data:         SessionCreate,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    POST /workout/session
    Save a completed workout session to the database.
    Call this when the user clicks "Stop Workout".
    """
    _state.pop(current_user.id, None)   # reset rep counter

    session = WorkoutSession(
        user_id           = current_user.id,
        exercise          = data.exercise,
        rep_count         = data.rep_count,
        duration_sec      = data.duration_sec,
        avg_form_score    = data.avg_form_score,
        performance_score = data.performance_score,
        notes             = data.notes,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.get("/history", response_model=list[SessionOut])
def get_history(
    limit:        int     = 20,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """GET /workout/history — Returns the last N workout sessions."""
    return (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == current_user.id)
        .order_by(WorkoutSession.started_at.desc())
        .limit(limit)
        .all()
    )


@router.delete("/session/reset")
def reset_counter(current_user: User = Depends(get_current_user)):
    """DELETE /workout/session/reset — Call at the start of each exercise."""
    _state.pop(current_user.id, None)
    return {"message": "Rep counter reset"}
