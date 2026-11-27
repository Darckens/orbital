"""Réglages de l'application : chemins, variables d'environnement et identité du centre de contrôle."""

import os
from pathlib import Path

base_dir = Path(__file__).resolve().parent.parent
data_dir = base_dir / "data"
database_url = f"sqlite:///{data_dir / 'orbital.db'}"

secret_key = os.environ.get("ORBITAL_SECRET_KEY", "orbital-developpement")
page_size = int(os.environ.get("ORBITAL_PAGE_SIZE", "8"))

call_sign = "ORBITAL-1"
version = "1.0"
author = "Ibrahim BENKHERFELLAH"
