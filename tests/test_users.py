import hashlib
import unittest

from fastapi import HTTPException

from app import database
from app.routers import monthly_scores, users
from app.schemas import (
    MonthlyLeaderboardResponse,
    MonthlyScoreCreate,
    MonthlyScoreUpdate,
    UserCreate,
    UserProfileUpdate,
)


def matches_query(document, query):
    for key, expected in query.items():
        value = document.get(key)
        if isinstance(expected, dict):
            if "$exists" in expected and (key in document) != expected["$exists"]:
                return False
            if "$in" in expected and value not in expected["$in"]:
                return False
            if "$gt" in expected and (value is None or value <= expected["$gt"]):
                return False
            if "$lt" in expected and (value is None or value >= expected["$lt"]):
                return False
        elif value != expected:
            return False
    return True


class FakeUsersCollection:
    def __init__(self):
        self.documents = []
        self.next_id = 1

    def insert_one(self, document):
        saved = dict(document)
        saved["_id"] = self.next_id
        self.next_id += 1
        self.documents.append(saved)
        return type("InsertResult", (), {"inserted_id": saved["_id"]})()

    def find_one(self, query):
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                return dict(document)
        return None

    def find(self, query):
        return [
            dict(document)
            for document in self.documents
            if matches_query(document, query)
        ]

    def update_one(self, query, update):
        document = self.find_one(query)
        if document is not None:
            stored = next(item for item in self.documents if item["_id"] == document["_id"])
            stored.update(update["$set"])

    def delete_one(self, query):
        document = self.find_one(query)
        if document is not None:
            self.documents.remove(document)


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents

    def sort(self, fields):
        for field, direction in reversed(fields):
            self.documents.sort(key=lambda document: document[field], reverse=direction < 0)
        return self

    def limit(self, count):
        self.documents = self.documents[:count]
        return self

    def __iter__(self):
        return iter(self.documents)


class FakeMonthlyScoresCollection:
    def __init__(self):
        self.documents = []
        self.next_id = 1

    def insert_one(self, document):
        saved = dict(document)
        saved["_id"] = self.next_id
        self.next_id += 1
        self.documents.append(saved)

    def find(self, query):
        documents = [
            dict(document)
            for document in self.documents
            if matches_query(document, query)
        ]
        return FakeCursor(documents)

    def find_one(self, query):
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                return dict(document)
        return None

    def count_documents(self, query):
        return sum(matches_query(document, query) for document in self.documents)

    def update_one(self, query, update, upsert=False):
        document = self.find_one(query)
        if document is None and upsert:
            document = dict(query)
            document.update(update.get("$setOnInsert", {}))
            document["_id"] = self.next_id
            self.next_id += 1
            self.documents.append(document)
        if document is not None:
            stored = next(item for item in self.documents if item["_id"] == document["_id"])
            stored.update(update.get("$set", {}))


class FakeIndexCollection:
    def __init__(self, indexes, documents):
        self.indexes = indexes
        self.documents = documents
        self.dropped_indexes = []
        self.created_indexes = []

    def list_indexes(self):
        return iter(self.indexes)

    def drop_index(self, name):
        self.dropped_indexes.append(name)
        self.indexes = [index for index in self.indexes if index["name"] != name]

    def create_index(self, keys, **options):
        self.created_indexes.append((keys, options))

    def find(self, query):
        return iter([dict(document) for document in self.documents])

    def update_many(self, query, update):
        for document in self.documents:
            if "user_id" in document:
                document.pop("user_id")

    def update_one(self, query, update):
        for document in self.documents:
            if all(document.get(key) == value for key, value in query.items()):
                document.update(update.get("$set", {}))
                for key in update.get("$unset", {}):
                    document.pop(key, None)


class FakeCountersCollection:
    def __init__(self):
        self.deleted = []

    def delete_one(self, query):
        self.deleted.append(query)


class FakeDatabase:
    def __init__(self):
        self.counters = FakeCountersCollection()

    def __getitem__(self, collection_name):
        return self.counters


class UserProfileAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.original_users = database.users_collection
        self.original_scores = database.monthly_scores_collection
        self.original_initialize = database.initialize_user_storage
        database.users_collection = FakeUsersCollection()
        database.monthly_scores_collection = FakeMonthlyScoresCollection()
        database.initialize_user_storage = lambda: None

    def tearDown(self):
        database.users_collection = self.original_users
        database.monthly_scores_collection = self.original_scores
        database.initialize_user_storage = self.original_initialize

    def register(self, email="sample@example.com", username="sample", country="Test", country_code=""):
        return users.register_user(
            UserCreate(
                username=username,
                email=email,
                country=country,
                countryCode=country_code,
                name="Sample User",
            )
        )

    def test_profile_token_is_required_and_only_its_hash_is_stored(self):
        registered_user = self.register()
        token = registered_user["profile_token"]
        stored_user = database.users_collection.documents[0]

        self.assertNotIn("user_id", registered_user)
        self.assertNotIn("_id", registered_user)
        self.assertNotIn("user_id", stored_user)
        self.assertNotEqual(stored_user["profile_token_hash"], token)
        self.assertEqual(
            stored_user["profile_token_hash"],
            hashlib.sha256(token.encode("utf-8")).hexdigest(),
        )
        self.assertNotIn("profile_token_hash", registered_user)

        with self.assertRaises(HTTPException) as missing_token:
            users.get_user(None)
        self.assertEqual(missing_token.exception.status_code, 401)

        with self.assertRaises(HTTPException) as invalid_token:
            users.get_user("Bearer invalid-token")
        self.assertEqual(invalid_token.exception.status_code, 401)

        profile = users.get_user(f"Bearer {token}")
        self.assertEqual(profile["name"], "Sample User")
        self.assertEqual(profile["countryCode"], "")
        self.assertNotIn("_id", profile)
        self.assertNotIn("profile_token_hash", profile)

        with self.assertRaises(HTTPException) as unauthorized_update:
            users.update_user(
                UserProfileUpdate(name="Updated Name", email="updated@example.com"),
                None,
            )
        self.assertEqual(unauthorized_update.exception.status_code, 401)

        update = users.update_user(
            UserProfileUpdate(name="Updated Name", email="updated@example.com"),
            f"Bearer {token}",
        )
        self.assertEqual(update["name"], "Updated Name")
        self.assertEqual(update["email"], "updated@example.com")

    def test_registration_allows_duplicate_username_and_email(self):
        first = self.register()
        second = self.register()

        self.assertEqual(first["email"], second["email"])
        self.assertEqual(first["username"], second["username"])
        self.assertEqual(len(database.users_collection.documents), 2)

    def test_monthly_scores_are_scoped_by_the_authenticated_token_hash(self):
        first = self.register()
        second = self.register(email="other@example.com", username="other")

        created = monthly_scores.create_monthly_score(
            MonthlyScoreCreate(year=2026, month=12, monthScore=4),
            f"Bearer {first['profile_token']}",
        )
        self.assertEqual(
            users.get_user(f"Bearer {first['profile_token']}")["score"],
            4,
        )
        monthly_scores.create_monthly_score(
            MonthlyScoreCreate(year=2026, month=11, monthScore=3),
            f"Bearer {first['profile_token']}",
        )
        first_scores = monthly_scores.get_user_monthly_scores(
            f"Bearer {first['profile_token']}",
        )
        updated = monthly_scores.update_monthly_score(
            MonthlyScoreUpdate(monthScore=7),
            2026,
            12,
            f"Bearer {first['profile_token']}",
        )
        second_scores = monthly_scores.get_user_monthly_scores(
            f"Bearer {second['profile_token']}",
        )

        self.assertEqual(created["monthScore"], 4)
        self.assertNotIn("userId", created)
        self.assertNotIn("profile_token_hash", created)
        self.assertEqual(len(first_scores), 2)
        self.assertEqual(updated["monthScore"], 7)
        self.assertEqual(
            users.get_user(f"Bearer {first['profile_token']}")["score"],
            10,
        )
        self.assertEqual(
            users.get_user(f"Bearer {second['profile_token']}")["score"],
            0,
        )
        self.assertEqual(second_scores, [])

    def test_monthly_leaderboard_shows_top_25_and_current_users_rank(self):
        accounts = []
        for index in range(30):
            account = self.register(
                email=f"member{index}@example.com",
                username=f"member{index}",
                country="United States" if index == 0 else "United Kingdom",
                country_code="" if index == 0 else "GB",
            )
            accounts.append(account)
            monthly_scores.create_monthly_score(
                MonthlyScoreCreate(year=2026, month=12, monthScore=30 - index),
                f"Bearer {account['profile_token']}",
            )

        unscored_account = self.register(
            email="unscored@example.com",
            username="unscored",
        )
        leaderboard = monthly_scores.get_monthly_leaderboard(
            2026,
            12,
            f"Bearer {accounts[0]['profile_token']}",
        )
        outside_user_leaderboard = monthly_scores.get_monthly_leaderboard(
            2026,
            12,
            f"Bearer {accounts[29]['profile_token']}",
        )
        unscored_leaderboard = monthly_scores.get_monthly_leaderboard(
            2026,
            12,
            f"Bearer {unscored_account['profile_token']}",
        )

        self.assertEqual(len(leaderboard["top25"]), 25)
        self.assertEqual(leaderboard["top25"][0]["rank"], 1)
        self.assertEqual(leaderboard["top25"][0]["monthScore"], 30)
        self.assertEqual(leaderboard["top25"][0]["countryCode"], "US")
        self.assertTrue(leaderboard["top25"][0]["isCurrentUser"])
        self.assertEqual(leaderboard["top25"][1]["countryCode"], "GB")
        self.assertEqual(leaderboard["currentUser"]["countryCode"], "US")
        self.assertEqual(outside_user_leaderboard["currentUser"]["rank"], 30)
        self.assertEqual(outside_user_leaderboard["currentUser"]["monthScore"], 1)
        self.assertFalse(any(
            entry["isCurrentUser"]
            for entry in outside_user_leaderboard["top25"]
        ))
        self.assertIsNone(unscored_leaderboard["currentUser"])
        self.assertFalse(any(
            entry["isCurrentUser"]
            for entry in unscored_leaderboard["top25"]
        ))
        response = MonthlyLeaderboardResponse.model_validate(unscored_leaderboard)
        self.assertIsNone(response.currentUser)


