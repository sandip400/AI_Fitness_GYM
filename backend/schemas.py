from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime


# ── Auth ──────────────────────────────────────────────────

class UserCreate(BaseModel):
    email:          EmailStr
    password:       str
    full_name:      str
    age:            int
    weight_kg:      float
    height_cm:      float
    fitness_goal:   str     # lose_weight | build_muscle | maintain
    activity_level: str     # sedentary | moderate | active


class UserOut(BaseModel):
    id:             int
    email:          str
    full_name:      str
    age:            int
    weight_kg:      float
    height_cm:      float
    fitness_goal:   str
    activity_level: str

    class Config:
        from_attributes = True


class Token(BaseModel):
    access_token: str
    token_type:   str


# ── Workout (Module 1) ────────────────────────────────────

class WorkoutFrame(BaseModel):
    image_base64: str   # base64-encoded JPEG frame from webcam
    exercise:     str   # bicep_curl | squat | pushup | deadlift


class WorkoutFeedback(BaseModel):
    rep_count:       int
    form_score:      float          # 0–100
    corrections:     List[str]      # e.g. ["Keep elbow pinned", "Go deeper"]
    joint_angles:    dict           # {"elbow_right": 145.2, "knee_right": 88.4}
    is_rep_complete: bool


class SessionCreate(BaseModel):
    exercise:          str
    rep_count:         int
    duration_sec:      int
    avg_form_score:    float
    performance_score: float
    notes:             Optional[str] = ""


class SessionOut(SessionCreate):
    id:         int
    started_at: datetime

    class Config:
        from_attributes = True


# ── Diet (Module 2) ───────────────────────────────────────

class DietRequest(BaseModel):
    dietary_preference: str             # vegetarian | vegan | non_veg | keto
    allergies:          Optional[List[str]] = []


class MealPlan(BaseModel):
    target_calories: float
    protein_g:       float
    carbs_g:         float
    fat_g:           float
    meals:           List[dict]         # [{meal, items, calories}]
    grocery_list:    List[str]


class FoodSearchResult(BaseModel):
    name:               str
    calories_per_100g:  float
    protein_g:          float
    carbs_g:            float
    fat_g:              float


class DietLogCreate(BaseModel):
    meal_name: str
    calories:  float
    protein_g: float
    carbs_g:   float
    fat_g:     float


# ── Chat (Module 5) ───────────────────────────────────────

class ChatRequest(BaseModel):
    message:              str
    conversation_history: Optional[List[dict]] = []


class ChatResponse(BaseModel):
    reply:             str
    sentiment:         str    # positive | neutral | negative
    motivational_mode: bool


# ── Habits (Module 4) ─────────────────────────────────────

class HabitPrediction(BaseModel):
    skip_probability:  float    # 0.0–1.0
    risk_level:        str      # low | medium | high
    nudge_message:     str
    recommended_time:  str


# ── Pose Analyzer (Module 6) ──────────────────────────────

class PoseScoreResult(BaseModel):
    overall_performance_score: float
    trend:                     str    # improving | stable | declining
    best_exercise:             str
    weakest_exercise:          str
    exercise_breakdown:        dict


# ── Gym Recommender (Module 7) ────────────────────────────

class GymSearchRequest(BaseModel):
    latitude:   float
    longitude:  float
    radius_km:  float = 5.0


class GymResult(BaseModel):
    name:         str
    address:      str
    distance_km:  float
    lat:          float
    lon:          float
    amenities:    List[str]


class WorkoutProgramRec(BaseModel):
    program_name:   str
    difficulty:     str
    duration_weeks: int
    match_score:    float
    description:    str


# ── IoT (Module 3) ────────────────────────────────────────

class IoTData(BaseModel):
    device_id:      str
    equipment_type: str     # treadmill | bike | rower | weights
    metric:         str     # speed | resistance | heart_rate | power
    value:          float
    unit:           str


class IoTRecommendation(BaseModel):
    action:              str    # increase_resistance | decrease_speed | rest | continue
    reason:              str
    new_value:           Optional[float] = None
    rest_duration_sec:   Optional[int]   = None
