import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

# Explicitly load .env from project root
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

model_name = os.getenv("OPENAI_MODEL")

if not model_name:
    raise ValueError(
        "OPENAI_MODEL not found. Check your .env file."
    )

llm = ChatOpenAI(
    model=model_name,
    timeout=30,
    max_retries=2,
)

response = llm.invoke(
    "In one sentence, explain what a telecom fault resolution agent does."
)

print("Model:", model_name)
print("Response:", response.content)