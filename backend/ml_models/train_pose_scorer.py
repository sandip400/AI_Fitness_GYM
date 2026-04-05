"""
ML Training Script — Pose Performance Scorer
---------------------------------------------
Trains a GradientBoosting regressor per exercise to predict form score
from joint angles captured by MediaPipe.

Usage:
    python ml_models/train_pose_scorer.py

Models saved to: ml_models/saved/pose_scorer_{exercise}.pkl
Used by: routers/pose.py (optional — rule-based scoring works without this)
"""
import os
import numpy as np
import pandas as pd
import joblib

from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, r2_score

SAVE_DIR = os.path.join(os.path.dirname(__file__), "saved")
os.makedirs(SAVE_DIR, exist_ok=True)


# ── Synthetic Training Data ───────────────────────────────
# Each function simulates joint angle measurements with ground-truth form scores.
# In production, replace with real annotated data collected from your sessions.

def make_squat_data(n: int = 1000) -> pd.DataFrame:
    """
    Ideal squat angles:
      knee_angle:    80–100° at bottom (deep squat)
      torso_angle:   75–95° (upright torso)
      knee_symmetry: < 10° difference between knees (no caving)
    """
    rng  = np.random.default_rng(1)
    rows = []
    for _ in range(n):
        knee   = float(rng.normal(90, 22))
        torso  = float(rng.normal(85, 18))
        sym    = float(abs(rng.normal(0, 18)))

        score = 100.0
        score -= abs(knee  - 90)  * 0.80   # 1 pt penalty per degree off 90°
        score -= abs(torso - 85)  * 0.50
        score -= sym              * 0.40   # knee caving penalty
        score += float(rng.normal(0, 3))   # measurement noise
        rows.append({"knee_angle": knee, "torso_angle": torso,
                     "knee_symmetry": sym, "score": float(np.clip(score, 0, 100))})
    return pd.DataFrame(rows)


def make_bicep_curl_data(n: int = 1000) -> pd.DataFrame:
    """
    Ideal curl:
      elbow at full curl:    30–55°
      elbow at full extend:  155–175°
      shoulder_swing:        < 25° (elbow stays pinned)
    """
    rng  = np.random.default_rng(2)
    rows = []
    for _ in range(n):
        elbow  = float(rng.uniform(25, 175))
        swing  = float(abs(rng.normal(18, 18)))

        score = 100.0
        score -= max(0.0, swing - 25) * 1.2    # heavy penalty for swinging
        score -= max(0.0, swing - 40) * 0.8    # extra penalty at extreme swing
        score += float(rng.normal(0, 3))
        rows.append({"elbow_angle": elbow, "shoulder_swing": swing,
                     "score": float(np.clip(score, 0, 100))})
    return pd.DataFrame(rows)


def make_pushup_data(n: int = 1000) -> pd.DataFrame:
    """
    Ideal push-up:
      body_line:   165–195° (straight line from head to heels)
      elbow_angle: 80–100° at the bottom of the movement
    """
    rng  = np.random.default_rng(3)
    rows = []
    for _ in range(n):
        body  = float(rng.normal(180, 22))
        elbow = float(rng.normal(90, 22))

        score = 100.0
        score -= abs(body  - 180) * 0.70    # hips sagging / piking
        score -= abs(elbow - 90)  * 0.30    # elbow angle at bottom
        score += float(rng.normal(0, 3))
        rows.append({"body_line": body, "elbow_angle": elbow,
                     "score": float(np.clip(score, 0, 100))})
    return pd.DataFrame(rows)


def make_deadlift_data(n: int = 1000) -> pd.DataFrame:
    """
    Ideal deadlift:
      back_angle:  55–80° from vertical at the start/finish (not rounded)
      hip_angle:   70–100° (proper hip hinge)
    """
    rng  = np.random.default_rng(4)
    rows = []
    for _ in range(n):
        back = float(rng.normal(70, 20))
        hip  = float(rng.normal(85, 20))

        score = 100.0
        score -= max(0.0, 55  - back) * 1.50   # rounding the back — serious penalty
        score -= abs(hip - 85)        * 0.40
        score += float(rng.normal(0, 3))
        rows.append({"back_angle": back, "hip_angle": hip,
                     "score": float(np.clip(score, 0, 100))})
    return pd.DataFrame(rows)


