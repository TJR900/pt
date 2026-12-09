from hashlib import sha256
from typing import Optional

from fastapi import HTTPException, status

from app import database


def hash_profile_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def get_authenticated_user(authorization: Optional[str]) -> dict:
    scheme, separator, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not separator or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Profile authentication is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    database.initialize_user_storage()
    user = database.users_collection.find_one({
        "profile_token_hash": hash_profile_token(token.strip()),
    })
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid profile credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
