# AI Gym & Fitness Assistant — Backend

## Folder Structure
```
backend/
├── main.py                  # FastAPI app entry point
├── database.py              # SQLAlchemy models + DB session
├── schemas.py               # Pydantic request/response models
├── auth.py                  # JWT auth + password hashing
├── requirements.txt
├── .env.example             # Copy this to .env and fill in values
├── routers/
│   ├── workout.py           # Module 1 — MediaPipe pose + rep counting
│   ├── diet.py              # Module 2 — Meal plans + USDA food search
│   ├── iot.py               # Module 3 — MQTT + IoT recommendations
│   ├── habits.py            # Module 4 — Behavioral skip prediction
│   ├── chat.py              # Module 5 — Ollama LLM + sentiment analysis
│   ├── pose.py              # Module 6 — Performance scoring + reports
│   └── recommender.py       # Module 7 — OSM gym search + program recs
└── ml_models/
    ├── train_habit_model.py  # Train skip predictor (RandomForest)
    ├── train_pose_scorer.py  # Train form scorer (GradientBoosting)
    └── saved/               # Trained .pkl files go here (auto-created)
```

---

## Step 1 — Install prerequisites

```bash
# Python 3.10+
python --version

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install all dependencies
pip install -r requirements.txt
```

---

## Step 2 — Set up PostgreSQL

```bash
# Install PostgreSQL
sudo apt install postgresql     # Linux
brew install postgresql         # macOS

# Create database
createdb gym_assistant

# Create user (optional)
psql -c "CREATE USER gymuser WITH PASSWORD 'yourpassword';"
psql -c "GRANT ALL PRIVILEGES ON DATABASE gym_assistant TO gymuser;"
```

---

## Step 3 — Configure environment

```bash
cp .env.example .env
# Edit .env and set your DATABASE_URL and SECRET_KEY
```

---

## Step 4 — Install and start Ollama (free local LLM)

```bash
# Install Ollama from https://ollama.com
curl -fsSL https://ollama.com/install.sh | sh

# Pull Llama3 model (~4GB download, one-time)
ollama pull llama3

# Start Ollama server (keep this running in a separate terminal)
ollama serve
```

---

## Step 5 — (Optional) Install Mosquitto MQTT broker

```bash
sudo apt install mosquitto mosquitto-clients
sudo systemctl start mosquitto

# Test:
mosquitto_pub -t "gym/equipment/treadmill" -m '{"speed":8,"heart_rate":140,"duration_min":10}'
```

---

## Step 6 — Train ML models

```bash
# Train with synthetic data (no real data needed to start)
python ml_models/train_pose_scorer.py
python ml_models/train_habit_model.py --synthetic

# Later, train on real user data:
python ml_models/train_habit_model.py --user_id 1
```

---

## Step 7 — Run the server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Visit **http://localhost:8000/docs** for full interactive API documentation.

---

## All Free Tools Used

| Tool              | Purpose                    | Cost   |
|-------------------|----------------------------|--------|
| FastAPI           | Backend framework          | Free   |
| PostgreSQL        | Database                   | Free   |
| MediaPipe         | Pose detection             | Free   |
| Ollama + Llama3   | LLM chat (local)           | Free   |
| Hugging Face      | Sentiment analysis (local) | Free   |
| USDA FoodData API | Nutrition database         | Free   |
| OpenStreetMap     | Gym location search        | Free   |
| Mosquitto MQTT    | IoT communication          | Free   |
| scikit-learn      | ML models                  | Free   |
