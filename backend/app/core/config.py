
import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"

load_dotenv(ENV_FILE)

# Gemini configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.5-flash-lite"

# Supabase configuration
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET")
SUPABASE_JWT_AUDIENCE = os.getenv(
    "SUPABASE_JWT_AUDIENCE",
    "authenticated",
)
SUPABASE_JWKS_URL = os.getenv("SUPABASE_JWKS_URL")

if SUPABASE_URL and not SUPABASE_JWKS_URL:
    SUPABASE_JWKS_URL = (
        f"{SUPABASE_URL.rstrip('/')}/auth/v1/.well-known/jwks.json"
    )

# Conversation configuration
MAX_HISTORY_MESSAGES = 20

# PDF document configuration
try:
    PDF_MAX_UPLOAD_BYTES = max(
        1_048_576,
        min(
            int(os.getenv("AURA_PDF_MAX_BYTES", "10485760")),
            50_000_000,
        ),
    )
except ValueError:
    PDF_MAX_UPLOAD_BYTES = 10_485_760

# Validate configuration
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY not found in backend/.env")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("Supabase credentials not found in backend/.env")