# ── Training ──────────────────────────────────────────────

def train_exercise(name: str, df: pd.DataFrame, feature_cols: list[str]):
    """Train and save a GradientBoosting regressor for one exercise."""
    X = df[feature_cols].values
    y = df["score"].values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42
    )

    model = Pipeline([
        ("scaler", StandardScaler()),
        ("reg", GradientBoostingRegressor(
            n_estimators  = 300,
            max_depth     = 4,
            learning_rate = 0.05,
            subsample     = 0.80,
            random_state  = 42,
        )),
    ])

    cv = cross_val_score(model, X_train, y_train, cv=5, scoring="r2")
    print(f"  {name}: CV R² = {cv.mean():.3f} ± {cv.std():.3f}")

    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    print(f"  Test  MAE = {mean_absolute_error(y_test, y_pred):.2f}  |  "
          f"R² = {r2_score(y_test, y_pred):.3f}")

    save_data = {"model": model, "features": feature_cols}
    path      = os.path.join(SAVE_DIR, f"pose_scorer_{name}.pkl")
    joblib.dump(save_data, path)
    print(f"  [SAVED] Saved -> {path}\n")
    return model


# ── Inference Helper ──────────────────────────────────────

def predict_form_score(exercise: str, joint_angles: dict) -> float:
    """
    Load the trained model and predict a form score.
    Called from routers/pose.py if you want ML-based scoring instead of rules.

    Usage:
        from ml_models.train_pose_scorer import predict_form_score
        score = predict_form_score("squat", {"knee_angle": 92, "torso_angle": 84, "knee_symmetry": 5})
    """
    path = os.path.join(SAVE_DIR, f"pose_scorer_{exercise}.pkl")
    if not os.path.exists(path):
        raise FileNotFoundError(f"No trained model for '{exercise}'. Run train_pose_scorer.py first.")

    data     = joblib.load(path)
    features = data["features"]
    model    = data["model"]
    X        = np.array([[joint_angles.get(f, 0.0) for f in features]])
    score    = float(model.predict(X)[0])
    return round(float(np.clip(score, 0, 100)), 1)


# ── Entry Point ───────────────────────────────────────────

if __name__ == "__main__":
    EXERCISES = [
        ("squat",      make_squat_data,      ["knee_angle", "torso_angle", "knee_symmetry"]),
        ("bicep_curl", make_bicep_curl_data,  ["elbow_angle", "shoulder_swing"]),
        ("pushup",     make_pushup_data,      ["body_line", "elbow_angle"]),
        ("deadlift",   make_deadlift_data,    ["back_angle", "hip_angle"]),
    ]

    print("[TRAIN] Training Pose Performance Scorer models...\n")
    for name, data_fn, features in EXERCISES:
        print(f"── {name.upper()} ──")
        df = data_fn(1000)
        train_exercise(name, df, features)

    print("[OK] All models trained!\n")

    # Quick sanity-check predictions
    print("Quick inference tests:")
    tests = {
        "squat":      ({"knee_angle": 91,  "torso_angle": 83, "knee_symmetry": 4},  "~95"),
        "bicep_curl": ({"elbow_angle": 42, "shoulder_swing": 8},                    "~95"),
        "pushup":     ({"body_line": 179,  "elbow_angle": 87},                      "~97"),
        "deadlift":   ({"back_angle": 68,  "hip_angle": 84},                        "~95"),
    }
    for ex, (angles, expected) in tests.items():
        score = predict_form_score(ex, angles)
        print(f"  {ex:12s}: {score}/100  (expected {expected})")
