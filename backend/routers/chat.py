"""
Module 5 — Virtual Gym Buddy (AI Chat Companion)
-------------------------------------------------
- Uses Ollama (local Llama3 — completely free) for conversation
- Uses Hugging Face DistilBERT for sentiment analysis
- Switches to motivational mode when negative sentiment detected
- Supports both REST POST and WebSocket for real-time chat
- Stores full chat history in PostgreSQL
"""
import json
import os
import httpx
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from transformers import pipeline

from database import get_db, ChatMessage, User, WorkoutSession
from schemas import ChatRequest, ChatResponse
from auth import get_current_user

router       = APIRouter()
OLLAMA_URL   = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

# Lazy-load DistilBERT sentiment model on first use
# Downloads ~250MB once, runs locally — completely free
_sentiment_pipe = None

def _get_sentiment_pipe():
    global _sentiment_pipe
    if _sentiment_pipe is None:
        try:
            print("[Chat] Loading sentiment analysis model...")
            _sentiment_pipe = pipeline(
                "sentiment-analysis",
                model  = "distilbert-base-uncased-finetuned-sst-2-english",
                device = -1,   # CPU; change to 0 if you have a GPU
            )
            print("[Chat] Sentiment model ready")
        except Exception as e:
            print(f"[Chat] Sentiment model failed to load: {e}")
            return None
    return _sentiment_pipe


# ── Sentiment Analysis ────────────────────────────────────

def analyze_sentiment(text: str) -> str:
    """Returns 'positive', 'negative', or 'neutral'."""
    try:
        pipe = _get_sentiment_pipe()
        if pipe is None:
            return "neutral"
        result = pipe(text[:512])[0]
        label  = result["label"].lower()
        score  = result["score"]
        if   label == "positive" and score > 0.75: return "positive"
        elif label == "negative" and score > 0.65: return "negative"
        return "neutral"
    except Exception:
        return "neutral"


# ── System Prompt Builder ─────────────────────────────────

def build_system_prompt(user: User, workout_summary: dict, motivational: bool) -> str:
    prompt = f"""You are Flex — an expert AI gym coach and supportive fitness companion.
You are speaking with {user.full_name}, aged {user.age}.
Their fitness goal is: {user.fitness_goal.replace('_', ' ')}.
Activity level: {user.activity_level}.
Weight: {user.weight_kg}kg | Height: {user.height_cm}cm.

Their recent workout data:
- Sessions this week: {workout_summary.get('sessions_7d', 0)}
- Last exercise: {workout_summary.get('last_exercise', 'N/A')}
- Average form score: {workout_summary.get('avg_form', 'N/A')}

Your guidelines:
- Keep replies concise (2–4 sentences) unless giving a detailed plan.
- Be encouraging and specific — reference their actual data when relevant.
- Always give actionable advice tailored to their goal.
- Avoid generic advice. Sound like a personal coach who knows them.
"""
    if motivational:
        prompt += """
IMPORTANT — MOTIVATIONAL MODE ACTIVE:
The user appears discouraged or unmotivated right now.
1. First: acknowledge their feelings with empathy (one sentence).
2. Then: remind them of something specific from their progress.
3. Then: give ONE small, achievable action they can do RIGHT NOW.
4. End with a powerful, personal motivational line.
Keep it warm, energetic, and genuine — not generic.
"""
    return prompt


def get_workout_summary(user_id: int, db: Session) -> dict:
    from datetime import timedelta, datetime
    week_ago = datetime.utcnow() - timedelta(days=7)
    sessions = (
        db.query(WorkoutSession)
        .filter(WorkoutSession.user_id == user_id,
                WorkoutSession.started_at >= week_ago)
        .all()
    )
    if not sessions:
        return {"sessions_7d": 0, "last_exercise": None, "avg_form": None}
    avg_form = round(
        sum(s.avg_form_score for s in sessions if s.avg_form_score) / len(sessions), 1
    )
    return {
        "sessions_7d":    len(sessions),
        "last_exercise":  sessions[-1].exercise,
        "avg_form":       avg_form,
    }


# ── Ollama API Call ───────────────────────────────────────

