import os
from dotenv import load_dotenv
load_dotenv("../../.env")

from crewai.memory.storage.rag_storage import RAGStorage

try:
    storage = RAGStorage(type="short_term", allow_reset=False, embedder_config=None, crew=None)
    storage.save("test memory", {"test": "metadata"})
    print("Memory save successful!")
except Exception as e:
    print(f"Memory save failed: {e}")
