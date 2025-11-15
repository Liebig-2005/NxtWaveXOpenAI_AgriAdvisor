# main.py
from dotenv import load_dotenv
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.chatbot import router as chatbot_router
from routes.scanner import router as scanner_router

# Load environment variables from .env in the backend directory
# Make sure you run: uvicorn main:app --reload from the backend folder
load_dotenv()

app = FastAPI()

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(chatbot_router, prefix="/api/chatbot")
app.include_router(scanner_router, prefix="/api/scanner")

@app.get("/")
def home():
    return {"message": "FastAPI backend is running"}

# Optional: quick check that GEMINI_API_KEY is loaded
@app.get("/env-check")
def env_check():
    return {"GEMINI_API_KEY_present": bool(os.getenv("GEMINI_API_KEY"))}