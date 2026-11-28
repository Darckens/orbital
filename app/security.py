"""Passwords (bcrypt) and role checks for the signed-in user."""

import bcrypt
from fastapi import HTTPException, Request


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """bcrypt only reads 72 bytes and raises an error beyond: the sign-in is then simply refused."""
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
    """Anonymous visitor: redirect to sign in. Insufficient role: access denied."""
    user = current_user(request)
    if user is None:
        raise HTTPException(status_code=401)
    if not has_role(user, *roles):
        raise HTTPException(status_code=403)
    return user


def require_operator(request: Request) -> dict:
    """API dependency: writing is reserved for the Operator and Administrator roles."""
    return require_role(request, "OPERATOR", "ADMIN")


def require_admin(request: Request) -> dict:
    """API dependency: deleting and listing accounts are reserved for the Administrator."""
    return require_role(request, "ADMIN")
