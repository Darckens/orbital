"""Mots de passe (bcrypt) et contrôle des rôles de l'utilisateur connecté."""

import bcrypt
from fastapi import HTTPException, Request


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """bcrypt ne lit que 72 octets et lève une erreur au-delà : la connexion est alors simplement refusée."""
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except ValueError:
        return False


def current_user(request: Request) -> dict | None:
    session = request.scope.get("session")
    return session.get("user") if session else None


def has_role(user: dict | None, *roles: str) -> bool:
    return user is not None and any(role in user["roles"] for role in roles)


def require_role(request: Request, *roles: str) -> dict:
    """Visiteur anonyme : renvoi vers la connexion. Rôle insuffisant : accès refusé."""
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=401)
    if not has_role(user, *roles):
        raise HTTPException(status_code=403)
    return user


def require_operator(request: Request) -> dict:
    """Dépendance de l'API : écriture réservée aux rôles Opérateur et Administrateur."""
    return require_role(request, "OPERATOR", "ADMIN")


def require_admin(request: Request) -> dict:
    """Dépendance de l'API : suppressions et liste des comptes réservées à l'Administrateur."""
    return require_role(request, "ADMIN")
