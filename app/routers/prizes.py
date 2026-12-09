from typing import List

from fastapi import APIRouter, HTTPException, Path, status
from pymongo.errors import DuplicateKeyError

from app.controllers import prizes as prize_controller
from app.schemas import PrizeCreate, PrizeResponse

router = APIRouter(prefix="/prizes", tags=["Prizes"])


@router.post("/", response_model=PrizeResponse, status_code=status.HTTP_201_CREATED)
def create_prize(payload: PrizeCreate):
    try:
        return prize_controller.create_prize(payload)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A prize record already exists for this year and month.",
        )


@router.get("/", response_model=List[PrizeResponse])
def get_prizes():
    return prize_controller.get_prizes()


@router.get("/{year}/{month}", response_model=PrizeResponse)
def get_prize(year: int, month: int = Path(ge=1, le=12)):
    prize = prize_controller.get_prize(year, month)
    if prize is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No prize record found for {year}-{month:02d}.",
        )
    return prize
