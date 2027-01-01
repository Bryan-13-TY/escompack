"""
Módulo para la conexión asíncrona a MongoDB mediante PyMongo Async.
"""

from pymongo import AsyncMongoClient

from app.core.config import get_app_settings

client = AsyncMongoClient(get_app_settings().mongo_url)
database = client["escompack"]
capture_collection = database["captures"]
settings_collection = database["settings"]
