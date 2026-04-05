from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from dotenv import load_dotenv
import os

from database import get_db, create_tables, User
from schemas import UserCreate, UserOut, Token
from auth import hash_password, verify_password, create_access_token, get_current_user

from routers import workout, diet, habits, chat, pose, recommender, iot

load_dotenv()

app = FastAPI(
    title="AI Gym & Fitness Assistant",
    description="All-in-one AI fitness ecosystem — free open-source stack",
    version="1.0.0",
)

# ── CORS ──────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        os.getenv("FRONTEND_URL", "http://localhost:3000"),
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://0.0.0.0:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────
app.include_router(workout.router,     prefix="/workout",   tags=["Module 1 – Gym Trainer"])
app.include_router(diet.router,        prefix="/diet",      tags=["Module 2 – Dietician"])
app.include_router(iot.router,         prefix="/iot",       tags=["Module 3 – Smart Gym IoT"])
app.include_router(habits.router,      prefix="/habits",    tags=["Module 4 – Habit Tracker"])
app.include_router(chat.router,        prefix="/chat",      tags=["Module 5 – Gym Buddy"])
app.include_router(pose.router,        prefix="/pose",      tags=["Module 6 – Pose Analyzer"])
app.include_router(recommender.router, prefix="/recommend", tags=["Module 7 – Gym Recommender"])


# ── Auth Endpoints ────────────────────────────────────────

@app.post("/auth/register", response_model=UserOut)
def register(user_in: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email           = user_in.email,
        hashed_password = hash_password(user_in.password),
        full_name       = user_in.full_name,
        age             = user_in.age,
        weight_kg       = user_in.weight_kg,
        height_cm       = user_in.height_cm,
        fitness_goal    = user_in.fitness_goal,
        activity_level  = user_in.activity_level,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/auth/login", response_model=Token)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    token = create_access_token({"sub": user.email})
    return {"access_token": token, "token_type": "bearer"}


@app.get("/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@app.get("/health")
def health():
    return {"status": "ok", "message": "AI Gym Assistant is running"}


# ── Startup ───────────────────────────────────────────────
@app.on_event("startup")
def startup():
    create_tables()
    os.makedirs("ml_models/saved", exist_ok=True)
    print("[OK] Database tables ready")
    print("[OK] Visit http://localhost:8000/docs for interactive API docs")
