"""
ML Training Script — Habit Skip Predictor
------------------------------------------
Trains a Random Forest classifier per user to predict workout skips.

Run AFTER collecting at least 3–4 weeks of real workout data:
    python ml_models/train_habit_model.py --user_id 1

Or test with synthetic data first:
    python ml_models/train_habit_model.py --synthetic
"""
import argparse
import os
import sys
import numpy as np
import pandas as pd
import joblib

from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report

SAVE_DIR = os.path.join(os.path.dirname(__file__), "saved")
os.makedirs(SAVE_DIR, exist_ok=True)

FEATURE_COLS = [
    "days_since_last",    # days since the last workout session
    "streak",             # current consecutive-day streak
    "sessions_7d",        # sessions completed in last 7 days
    "avg_duration_sec",   # average session length (engagement proxy)
    "day_of_week",        # 0=Monday … 6=Sunday
]


# ── Synthetic Data (for testing before you have real data) ────────────────

def make_synthetic_data(n: int = 1000) -> pd.DataFrame:
    """
    Generates realistic workout skip/no-skip data with known patterns.
    Replace with load_real_data() once you have enough sessions.
    """
    rng  = np.random.default_rng(42)
    rows = []
    for _ in range(n):
        days_since  = rng.choice([1,1,1,2,2,3,4,5,7,10],
                                  p=[0.30,0.20,0.15,0.10,0.10,0.05,0.04,0.03,0.02,0.01])
        streak      = rng.integers(0, 21)
        sessions_7d = rng.integers(0, 8)
        avg_dur     = float(rng.normal(1800, 600))
        dow         = rng.integers(0, 7)

        # Probabilistic skip label
        p = 0.25
        p += 0.18 * min(days_since / 5, 1.0)
        p -= 0.14 * min(streak / 10, 1.0)
        p -= 0.10 * (sessions_7d / 7)
        p += 0.08 * int(dow in [5, 6])
        p -= 0.05 * min(max(avg_dur, 0) / 3600, 1.0)
        p += float(rng.normal(0, 0.05))
        p  = float(np.clip(p, 0.05, 0.95))

        rows.append({
            "days_since_last":  days_since,
            "streak":           streak,
            "sessions_7d":      sessions_7d,
            "avg_duration_sec": max(0.0, avg_dur),
            "day_of_week":      dow,
            "skipped":          int(rng.random() < p),
        })
    return pd.DataFrame(rows)


# ── Real Data Loader ──────────────────────────────────────

def load_real_data(user_id: int) -> pd.DataFrame:
    """
    Load actual workout history from PostgreSQL and build the feature matrix.
    Each row represents one day; label = 1 if the user skipped that day.
    """
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    from database import SessionLocal, WorkoutSession
    from datetime import timedelta

    db       = SessionLocal()
    sessions = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == user_id)
        .order_by(WorkoutSession.started_at.asc())
        .all()
    )
    db.close()

    if len(sessions) < 20:
        raise ValueError(
            f"Only {len(sessions)} sessions for user {user_id}. "
            "Need at least 20 to train. Use --synthetic for now."
        )

    session_dates = {s.started_at.date() for s in sessions}
    start         = sessions[0].started_at
    end           = sessions[-1].started_at
    rows          = []

    current = start + timedelta(days=1)
    while current <= end:
        past = [s for s in sessions if s.started_at < current]
        if not past:
            current += timedelta(days=1)
            continue

        last       = max(past, key=lambda s: s.started_at)
        days_since = (current - last.started_at).days

        # Streak
        streak    = 0
        check_day = current.date() - timedelta(days=1)
        while check_day in session_dates:
            streak   += 1
            check_day -= timedelta(days=1)

        week_ago    = current - timedelta(days=7)
        sessions_7d = sum(1 for s in past if s.started_at >= week_ago)
        hours       = [s.started_at.hour for s in past[-20:]]
        avg_dur     = float(np.mean([s.duration_sec for s in past[-10:]])) if past else 0.0
        skipped     = int(current.date() not in session_dates)

        rows.append({
            "days_since_last":  days_since,
            "streak":           streak,
            "sessions_7d":      sessions_7d,
            "avg_duration_sec": avg_dur,
            "day_of_week":      current.weekday(),
            "skipped":          skipped,
        })
        current += timedelta(days=1)

    return pd.DataFrame(rows)


# ── Training Pipeline ─────────────────────────────────────

def train(df: pd.DataFrame, user_id: int) -> str:
    X = df[FEATURE_COLS].values
    y = df["skipped"].values

    skip_rate = y.mean() * 100
    print(f"\n[INFO] Dataset: {len(df)} samples | Skip rate: {skip_rate:.1f}%")

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    candidates = {
        "RandomForest": RandomForestClassifier(
            n_estimators=200, max_depth=6, min_samples_leaf=5,
            class_weight="balanced", random_state=42,
        ),
        "GradientBoosting": GradientBoostingClassifier(
            n_estimators=150, max_depth=3, learning_rate=0.08,
            subsample=0.8, random_state=42,
        ),
    }

    best_model, best_score, best_name = None, 0.0, ""
    for name, clf in candidates.items():
        pipe  = Pipeline([("scaler", StandardScaler()), ("clf", clf)])
        cv    = cross_val_score(pipe, X_train, y_train, cv=5, scoring="roc_auc")
        print(f"  {name}: AUC = {cv.mean():.3f} ± {cv.std():.3f}")
        if cv.mean() > best_score:
            best_score, best_model, best_name = cv.mean(), pipe, name

    print(f"\n[OK] Best model: {best_name} (AUC = {best_score:.3f})")
    best_model.fit(X_train, y_train)

    y_pred = best_model.predict(X_test)
    print("\nTest Set Report:")
    print(classification_report(y_test, y_pred, target_names=["worked_out", "skipped"]))

    path = os.path.join(SAVE_DIR, f"habit_model_user_{user_id}.pkl")
    joblib.dump(best_model, path)
    print(f"[SAVED] Model saved -> {path}")
    return path


# ── Entry Point ───────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train habit skip predictor")
    parser.add_argument("--user_id",   type=int, default=0,
                        help="User ID to train for (0 = synthetic data)")
    parser.add_argument("--synthetic", action="store_true",
                        help="Force use of synthetic data")
    args = parser.parse_args()

    if args.synthetic or args.user_id == 0:
        print("[INFO] Generating synthetic training data...")
        df = make_synthetic_data(1200)
        uid = args.user_id or 1
    else:
        print(f"[INFO] Loading real data for user {args.user_id}...")
        try:
            df  = load_real_data(args.user_id)
            uid = args.user_id
        except ValueError as e:
            print(f"[WARN] {e}")
            print("[INFO] Falling back to synthetic data...")
            df, uid = make_synthetic_data(1200), args.user_id

    train(df, uid)
    print("\n[DONE] Model is ready to use.")
