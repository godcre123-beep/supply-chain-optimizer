"""LLM client resolver with deterministic mock-LLM fallback."""

from __future__ import annotations

import logging
from typing import Optional

from .config import Settings

logger = logging.getLogger(__name__)


def get_chat_model(settings: Settings, mode: str):
    """Instantiate LangChain chat model for OpenAI or Gemini, or return None in mock mode."""
    if mode == "openai" and settings.openai_api_key:
        try:
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                api_key=settings.openai_api_key,
                model=settings.openai_model,
                temperature=0.1,
                timeout=20,
            )
        except Exception as exc:
            logger.warning("Failed to initialize OpenAI client, falling back to mock: %s", exc)
            return None

    if mode == "gemini" and settings.google_api_key:
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(
                google_api_key=settings.google_api_key,
                model=settings.gemini_model,
                temperature=0.1,
                timeout=20,
            )
        except Exception as exc:
            logger.warning("Failed to initialize Gemini client, falling back to mock: %s", exc)
            return None

    return None


def invoke_agent_summary(
    llm,
    system_prompt: str,
    user_prompt: str,
    fallback_summary: str,
    tools: Optional[list] = None,
) -> tuple[str, bool]:
    """
    Invoke LLM with optional tool binding for agent reasoning.
    Returns (summary_text, used_live_llm). Always falls back cleanly to deterministic mock text.
    """
    if llm is None:
        return fallback_summary, False

    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        bound_llm = llm.bind_tools(tools) if tools else llm
        response = bound_llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
        )
        content = getattr(response, "content", "")
        if isinstance(content, list):
            content = " ".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            ).strip()
        text = str(content).strip()
        if text:
            return text, True
        return fallback_summary, False
    except Exception as exc:
        logger.warning("Live LLM invocation failed, using deterministic fallback: %s", exc)
        return fallback_summary, False
