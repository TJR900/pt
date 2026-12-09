from threading import Lock

from pymongo import ASCENDING, DESCENDING, MongoClient
from app.config import settings

client = MongoClient(
    settings.mongodb_url,
    serverSelectionTimeoutMS=10000,
)
db = client[settings.database_name]

# Collections
users_collection = db["users"]
prizes_collection = db["prizes"]
monthly_scores_collection = db["monthly_scores"]

_user_storage_initialized = False
_user_storage_lock = Lock()


def initialize_user_storage() -> None:
    global _user_storage_initialized
    if _user_storage_initialized:
        return

    with _user_storage_lock:
        if _user_storage_initialized:
            return

        for index in users_collection.list_indexes():
            index_keys = index.get("key", {})
            if (
                index.get("unique") and index_keys == {"email": ASCENDING}
            ) or "user_id" in index_keys:
                users_collection.drop_index(index["name"])

        users_collection.create_index(
            [("profile_token_hash", ASCENDING)],
            unique=True,
            sparse=True,
        )

        _migrate_monthly_score_owners()
        users_collection.update_many(
            {"user_id": {"$exists": True}},
            {"$unset": {"user_id": ""}},
        )
        db["counters"].delete_one({"_id": "user_id"})
        monthly_scores_collection.create_index(
            [
                ("profile_token_hash", ASCENDING),
                ("year", ASCENDING),
                ("month", ASCENDING),
            ]
        )
        monthly_scores_collection.create_index(
            [
                ("year", ASCENDING),
                ("month", ASCENDING),
                ("monthScore", DESCENDING),
                ("profile_token_hash", ASCENDING),
            ]
        )
        _user_storage_initialized = True


def _migrate_monthly_score_owners() -> None:
    user_hashes: dict[object, str | None] = {}
    for user in users_collection.find({}):
        profile_token_hash = user.get("profile_token_hash")
        user_hashes[user["_id"]] = profile_token_hash
        if "user_id" in user:
            user_hashes[user["user_id"]] = profile_token_hash

    for index in monthly_scores_collection.list_indexes():
        if "userId" in index.get("key", {}):
            monthly_scores_collection.drop_index(index["name"])

    for score in monthly_scores_collection.find({"userId": {"$exists": True}}):
        profile_token_hash = (
            score.get("profile_token_hash")
            or user_hashes.get(score.get("userId"))
        )
        update_fields = (
            {"profile_token_hash": profile_token_hash}
            if profile_token_hash
            else {"legacy_unassigned": True}
        )
        monthly_scores_collection.update_one(
            {"_id": score["_id"]},
            {
                "$set": update_fields,
                "$unset": {"userId": ""},
            },
        )


def get_database():
    return db