class UserIndexMigrationTests(unittest.TestCase):
    def test_initialization_migrates_ownership_to_token_hashes(self):
        original_users = database.users_collection
        original_scores = database.monthly_scores_collection
        original_db = database.db
        original_initialized = database._user_storage_initialized
        users_collection = FakeIndexCollection(
            [
                {"name": "_id_", "key": {"_id": 1}, "unique": True},
                {"name": "email_1", "key": {"email": 1}, "unique": True},
                {"name": "user_id_1", "key": {"user_id": 1}, "unique": True},
            ],
            [
                {"_id": "user-with-token", "user_id": 123, "profile_token_hash": "hash-123"},
                {"_id": "legacy-user", "user_id": 124},
            ],
        )
        scores_collection = FakeIndexCollection(
            [
                {"name": "_id_", "key": {"_id": 1}, "unique": True},
                {
                    "name": "userId_1_year_1_month_1",
                    "key": {"userId": 1, "year": 1, "month": 1},
                    "unique": True,
                },
            ],
            [
                {"_id": "score-1", "userId": "user-with-token", "year": 2026, "month": 12},
                {"_id": "score-2", "userId": 124, "year": 2026, "month": 12},
            ],
        )
        fake_db = FakeDatabase()
        database.users_collection = users_collection
        database.monthly_scores_collection = scores_collection
        database.db = fake_db
        database._user_storage_initialized = False

        try:
            database.initialize_user_storage()
        finally:
            database.users_collection = original_users
            database.monthly_scores_collection = original_scores
            database.db = original_db
            database._user_storage_initialized = original_initialized

        self.assertEqual(users_collection.dropped_indexes, ["email_1", "user_id_1"])
        self.assertEqual(scores_collection.dropped_indexes, ["userId_1_year_1_month_1"])
        self.assertNotIn("user_id", users_collection.documents[0])
        self.assertNotIn("user_id", users_collection.documents[1])
        self.assertEqual(scores_collection.documents[0]["profile_token_hash"], "hash-123")
        self.assertTrue(scores_collection.documents[1]["legacy_unassigned"])
        self.assertTrue(all("userId" not in score for score in scores_collection.documents))
        self.assertEqual(fake_db.counters.deleted, [{"_id": "user_id"}])


if __name__ == "__main__":
    unittest.main()
