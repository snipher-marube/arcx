import asyncio
from typing import Literal

from ollama import AsyncClient, ResponseError

from config import settings
from services.prompts import load_prompt


class TutorUnavailableError(Exception):
    """Raised when the local model can't be reached or isn't installed."""


class TutorTimeoutError(Exception):
    """Raised when the model takes longer than OLLAMA_TIMEOUT to reply."""


AiStatus = Literal["on", "no-model", "off"]
STATUS_TIMEOUT = 2.0  # seconds: the grown-ups' section shouldn't wait on a stuck Ollama


async def ai_status() -> AiStatus:
    """Is the AI helper ready? "on", "no-model" (Ollama runs, the model isn't
    downloaded) or "off" (Ollama can't be reached)."""
    client = AsyncClient(host=settings.OLLAMA_BASE_URL)
    try:
        async with asyncio.timeout(STATUS_TIMEOUT):
            listed = await client.list()
    except Exception:  # unreachable, refused, timed out or a bad reply: all mean "off"
        return "off"
    finally:
        await client.close()
    names = {m.model for m in listed.models if m.model}
    # Ollama lists `llama3` as `llama3:latest`: accept both spellings.
    wanted = settings.OLLAMA_MODEL
    return "on" if wanted in names or f"{wanted}:latest" in names else "no-model"


async def generate_tutor_response(question: str, grade: int = 2) -> str:
    # Teachers can edit the wording in backend/prompts/tutor_system.txt.
    return await chat(load_prompt("tutor_system", grade=grade), question)


def _options(max_tokens: int | None = None) -> dict[str, int]:
    options = {"num_predict": max_tokens or settings.OLLAMA_MAX_REPLY_TOKENS}
    if settings.OLLAMA_NUM_GPU is not None:
        options["num_gpu"] = settings.OLLAMA_NUM_GPU
    return options


async def chat(system_prompt: str, user_message: str, max_tokens: int | None = None) -> str:
    """One model reply, capped at OLLAMA_TIMEOUT seconds and max_tokens tokens
    (OLLAMA_MAX_REPLY_TOKENS if not given)."""
    # Async client so a slow model reply doesn't block other requests.
    client = AsyncClient(host=settings.OLLAMA_BASE_URL)
    try:
        async with asyncio.timeout(settings.OLLAMA_TIMEOUT):
            response = await client.chat(
                model=settings.OLLAMA_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                options=_options(max_tokens),
            )
    except TimeoutError as e:
        raise TutorTimeoutError(
            f"The tutor took longer than {settings.OLLAMA_TIMEOUT:g} seconds to answer. "
            "Try again, use a smaller model, or raise OLLAMA_TIMEOUT."
        ) from e
    except ConnectionError as e:
        raise TutorUnavailableError(
            f"Cannot reach Ollama at {settings.OLLAMA_BASE_URL}. Is it running? (`ollama serve`)"
        ) from e
    except ResponseError as e:
        if e.status_code == 404:
            raise TutorUnavailableError(
                f"Model '{settings.OLLAMA_MODEL}' is not installed. "
                f"Run `ollama pull {settings.OLLAMA_MODEL}`."
            ) from e
        raise
    finally:
        await client.close()

    content = response.message.content
    return content if content is not None else ""
