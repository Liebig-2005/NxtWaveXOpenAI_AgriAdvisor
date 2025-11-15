# routes/chatbot.py
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from typing import Optional
from datetime import datetime
import uuid
import os
import base64
import io
import re
from PIL import Image
import google.generativeai as genai

router = APIRouter()

# In-memory database
chat_history_db = {}

# Clean markdown
def clean_markdown(text: str) -> str:
    text = re.sub(r'\\(.?)\\*', r'\1', text)
    text = re.sub(r'(.*?)', r'\1', text)
    text = re.sub(r'\(.?)\*', r'\1', text)
    text = re.sub(r'(.*?)', r'\1', text)
    text = text.replace('*', '')
    return text.strip()

async def call_gemini(message: str, chat_history: list = None) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "Gemini API key missing."

    genai.configure(api_key=api_key)

    system_prompt = """
You are an agriculture expert. Reply in simple, clear, plain text only.
No markdown. No symbols. Give practical farming advice.
"""

    context = ""
    if chat_history:
        for h in chat_history[-10:]:
            context += f"{h['role']}: {h['message']}\n"

    prompt = f"{system_prompt}\n{context}\nUser: {message}\nAssistant:"

    try:
        model = genai.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        return clean_markdown(response.text)
    except Exception as e:
        return f"Error generating reply: {str(e)}"


# ============================
# MAIN ROUTE used by React
# ============================
@router.post("/")
async def chatbot_root(req: dict):
    """
    This matches React's POST to /api/chatbot/
    Body: { "message": "text" }
    Response must be: { "reply": "text" }
    """
    user_message = req.get("message", "").strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="Message is required")

    session_id = "default-session"  # simple session
    chat_history = chat_history_db.get(session_id, [])

    # Get Gemini reply
    bot_reply = await call_gemini(user_message, chat_history)

    # Save history
    if session_id not in chat_history_db:
        chat_history_db[session_id] = []

    chat_history_db[session_id].append({"role": "user", "message": user_message})
    chat_history_db[session_id].append({"role": "assistant", "message": bot_reply})

    return {"reply": bot_reply}