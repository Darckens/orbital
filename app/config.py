"""Réglages de l'application : chemins, variables d'environnement et identité du centre de contrôle."""

import os
import secrets
from pathlib import Path

base_dir = Path(__file__).resolve().parent.parent
data_dir = base_dir / "data"
database_url = f"sqlite:///{data_dir / 'orbital.db'}"

# Sans ORBITAL_SECRET_KEY, une clé aléatoire est tirée à chaque démarrage : personne ne peut
# fabriquer un cookie de session valide, mais les sessions ouvertes sont perdues au redémarrage.
secret_key = os.environ.get("ORBITAL_SECRET_KEY") or secrets.token_urlsafe(32)
page_size = int(os.environ.get("ORBITAL_PAGE_SIZE", "8"))

call_sign = "ORBITAL-1"
version = "1.0"
author = "Ibrahim BENKHERFELLAH"
