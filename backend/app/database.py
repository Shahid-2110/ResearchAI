from datetime import datetime, timezone
from functools import lru_cache
from uuid import uuid4
from pymongo import MongoClient, ASCENDING
from .config import MONGO_URI, MONGO_DB

@lru_cache(maxsize=1)
def client():
    return MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000, connectTimeoutMS=5000, tz_aware=True)

def db():
    return client()[MONGO_DB]

def initialize(database):
    database.users.create_index("email", unique=True)
    database.sessions.create_index("expires_at", expireAfterSeconds=0)
    database.papers.create_index([("owner", ASCENDING), ("created_at", -1)])

def save(database, owner, data):
    record = {**data, "id": str(uuid4()), "owner": owner, "created_at": datetime.now(timezone.utc).isoformat()}
    database.papers.insert_one(record)
    return public(record)

def public(record):
    return {k:v for k,v in record.items() if k not in ("_id", "owner")}

def library(database, owner):
    return [public(row) for row in database.papers.find({"owner":owner}).sort("created_at",-1)]

def delete(database, owner, id):
    return database.papers.delete_one({"owner":owner,"id":id}).deleted_count > 0
