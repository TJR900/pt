from datetime import datetime, timezone
from typing import List, Optional

import pycountry

from app import database
from app.schemas import MonthlyScoreCreate

LEADERBOARD_LIMIT = 25


def _country_code(user: dict) -> str:
    country_code = user.get("countryCode", "")
    if (
        isinstance(country_code, str)
        and len(country_code) == 2
        and country_code.isascii()
        and country_code.isalpha()
    ):
        return country_code.upper()

    country = user.get("country", "")
    if isinstance(country, str) and country.strip():
        try:
            return pycountry.countries.lookup(country.strip()).alpha_2
        except LookupError:
            pass
    return ""


def _serialize_score(score: dict) -> dict:
    return {
        key: value
        for key, value in score.items()
        if key not in {"_id", "profile_token_hash", "legacy_unassigned"}
    }


def _sync_user_total_score(user: dict) -> None:
    monthly_scores = database.monthly_scores_collection.find(
        {"profile_token_hash": user["profile_token_hash"]},
    )
    total_score = sum(
        (score["monthScore"] for score in monthly_scores),
        0.0,
    )
    database.users_collection.update_one(
        {"profile_token_hash": user["profile_token_hash"]},
        {"$set": {"score": total_score}},
    )


def create_monthly_score(user: dict, score: MonthlyScoreCreate) -> dict:
    now = datetime.now(timezone.utc)
    score_document = {
        "profile_token_hash": user["profile_token_hash"],
        "year": score.year,
        "month": score.month,
        "monthScore": score.monthScore,
        "createdAt": now,
        "updatedAt": now,
    }
    database.monthly_scores_collection.insert_one(score_document)
    _sync_user_total_score(user)
    return _serialize_score(score_document)


def get_user_monthly_scores(user: dict) -> List[dict]:
    scores = database.monthly_scores_collection.find(
        {"profile_token_hash": user["profile_token_hash"]},
    ).sort([("year", -1), ("month", -1)])
    return [_serialize_score(score) for score in scores]


def get_monthly_score(user: dict, year: int, month: int) -> Optional[dict]:
    score = database.monthly_scores_collection.find_one(
        {
            "profile_token_hash": user["profile_token_hash"],
            "year": year,
            "month": month,
        },
    )
    if score is None:
        return None
    return _serialize_score(score)


def get_monthly_leaderboard(user: dict, year: int, month: int) -> dict:
    profile_token_hash = user["profile_token_hash"]
    month_filter = {
        "year": year,
        "month": month,
        "profile_token_hash": {"$exists": True},
    }
    current_score_document = database.monthly_scores_collection.find_one({
        "profile_token_hash": profile_token_hash,
        "year": year,
        "month": month,
    })
    current_score = current_score_document["monthScore"] if current_score_document else 0.0
    rank = None
    if current_score_document is not None:
        rank = 1 + database.monthly_scores_collection.count_documents({
            **month_filter,
            "monthScore": {"$gt": current_score},
        }) + database.monthly_scores_collection.count_documents({
            **month_filter,
            "monthScore": current_score,
            "profile_token_hash": {"$lt": profile_token_hash},
        })

    top_score_documents = list(
        database.monthly_scores_collection.find(month_filter)
        .sort([("monthScore", -1), ("profile_token_hash", 1)])
        .limit(LEADERBOARD_LIMIT)
    )
    profile_hashes = {
        score["profile_token_hash"]
        for score in top_score_documents
    }
    profile_hashes.add(profile_token_hash)
    users_by_hash = {
        account["profile_token_hash"]: account
        for account in database.users_collection.find({
            "profile_token_hash": {"$in": list(profile_hashes)},
        })
    }

    top25 = []
    for index, score in enumerate(top_score_documents):
        account = users_by_hash.get(score["profile_token_hash"])
        top25.append({
            "rank": index + 1,
            "name": account.get("name", "Former participant") if account else "Former participant",
            "countryCode": _country_code(account) if account else "",
            "monthScore": score["monthScore"],
            "isCurrentUser": score["profile_token_hash"] == profile_token_hash,
        })
    current_user_entry = None if rank is None else {
        "rank": rank,
        "name": user["name"],
        "countryCode": _country_code(user),
        "monthScore": current_score,
        "isCurrentUser": True,
    }
    if rank is not None and rank <= LEADERBOARD_LIMIT and not any(
        entry["isCurrentUser"] for entry in top25
    ):
        top25.append(current_user_entry)
        top25.sort(key=lambda entry: entry["rank"])
        top25 = top25[:LEADERBOARD_LIMIT]

    return {
        "year": year,
        "month": month,
        "top25": top25,
        "currentUser": current_user_entry,
    }


def update_monthly_score(user: dict, year: int, month: int, month_score: float) -> dict:
    now = datetime.now(timezone.utc)
    database.monthly_scores_collection.update_one(
        {
            "profile_token_hash": user["profile_token_hash"],
            "year": year,
            "month": month,
        },
        {
            "$set": {"monthScore": month_score, "updatedAt": now},
            "$setOnInsert": {"createdAt": now},
        },
        upsert=True,
    )
    score = get_monthly_score(user, year, month)
    if score is None:
        raise RuntimeError("Monthly score was not available after the update.")
    _sync_user_total_score(user)
    return score
