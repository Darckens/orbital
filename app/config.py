"""Application settings: paths, environment variables and mission control identity."""

import os
import secrets
from pathlib import Path

base_dir = Path(__file__).resolve().parent.parent
data_dir = base_dir / "data"
database_url = f"sqlite:///{data_dir / 'orbital.db'}"

# Without ORBITAL_SECRET_KEY, a random key is drawn at each start: nobody can forge a valid
# session cookie, but open sessions are lost when the server restarts.
secret_key = os.environ.get("ORBITAL_SECRET_KEY") or secrets.token_urlsafe(32)
page_size = int(os.environ.get("ORBITAL_PAGE_SIZE", "8"))

call_sign = "ORBITAL-1"
version = "1.0"
author = "Ibrahim BENKHERFELLAH"
