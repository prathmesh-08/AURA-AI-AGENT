
from supabase import create_client, Client

from app.core.config import SUPABASE_URL, SUPABASE_KEY


# Initialize Supabase client
supabase: Client = create_client(
    SUPABASE_URL,
    SUPABASE_KEY
)


def get_database() -> Client:
    """Return the Supabase database client."""
    return supabase
