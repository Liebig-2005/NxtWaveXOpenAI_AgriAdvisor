# routes/chatbot.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict
import os
import re
import google.generativeai as genai

router = APIRouter()

# Request/Response models
class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    reply: str

# In-memory database for chat history
chat_history_db: Dict[str, List[Dict[str, str]]] = {}

# Clean markdown and formatting
def clean_markdown(text: str) -> str:
    """Remove markdown formatting and clean text"""
    if not text:
        return ""
    # Remove asterisks
    text = text.replace('*', '')
    # Remove markdown links
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    # Remove markdown bold/italic
    text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^\*]+)\*', r'\1', text)
    # Remove markdown headers
    text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
    # Clean up extra whitespace
    text = re.sub(r'\n\s*\n', '\n\n', text)
    return text.strip()

async def call_gemini(message: str, chat_history: Optional[List[Dict[str, str]]] = None) -> str:
    """Call Gemini API with proper chat history format"""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="Gemini API key is not configured. Please set GEMINI_API_KEY environment variable.")

    try:
        genai.configure(api_key=api_key)
        
        # Initialize model
        model = genai.GenerativeModel("gemini-1.5-flash")
        
        # System instruction
        system_instruction = """You are an expert agricultural assistant. Your role is to help farmers with:
- Crop management and farming techniques
- Disease identification and treatment
- Soil management and fertilization
- Weather-related farming advice
- Market prices and crop recommendations
- General agricultural best practices

Always provide clear, practical, and actionable advice. Use simple language that farmers can easily understand. 
Respond in plain text without markdown formatting."""
        
        # Build conversation history for Gemini
        history = []
        if chat_history:
            # Convert our format to Gemini's format
            # Gemini expects list of (user_message, assistant_message) tuples
            for i in range(0, len(chat_history) - 1, 2):
                if i + 1 < len(chat_history):
                    user_msg = chat_history[i].get("message", "")
                    assistant_msg = chat_history[i + 1].get("message", "")
                    if user_msg and assistant_msg:
                        history.append((user_msg, assistant_msg))
        
        # Start chat session with history
        if history:
            chat = model.start_chat(history=history)
            response = chat.send_message(message)
        else:
            # First message - use system instruction in the prompt
            prompt = f"{system_instruction}\n\nUser: {message}\nAssistant:"
            response = model.generate_content(prompt)
        
        # Extract text from response
        if hasattr(response, 'text'):
            reply_text = response.text
        elif hasattr(response, 'candidates') and response.candidates:
            reply_text = response.candidates[0].content.parts[0].text
        else:
            reply_text = str(response)
        
        # Clean the response
        cleaned_reply = clean_markdown(reply_text)
        return cleaned_reply if cleaned_reply else "I apologize, but I couldn't generate a response. Please try again."
        
    except Exception as e:
        error_msg = str(e)
        print(f"Gemini API error: {error_msg}")
        # Provide user-friendly error messages
        if "API key" in error_msg.lower() or "authentication" in error_msg.lower():
            raise HTTPException(status_code=500, detail="API authentication failed. Please check your Gemini API key.")
        elif "quota" in error_msg.lower() or "rate limit" in error_msg.lower():
            raise HTTPException(status_code=429, detail="API rate limit exceeded. Please try again later.")
        else:
            raise HTTPException(status_code=500, detail=f"Error generating response: {error_msg}")

# ============================
# MAIN ROUTE used by React
# ============================
@router.post("/", response_model=ChatResponse)
async def chatbot_root(req: ChatRequest):
    """
    Chatbot endpoint for React frontend
    Body: { "message": "text" }
    Response: { "reply": "text" }
    """
    user_message = req.message.strip()
    if not user_message:
        raise HTTPException(status_code=400, detail="Message is required and cannot be empty")

    session_id = "default-session"  # Simple session management
    chat_history = chat_history_db.get(session_id, [])

    try:
        # Get Gemini reply
        bot_reply = await call_gemini(user_message, chat_history)
        
        # Save to history (only if successful)
        if session_id not in chat_history_db:
            chat_history_db[session_id] = []
        
        chat_history_db[session_id].append({"role": "user", "message": user_message})
        chat_history_db[session_id].append({"role": "assistant", "message": bot_reply})
        
        # Keep only last 20 messages (10 exchanges) to avoid token limits
        if len(chat_history_db[session_id]) > 20:
            chat_history_db[session_id] = chat_history_db[session_id][-20:]
        
        return {"reply": bot_reply}
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        print(f"Unexpected error in chatbot: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")