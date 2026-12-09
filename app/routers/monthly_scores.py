from typing import List, Optional

from fastapi import APIRouter, Header, HTTPException, Path, status
from pymongo.errors import DuplicateKeyError

from app.auth import get_authenticated_user
from app.controllers import monthly_scores as score_controller
from app.schemas import (
    MonthlyLeaderboardResponse,
    MonthlyScoreCreate,
    MonthlyScoreResponse,
    MonthlyScoreUpdate,
)

router = APIRouter(prefix="/monthly-scores", tags=["Monthly Scores"])


@router.post("/", response_model=MonthlyScoreResponse, status_code=status.HTTP_201_CREATED)
def create_monthly_score(
    payload: MonthlyScoreCreate,
    authorization: Optional[str] = Header(default=None),
):
    user = get_authenticated_user(authorization)
    try:
        return score_controller.create_monthly_score(user, payload)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A monthly score already exists for this user and period.",
        )


@router.get("/me", response_model=List[MonthlyScoreResponse])
def get_user_monthly_scores(authorization: Optional[str] = Header(default=None)):
    user = get_authenticated_user(authorization)
    return score_controller.get_user_monthly_scores(user)


@router.get(
    "/leaderboard/{year}/{month}",
    response_model=MonthlyLeaderboardResponse,
)
def get_monthly_leaderboard(
    year: int,
    month: int = Path(ge=1, le=12),
    authorization: Optional[str] = Header(default=None),
):
    user = get_authenticated_user(authorization)
    return score_controller.get_monthly_leaderboard(user, year, month)


@router.get(
    "/me/{year}/{month}",
    response_model=MonthlyScoreResponse,
)
def get_monthly_score(
    year: int,
    month: int = Path(ge=1, le=12),
    authorization: Optional[str] = Header(default=None),
):
    user = get_authenticated_user(authorization)
    score = score_controller.get_monthly_score(user, year, month)
    if score is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No score found for the authenticated user in {year}-{month:02d}.",
        )
    return score


@router.put(
    "/me/{year}/{month}",
    response_model=MonthlyScoreResponse,
)
def update_monthly_score(
    payload: MonthlyScoreUpdate,
    year: int,
    month: int = Path(ge=1, le=12),
    authorization: Optional[str] = Header(default=None),
):
    user = get_authenticated_user(authorization)
    return score_controller.update_monthly_score(user, year, month, payload.monthScore)
