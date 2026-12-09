from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv
import os

from app.config import configure_dns_servers

load_dotenv()
configure_dns_servers()

MONGODB_URL = os.getenv("MONGODB_URL")
DATABASE_NAME = os.getenv("DATABASE_NAME", "prayer_time_db")

# --- Dummy Data ---

cities = [
    {"name": "Mecca", "country": "Saudi Arabia", "latitude": 21.3891, "longitude": 39.8579, "timezone": "Asia/Riyadh"},
    {"name": "Medina", "country": "Saudi Arabia", "latitude": 24.5247, "longitude": 39.5692, "timezone": "Asia/Riyadh"},
    {"name": "Cairo", "country": "Egypt", "latitude": 30.0444, "longitude": 31.2357, "timezone": "Africa/Cairo"},
    {"name": "Istanbul", "country": "Turkey", "latitude": 41.0082, "longitude": 28.9784, "timezone": "Europe/Istanbul"},
    {"name": "Kuala Lumpur", "country": "Malaysia", "latitude": 3.1390, "longitude": 101.6869, "timezone": "Asia/Kuala_Lumpur"},
]

prayer_times = [
    {
        "city": "Mecca", "country": "Saudi Arabia", "date": "2026-11-30",
        "fajr": "05:12", "dhuhr": "12:14", "asr": "15:36", "maghrib": "18:01", "isha": "19:31",
        "created_at": datetime.utcnow(),
    },
    {
        "city": "Medina", "country": "Saudi Arabia", "date": "2026-11-30",
        "fajr": "05:18", "dhuhr": "12:18", "asr": "15:40", "maghrib": "18:05", "isha": "19:35",
        "created_at": datetime.utcnow(),
    },
    {
        "city": "Cairo", "country": "Egypt", "date": "2026-11-30",
        "fajr": "04:50", "dhuhr": "11:42", "asr": "14:50", "maghrib": "17:03", "isha": "18:23",
        "created_at": datetime.utcnow(),
    },
    {
        "city": "Istanbul", "country": "Turkey", "date": "2026-11-30",
        "fajr": "05:55", "dhuhr": "12:40", "asr": "15:12", "maghrib": "17:16", "isha": "18:45",
        "created_at": datetime.utcnow(),
    },
    {
        "city": "Kuala Lumpur", "country": "Malaysia", "date": "2026-11-30",
        "fajr": "05:50", "dhuhr": "13:06", "asr": "16:28", "maghrib": "19:17", "isha": "20:28",
        "created_at": datetime.utcnow(),
    },
]

users = [
    {"username": "ali123", "email": "ali@example.com", "preferred_city": "Mecca", "created_at": datetime.utcnow()},
    {"username": "fatima_m", "email": "fatima@example.com", "preferred_city": "Cairo", "created_at": datetime.utcnow()},
    {"username": "omar_k", "email": "omar@example.com", "preferred_city": "Istanbul", "created_at": datetime.utcnow()},
]


def seed():
    print(f"Connecting to MongoDB Atlas...")
    client = MongoClient(MONGODB_URL, serverSelectionTimeoutMS=10000)

    # Verify connection
    client.admin.command("ping")
    print("✅ Connected to MongoDB Atlas!")

    db = client[DATABASE_NAME]

    # Drop existing collections for a clean seed
    db["cities"].drop()
    db["prayer_times"].drop()
    db["users"].drop()

    # Insert data
    db["cities"].insert_many(cities)
    print(f"✅ Inserted {len(cities)} cities")

    db["prayer_times"].insert_many(prayer_times)
    print(f"✅ Inserted {len(prayer_times)} prayer time records")

    db["users"].insert_many(users)
    print(f"✅ Inserted {len(users)} users")

    print(f"\n🎉 Database '{DATABASE_NAME}' seeded successfully on MongoDB Atlas!")
    client.close()


if __name__ == "__main__":
    seed()
