from sqlalchemy import (
    create_engine, Column, Integer, String,
    Float, Boolean, DateTime, Text, ForeignKey
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./gym.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine       = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base         = declarative_base()


# ── ORM Models ────────────────────────────────────────────

class User(Base):
    __tablename__ = "users"

    id               = Column(Integer, primary_key=True, index=True)
    email            = Column(String, unique=True, index=True, nullable=False)
    hashed_password  = Column(String, nullable=False)
    full_name        = Column(String)
    age              = Column(Integer)
    weight_kg        = Column(Float)
    height_cm        = Column(Float)
    fitness_goal     = Column(String)   # lose_weight | build_muscle | maintain
    activity_level   = Column(String)   # sedentary | moderate | active
    is_active        = Column(Boolean, default=True)
    created_at       = Column(DateTime, default=datetime.utcnow)

    sessions         = relationship("WorkoutSession", back_populates="user")
    diet_logs        = relationship("DietLog",        back_populates="user")
    chat_messages    = relationship("ChatMessage",    back_populates="user")


class WorkoutSession(Base):
    __tablename__ = "workout_sessions"

    id                = Column(Integer, primary_key=True, index=True)
    user_id           = Column(Integer, ForeignKey("users.id"))
    exercise          = Column(String)           # bicep_curl | squat | pushup
    rep_count         = Column(Integer)
    duration_sec      = Column(Integer)
    avg_form_score    = Column(Float)            # 0–100
    performance_score = Column(Float)            # Module 6 composite score
    notes             = Column(Text)
    started_at        = Column(DateTime, default=datetime.utcnow)

    user              = relationship("User", back_populates="sessions")
    rep_details       = relationship("RepDetail", back_populates="session")


class RepDetail(Base):
    __tablename__ = "rep_details"

    id          = Column(Integer, primary_key=True, index=True)
    session_id  = Column(Integer, ForeignKey("workout_sessions.id"))
    rep_number  = Column(Integer)
    joint_angles = Column(Text)             # JSON string of all angles
    form_score  = Column(Float)
    recorded_at = Column(DateTime, default=datetime.utcnow)

    session     = relationship("WorkoutSession", back_populates="rep_details")


class DietLog(Base):
    __tablename__ = "diet_logs"

    id        = Column(Integer, primary_key=True, index=True)
    user_id   = Column(Integer, ForeignKey("users.id"))
    meal_name = Column(String)
    calories  = Column(Float)
    protein_g = Column(Float)
    carbs_g   = Column(Float)
    fat_g     = Column(Float)
    logged_at = Column(DateTime, default=datetime.utcnow)

    user      = relationship("User", back_populates="diet_logs")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"))
    role       = Column(String)    # user | assistant
    content    = Column(Text)
    sentiment  = Column(String)    # positive | neutral | negative
    created_at = Column(DateTime, default=datetime.utcnow)

    user       = relationship("User", back_populates="chat_messages")


class IoTReading(Base):
    __tablename__ = "iot_readings"

    id             = Column(Integer, primary_key=True, index=True)
    device_id      = Column(String)
    equipment_type = Column(String)   # treadmill | bike | weights | rower
    metric         = Column(String)   # speed | resistance | heart_rate | power
    value          = Column(Float)
    unit           = Column(String)
    recorded_at    = Column(DateTime, default=datetime.utcnow)


# ── DB Session Dependency ─────────────────────────────────

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    Base.metadata.create_all(bind=engine)
