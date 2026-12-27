
import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")
model_name = os.getenv("OPENAI_MODEL", "gpt-5.6-sol")

if not api_key:
    raise ValueError("OPENAI_API_KEY is missing from .env")

llm = ChatOpenAI(
    model=model_name,
    timeout=30,
    max_retries=2,
)

response = llm.invoke(
    "Reply with exactly: OpenAI connection successful."
)

print("Model:", model_name)
print("Response:", response.content)
