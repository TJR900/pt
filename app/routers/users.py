import secrets
from typing import Optional

from fastapi import APIRouter, Header, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app import database
from app.auth import get_authenticated_user, hash_profile_token
from app.schemas import (
    UserCreate,
    UserProfileUpdate,
    UserRegistrationResponse,
    UserResponse,
)

router = APIRouter(prefix="/users", tags=["Users"])


def _serialize(doc: dict) -> dict:
    result = dict(doc)
    result.pop("_id", None)
    result.pop("profile_token_hash", None)
    return result


@router.post(
    "/register",
    response_model=UserRegistrationResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(payload: UserCreate):
    """Register a user and return a one-time profile credential."""
    database.initialize_user_storage()
    profile_token = secrets.token_urlsafe(32)
    user = {
        "username": payload.username,
        "email": payload.email,
        "country": payload.country,
        "countryCode": payload.countryCode,
        "name": payload.name,
        "score": payload.score,
        "profile_token_hash": hash_profile_token(profile_token),
    }
    try:
        database.users_collection.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=409,
            detail="Duplicate profile credential. Please retry.",
        )

    created = database.users_collection.find_one({
        "profile_token_hash": hash_profile_token(profile_token),
    })
    return {**_serialize(created), "profile_token": profile_token}


@router.get("/me", response_model=UserResponse)
def get_user(authorization: Optional[str] = Header(default=None)):
    """Fetch a user after verifying the private profile credential."""
    user = get_authenticated_user(authorization)
    return _serialize(user)


@router.put("/me", response_model=UserResponse)
def update_user(
    payload: UserProfileUpdate,
    authorization: Optional[str] = Header(default=None),
):
    user = get_authenticated_user(authorization)
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Name cannot be blank.")
    email = str(payload.email).strip().lower()

    database.users_collection.update_one(
        {"profile_token_hash": user["profile_token_hash"]},
        {"$set": {
            "name": name,
            "email": email,
            "username": email.split("@", 1)[0],
        }},
    )

    updated = database.users_collection.find_one({
        "profile_token_hash": user["profile_token_hash"],
    })
    if updated is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return _serialize(updated)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    authorization: Optional[str] = Header(default=None),
):
    """Delete a user after verifying the private profile credential."""
    user = get_authenticated_user(authorization)
    database.users_collection.delete_one({
        "profile_token_hash": user["profile_token_hash"],
    })
