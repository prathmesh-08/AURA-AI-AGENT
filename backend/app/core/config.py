import os
from pathlib import Path
from dotenv import load_dotenv

# Locate backend/.env
BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

# Load environment variables
load_dotenv(ENV_FILE)

# Gemini configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.5-flash-lite"

# Conversation configuration
MAX_HISTORY_MESSAGES = 20

# Validate configuration
if not GEMINI_API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY not found. Please check backend/.env"
    )