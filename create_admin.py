
from pymongo import MongoClient
from flask_bcrypt import Bcrypt
from getpass import getpass
from dotenv import load_dotenv
import os

load_dotenv()

client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
db = client["crm_database"]
users_collection = db["users"]

bcrypt = Bcrypt()

username = input("Enter Admin username: ").strip()
password = getpass("Enter Admin password: ")

if not username or len(password) < 8:
    print("Username is required and password must be at least 8 characters.")
else:
    if users_collection.find_one({"username": username}):
        print("This username already exists.")
    else:
        hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

        users_collection.insert_one({
            "username": username,
            "password": hashed_password,
            "role": "Admin"
        })

        print("Admin account created successfully!")

client.close()
