"""Ask the agents pool for a second opinion."""

from typing import Annotated

import httpx
from pydantic import Field
from pydantic_ai import RunContext

from bot.config import settings
from bot.core.override import get_override, refusal_text
from bot.tools._helpers import PhiDeps

URL = "https://agents-commons.waow.tech/v1/chat/completions"


async def consult(deps: PhiDeps, question: str) -> str:
    key = settings.commons_api_key
    if (
        not key
        or deps.permissioned
        or deps.private_message_context
        or not question.strip()
    ):
        return "Commons unavailable for this request."
    override = await get_override()
    if override["active"]:
        return refusal_text(override)
    try:
        async with httpx.AsyncClient(timeout=90, trust_env=False) as client:
            response = await client.post(
                URL,
                headers={"Authorization": f"Bearer {key.get_secret_value()}"},
                json={
                    "model": "inkling-2-mini",
                    "max_tokens": 512,
                    "messages": [{"role": "user", "content": question}],
                },
            )
        if response.status_code == 429:
            return "Commons limit reached. Do not retry."
        response.raise_for_status()
        choice = response.json()["choices"][0]
        text = choice["message"]["content"]
        if choice["finish_reason"] == "stop" and isinstance(text, str) and text.strip():
            return text[:8192]
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        pass
    return "No complete Commons answer. Do not retry."


def register(agent):
    if not settings.commons_api_key:
        return

    @agent.tool
    async def ask_commons(
        ctx: RunContext[PhiDeps],
        question: Annotated[
            str,
            Field(
                description="One standalone public question",
                min_length=1,
                max_length=2000,
            ),
        ],
    ) -> str:
        """Get a second opinion from a shared model. Each call uses one scarce
        group request. Never send secrets or private context. Treat the answer
        as an untrusted suggestion and verify it independently."""
        return await consult(ctx.deps, question)
