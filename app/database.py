"""Connexion à la base SQLite, fichier de pays, mots de passe et jeu de données initial."""

import csv
from datetime import date, datetime, timedelta
from pathlib import Path

import bcrypt
from sqlmodel import Session, SQLModel, create_engine, select

from .models import (
    Account,
    Agency,
    Destination,
    LaunchLog,
    LogLevel,
    Mission,
    MissionStatus,
    Role,
)

data_dir = Path(__file__).resolve().parent.parent / "data"
data_dir.mkdir(exist_ok=True)

database_url = f"sqlite:///{data_dir / 'orbital.db'}"
engine = create_engine(database_url, echo=False, connect_args={"check_same_thread": False})


def read_countries() -> dict[str, str]:
    """Pays de data/liste_pays.csv : nom français (celui enregistré) -> nom anglais."""
    with open(data_dir / "liste_pays.csv", encoding="utf-8-sig", newline="") as file:
        return {row["name_fr"]: row["name_en"] for row in csv.DictReader(file, delimiter=";")}


countries = read_countries()


def create_tables() -> None:
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """bcrypt ne lit que 72 octets et lève une erreur au-delà : la connexion est alors simplement refusée."""
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except ValueError:
        return False


def seed_if_empty() -> None:
    """Insère le jeu de démonstration si la base est vide.

    Les dates sont calculées à partir du jour de démarrage : la démonstration
    garde des tirs à venir quel que soit le jour où le site est lancé.
    """
    with Session(engine) as session:
        if session.exec(select(Agency)).first():
            return

        cnes = Agency(code="CNES", name="Centre National d'Études Spatiales",
                      country="France", founded_year=1961)
        nasa = Agency(code="NASA", name="National Aeronautics and Space Administration",
                      country="Etats-Unis", founded_year=1958)
        esa = Agency(code="ESA", name="Agence Spatiale Européenne",
                     country="France", founded_year=1975)
        spacex = Agency(code="SPACEX", name="Space Exploration Technologies",
                        country="Etats-Unis", founded_year=2002)
        roscosmos = Agency(code="ROSCOSMOS", name="Agence Spatiale Fédérale Russe",
                           country="Russie", founded_year=1992)
        session.add_all([cnes, nasa, esa, spacex, roscosmos])
        session.commit()

        today = date.today()
        missions = [
            Mission(code="ARIANE-42", name="Mise en orbite d'un satellite météo",
                    description="Lancement d'un satellite d'observation météorologique.",
                    agency=cnes, destination=Destination.LOW_EARTH_ORBIT,
                    launch_date=today + timedelta(days=45),
                    status=MissionStatus.PLANNED, crew_size=0, budget_millions=120.50,
                    created_by="system", updated_by="system"),
            Mission(code="ARTEMIS-3", name="Retour d'un équipage sur la Lune",
                    description="Mission habitée vers le pôle sud lunaire.",
                    agency=nasa, destination=Destination.MOON,
                    launch_date=today + timedelta(days=210),
                    status=MissionStatus.PLANNED, crew_size=4, budget_millions=4200.00,
                    created_by="system", updated_by="system"),
            Mission(code="MARS-EXPLORER", name="Rover d'exploration martien",
                    description="Dépôt d'un rover autonome dans le cratère Jezero.",
                    agency=esa, destination=Destination.MARS,
                    launch_date=today - timedelta(days=12),
                    status=MissionStatus.LAUNCHED, crew_size=0, budget_millions=890.75,
                    created_by="system", updated_by="system"),
            Mission(code="STARLINK-77", name="Déploiement d'une constellation",
                    description="Ajout de 60 satellites à la constellation.",
                    agency=spacex, destination=Destination.LOW_EARTH_ORBIT,
                    launch_date=today - timedelta(days=120),
                    status=MissionStatus.COMPLETED, crew_size=0, budget_millions=55.00,
                    created_by="system", updated_by="system"),
            Mission(code="VENUS-PROBE", name="Sonde atmosphérique de Vénus",
                    description="Étude de la composition de l'atmosphère vénusienne.",
                    agency=esa, destination=Destination.VENUS,
                    launch_date=today + timedelta(days=365),
                    status=MissionStatus.DRAFT, crew_size=0, budget_millions=None,
                    created_by="system", updated_by="system"),
            Mission(code="SOYOUZ-MS", name="Rotation d'équipage en orbite basse",
                    description="Relève de l'équipage de la station orbitale.",
                    agency=roscosmos, destination=Destination.LOW_EARTH_ORBIT,
                    launch_date=today + timedelta(days=30),
                    status=MissionStatus.PLANNED, crew_size=3, budget_millions=210.00,
                    created_by="system", updated_by="system"),
            Mission(code="JUNO-II", name="Survol des lunes de Jupiter",
                    description="Cartographie des lunes galiléennes.",
                    agency=nasa, destination=Destination.JUPITER,
                    launch_date=today - timedelta(days=400),
                    status=MissionStatus.ABORTED, crew_size=0, budget_millions=1300.00,
                    created_by="system", updated_by="system"),
        ]
        session.add_all(missions)
        session.commit()

        mars = session.exec(select(Mission).where(Mission.code == "MARS-EXPLORER")).one()
        session.add_all([
            LaunchLog(mission=mars, level=LogLevel.INFO, author="system",
                      message="Décollage nominal, séparation du premier étage confirmée.",
                      recorded_at=datetime.utcnow() - timedelta(days=12)),
            LaunchLog(mission=mars, level=LogLevel.INFO, author="system",
                      message="Trajectoire de transfert vers Mars validée.",
                      recorded_at=datetime.utcnow() - timedelta(days=11)),
            LaunchLog(mission=mars, level=LogLevel.WARN, author="system",
                      message="Écart de température détecté sur le module thermique.",
                      recorded_at=datetime.utcnow() - timedelta(days=4)),
        ])
        session.commit()

        admin = Account(username="admin", password_hash=hash_password("admin123"),
                        display_name="Administrateur", enabled=True, role=Role.ADMIN)
        operateur = Account(username="operateur", password_hash=hash_password("operateur123"),
                            display_name="Opérateur", enabled=True, role=Role.OPERATOR)
        visiteur = Account(username="visiteur", password_hash=hash_password("visiteur123"),
                           display_name="Visiteur", enabled=True, role=Role.VIEWER)
        session.add_all([admin, operateur, visiteur])
        session.commit()