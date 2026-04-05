"""
Module 3 — Smart Gym Assistant (AI + IoT Integration)
------------------------------------------------------
- Subscribes to MQTT topics from gym equipment (treadmill, bike, weights)
- Stores readings in PostgreSQL
- Returns AI-powered recommendations (increase/decrease resistance, rest, etc.)
- Also accepts direct HTTP POST if MQTT is not available
"""
import json
import os
import threading
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db, IoTReading, User
from schemas import IoTData, IoTRecommendation
from auth import get_current_user
import paho.mqtt.client as mqtt

router      = APIRouter()
MQTT_BROKER = os.getenv("MQTT_BROKER", "localhost")
MQTT_PORT   = int(os.getenv("MQTT_PORT", 1883))

# Latest readings cache (device_id → latest payload)
_readings: dict = {}


# ── MQTT Background Listener ──────────────────────────────

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("[IoT] Connected to MQTT broker")
        client.subscribe("gym/equipment/#")
    else:
        print(f"[IoT] MQTT connection failed, code {rc}")


def on_message(client, userdata, msg):
    """Callback — runs whenever a gym device publishes a reading."""
    try:
        device_id = msg.topic.split("/")[-1]
        payload   = json.loads(msg.payload.decode())
        _readings[device_id] = {**payload, "received_at": datetime.utcnow().isoformat()}
        print(f"[IoT] {device_id}: {payload}")
    except Exception as e:
        print(f"[IoT] Message parse error: {e}")


def _start_mqtt():
    client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION1)
    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        client.loop_forever()
    except Exception as e:
        print(f"[IoT] MQTT unavailable ({e}) — HTTP ingestion still works via POST /iot/ingest")


# Start MQTT subscriber in daemon thread (won't block FastAPI)
threading.Thread(target=_start_mqtt, daemon=True).start()


# ── AI Recommendation Logic ───────────────────────────────

def _recommend_treadmill(data: dict) -> IoTRecommendation:
    speed       = float(data.get("speed", 0))
    heart_rate  = float(data.get("heart_rate", 0))
    duration    = float(data.get("duration_min", 0))

    # Target heart rate zones (rough estimate: max HR = 220 - age)
    if heart_rate > 170:
        return IoTRecommendation(
            action    = "decrease_speed",
            reason    = "Heart rate is dangerously high. Reduce speed to stay safe.",
            new_value = max(4.0, round(speed - 1.5, 1)),
        )
    if heart_rate < 110 and duration > 5:
        return IoTRecommendation(
            action    = "increase_speed",
            reason    = "Heart rate is low. Increase speed to reach your cardio zone.",
            new_value = round(speed + 1.0, 1),
        )
    if duration > 45:
        return IoTRecommendation(
            action            = "rest",
            reason            = "You've been running for over 45 minutes. Time to cool down.",
            rest_duration_sec = 300,
        )
    return IoTRecommendation(action="continue", reason="You're in the optimal cardio zone. Keep it up! 🏃")


def _recommend_bike(data: dict) -> IoTRecommendation:
    resistance  = float(data.get("resistance", 5))
    power_w     = float(data.get("power_watts", 0))
    heart_rate  = float(data.get("heart_rate", 0))

    if heart_rate > 160:
        return IoTRecommendation(
            action    = "decrease_resistance",
            reason    = "Heart rate too high. Lower resistance for a sustainable effort.",
            new_value = max(1.0, resistance - 2),
        )
    if power_w < 80 and heart_rate < 120:
        return IoTRecommendation(
            action    = "increase_resistance",
            reason    = "Output is low. Increase resistance to challenge yourself.",
            new_value = min(20.0, resistance + 2),
        )
    return IoTRecommendation(action="continue", reason="Great pace! Maintaining optimal power output. 🚴")


def _recommend_weights(data: dict) -> IoTRecommendation:
    reps      = int(data.get("reps", 0))
    weight_kg = float(data.get("weight_kg", 0))
    rest_sec  = float(data.get("rest_seconds", 0))

    if reps >= 12 and rest_sec > 90:
        return IoTRecommendation(
            action    = "increase_resistance",
            reason    = "You completed 12+ reps with ease. Increase weight by 2.5 kg next set.",
            new_value = weight_kg + 2.5,
        )
    if reps < 5:
        return IoTRecommendation(
            action    = "decrease_resistance",
            reason    = "Rep count very low — reduce weight to maintain proper form.",
            new_value = max(2.5, weight_kg - 2.5),
        )
    if rest_sec < 60:
        return IoTRecommendation(
            action            = "rest",
            reason            = "Rest at least 60–90 seconds between sets for muscle recovery.",
            rest_duration_sec = int(90 - rest_sec),
        )
    return IoTRecommendation(action="continue", reason="Good set! Rest 60–90 seconds before the next one. 💪")