async def call_ollama(system_prompt: str, messages: list[dict]) -> str:
    """
    Call local Ollama — runs Llama3 on your machine, completely free.
    Make sure Ollama is running: `ollama serve`
    Pull the model first: `ollama pull llama3`
    """
    payload = {
        "model":   OLLAMA_MODEL,
        "messages": [{"role": "system", "content": system_prompt}] + messages,
        "stream":   False,
        "options":  {"temperature": 0.7, "num_predict": 300},
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    except httpx.ConnectError:
        return (
            "I can't connect to my AI brain right now. "
            "Please make sure Ollama is running by typing `ollama serve` in your terminal, "
            "and that you've pulled a model with `ollama pull llama3`."
        )
    except Exception as e:
        return f"Something went wrong with the AI: {str(e)}"


# ── REST Endpoint ─────────────────────────────────────────

@router.post("/message", response_model=ChatResponse)
async def send_message(
    req:          ChatRequest,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """
    POST /chat/message
    Send a message to your AI gym buddy and get a response.

    Body:
    {
      "message": "I feel like skipping today",
      "conversation_history": [
        {"role": "user",      "content": "..."},
        {"role": "assistant", "content": "..."}
      ]
    }
    """
    sentiment         = analyze_sentiment(req.message)
    motivational_mode = sentiment == "negative"
    workout_summary   = get_workout_summary(current_user.id, db)
    system_prompt     = build_system_prompt(current_user, workout_summary, motivational_mode)

    # Keep last 10 messages for context window
    history = (req.conversation_history or [])[-10:]
    history.append({"role": "user", "content": req.message})

    reply = await call_ollama(system_prompt, history)

    # Save to database
    db.add(ChatMessage(user_id=current_user.id, role="user",
                       content=req.message, sentiment=sentiment))
    db.add(ChatMessage(user_id=current_user.id, role="assistant",
                       content=reply, sentiment="positive"))
    db.commit()

    return ChatResponse(
        reply             = reply,
        sentiment         = sentiment,
        motivational_mode = motivational_mode,
    )


@router.get("/history")
def get_history(
    limit:        int     = 50,
    db:           Session = Depends(get_db),
    current_user: User    = Depends(get_current_user),
):
    """GET /chat/history — Returns the last N messages for the user."""
    messages = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == current_user.id)
        .order_by(ChatMessage.created_at.asc())
        .limit(limit)
        .all()
    )
    return [
        {
            "role":       m.role,
            "content":    m.content,
            "sentiment":  m.sentiment,
            "created_at": m.created_at.isoformat(),
        }
        for m in messages
    ]


# ── WebSocket Endpoint ────────────────────────────────────

@router.websocket("/ws/{user_id}")
async def websocket_chat(
    websocket: WebSocket,
    user_id:   int,
    db:        Session = Depends(get_db),
):
    """
    WebSocket endpoint for real-time streaming chat.
    Frontend connects to: ws://localhost:8000/chat/ws/{user_id}

    Send JSON: {"message": "your message here"}
    Receive JSON: {"reply": "...", "sentiment": "...", "motivational_mode": false}
    """
    await websocket.accept()

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        await websocket.close(code=4001, reason="User not found")
        return

    conversation: list[dict] = []

    try:
        while True:
            raw        = await websocket.receive_text()
            data       = json.loads(raw)
            user_msg   = data.get("message", "").strip()
            if not user_msg:
                continue

            sentiment         = analyze_sentiment(user_msg)
            motivational_mode = sentiment == "negative"
            workout_summary   = get_workout_summary(user_id, db)
            system_prompt     = build_system_prompt(user, workout_summary, motivational_mode)

            conversation.append({"role": "user", "content": user_msg})
            reply = await call_ollama(system_prompt, conversation[-10:])
            conversation.append({"role": "assistant", "content": reply})

            # Save to DB
            db.add(ChatMessage(user_id=user_id, role="user",
                               content=user_msg, sentiment=sentiment))
            db.add(ChatMessage(user_id=user_id, role="assistant",
                               content=reply, sentiment="positive"))
            db.commit()

            await websocket.send_text(json.dumps({
                "reply":             reply,
                "sentiment":         sentiment,
                "motivational_mode": motivational_mode,
            }))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        await websocket.send_text(json.dumps({"error": str(e)}))
