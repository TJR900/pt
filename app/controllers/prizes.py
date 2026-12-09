from typing import List, Optional

from app.database import prizes_collection
from app.schemas import PrizeCreate


def create_prize(prize: PrizeCreate) -> dict:
    prize_document = prize.model_dump()
    prizes_collection.insert_one(prize_document)
    return prize_document


def get_prizes() -> List[dict]:
    return list(prizes_collection.find({}, {"_id": 0}))


def get_prize(year: int, month: int) -> Optional[dict]:
    return prizes_collection.find_one(
        {"year": year, "month": month},
        {"_id": 0},
    )