def _recommend_rower(data: dict) -> IoTRecommendation:
    spm        = float(data.get("strokes_per_min", 0))   # stroke rate
    heart_rate = float(data.get("heart_rate", 0))

    if heart_rate > 165:
        return IoTRecommendation(
            action    = "decrease_speed",
            reason    = "Heart rate too high. Slow your stroke rate to recover.",
            new_value = max(16.0, spm - 4),
        )
    if spm < 18:
        return IoTRecommendation(
            action    = "increase_speed",
            reason    = "Stroke rate is low. Aim for 20–26 strokes/min for a good workout.",
            new_value = spm + 4,
        )
    return IoTRecommendation(action="continue", reason="Solid rowing pace! Keep your strokes smooth. 🚣")


ANALYZERS = {
    "treadmill": _recommend_treadmill,
    "bike":      _recommend_bike,
    "weights":   _recommend_weights,
    "rower":     _recommend_rower,
}


# ── Endpoints ─────────────────────────────────────────────

@router.post("/ingest", response_model=IoTRecommendation)
def ingest(
    data:         IoTData,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    POST /iot/ingest
    Accept sensor data from gym equipment (use this if sending directly via HTTP).
    Returns an AI recommendation for that device.

    Example body:
    {
      "device_id": "treadmill_01",
      "equipment_type": "treadmill",
      "metric": "speed",
      "value": 8.5,
      "unit": "km/h"
    }
    """
    # Persist reading
    reading = IoTReading(
        device_id      = data.device_id,
        equipment_type = data.equipment_type,
        metric         = data.metric,
        value          = data.value,
        unit           = data.unit,
    )
    db.add(reading)
    db.commit()

    # Cache latest
    _readings[data.device_id] = data.model_dump()

    # Return AI recommendation
    analyzer = ANALYZERS.get(data.equipment_type)
    if not analyzer:
        return IoTRecommendation(action="continue", reason="Unknown equipment type — no recommendation available.")
    return analyzer(data.model_dump())


@router.get("/devices")
def get_devices(current_user: User = Depends(get_current_user)):
    """GET /iot/devices — Returns all active devices and their latest readings."""
    return {"active_devices": _readings, "count": len(_readings)}


@router.get("/recommend/{device_id}", response_model=IoTRecommendation)
def get_recommendation(
    device_id:    str,
    current_user: User = Depends(get_current_user),
):
    """
    GET /iot/recommend/{device_id}
    Get an AI recommendation for a device's most recent cached reading.
    """
    data = _readings.get(device_id)
    if not data:
        raise HTTPException(status_code=404, detail=f"No readings found for device '{device_id}'")

    eq_type  = data.get("equipment_type", "")
    analyzer = ANALYZERS.get(eq_type)
    if not analyzer:
        return IoTRecommendation(action="continue", reason="No recommendation available for this equipment type.")
    return analyzer(data)


@router.get("/history")
def get_history(
    device_id:    str,
    limit:        int     = 50,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """GET /iot/history?device_id=treadmill_01 — Returns historical readings."""
    readings = (
        db.query(IoTReading)
        .filter(IoTReading.device_id == device_id)
        .order_by(IoTReading.recorded_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "metric":      r.metric,
            "value":       r.value,
            "unit":        r.unit,
            "recorded_at": r.recorded_at.isoformat(),
        }
        for r in readings
    ]


@router.post("/simulate")
def simulate_device(
    equipment_type: str,
    current_user:   User = Depends(get_current_user),
):
    """
    POST /iot/simulate?equipment_type=treadmill
    Generates a mock reading to test IoT recommendations without real hardware.
    """
    import random
    mock_data = {
        "treadmill": {"device_id": "sim_treadmill", "equipment_type": "treadmill",
                      "speed": round(random.uniform(6, 12), 1), "heart_rate": random.randint(110, 175),
                      "duration_min": random.randint(5, 60)},
        "bike":      {"device_id": "sim_bike", "equipment_type": "bike",
                      "resistance": random.randint(3, 18), "power_watts": random.randint(60, 250),
                      "heart_rate": random.randint(100, 165)},
        "weights":   {"device_id": "sim_weights", "equipment_type": "weights",
                      "reps": random.randint(3, 15), "weight_kg": random.choice([20, 30, 40, 50, 60]),
                      "rest_seconds": random.randint(30, 180)},
    }
    data = mock_data.get(equipment_type)
    if not data:
        raise HTTPException(status_code=400, detail="Valid options: treadmill, bike, weights")

    _readings[data["device_id"]] = data
    analyzer = ANALYZERS[equipment_type]
    rec      = analyzer(data)
    return {"simulated_data": data, "recommendation": rec}
