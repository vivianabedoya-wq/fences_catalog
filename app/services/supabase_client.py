import httpx
import os
from dotenv import load_dotenv
from supabase import create_client

_original_init = httpx.Client.__init__
def _patched_init(self, *args, proxy=None, **kwargs):
    if proxy is not None:
        kwargs.setdefault("proxies", proxy)
    return _original_init(self, *args, **kwargs)

httpx.Client.__init__ = _patched_init

load_dotenv()
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Define SUPABASE_URL y SUPABASE_KEY en tu .env")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
