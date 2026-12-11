import os
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure

load_dotenv()

def get_database():
    """
    Establishes a connection to MongoDB Atlas using MONGO_URI from .env
    and returns the target database object.
    """
    mongo_uri = os.getenv("MONGO_URI")
    db_name = os.getenv("MONGO_DB_NAME", "sentinel_db")

    if not mongo_uri or "<username>" in mongo_uri:
        raise ValueError(
            "Invalid MONGO_URI! Please copy .env.example to .env and set your real MongoDB Atlas URI."
        )

    client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)

    try:
        # Ping the server to verify connection and credentials
        client.admin.command("ping")
        print(f"✅ Successfully connected to MongoDB Atlas! Using database: '{db_name}'")
    except ConnectionFailure as e:
        raise ConnectionFailure(f"❌ Could not connect to MongoDB Atlas: {e}")

    return client[db_name]


if __name__ == "__main__":
    db = get_database()
    print("Collections currently in DB:", db.list_collection_names())
