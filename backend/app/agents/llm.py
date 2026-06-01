from langchain_openai import ChatOpenAI

from app.core.config import get_settings


def get_chat_model() -> ChatOpenAI | None:
    settings = get_settings()
    if not settings.kilo_api_key or settings.kilo_api_key.startswith("your_"):
        return None
    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.kilo_api_key,
        base_url=settings.llm_base_url,
        temperature=settings.llm_temperature,
    )
