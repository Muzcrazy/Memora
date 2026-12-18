from __future__ import annotations

import json
from typing import List, Optional, Tuple

import httpx
from pydantic import BaseModel, Field

from app.config import settings


class StructuredAIInsight(BaseModel):
    summary: str = Field(default="")
    inferred_intention: str = Field(default="")
    categories: List[str] = Field(default_factory=list)
    technologies: List[str] = Field(default_factory=list)
    suggested_tags: List[str] = Field(default_factory=list)
    suggested_actions: List[str] = Field(default_factory=list)


async def check_ollama_status() -> Tuple[bool, List[str]]:
    """Check if local Ollama is reachable and return available model names."""
    url = f"{settings.ollama_base_url.rstrip('/')}/api/tags"
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(url)
            if resp.status_code != 200:
                return False, []
            data = resp.json()
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return True, models
    except Exception:
        return False, []


def resolve_chat_model(available_models: List[str]) -> Optional[str]:
    if not available_models:
        return None
    if settings.ollama_model in available_models:
        return settings.ollama_model
    # Prefer Qwen instruct models if configured model is not present
    for name in available_models:
        low = name.lower()
        if "qwen" in low and "embed" not in low:
            return name
    for name in available_models:
        if "embed" not in name.lower():
            return name
    return available_models[0]


def resolve_embed_model(available_models: List[str]) -> Optional[str]:
    if not available_models:
        return None
    if settings.ollama_embed_model in available_models:
        return settings.ollama_embed_model
    for name in available_models:
        if "embed" in name.lower():
            return name
    # Fallback to smallest/first available model if dedicated embed model not pulled
    return available_models[-1]


async def generate_embedding(text: str) -> Optional[List[float]]:
    """Generate a dense embedding vector using local Ollama /api/embed."""
    clean = (text or "").strip()
    if not clean:
        return None
    online, models = await check_ollama_status()
    if not online:
        return None
    model = resolve_embed_model(models)
    if not model:
        return None

    embed_url = f"{settings.ollama_base_url.rstrip('/')}/api/embed"
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                embed_url,
                json={"model": model, "input": clean[:6000]},
            )
            if resp.status_code == 200:
                data = resp.json()
                embeddings = data.get("embeddings")
                if isinstance(embeddings, list) and embeddings and isinstance(embeddings[0], list):
                    return [float(x) for x in embeddings[0]]
                single = data.get("embedding")
                if isinstance(single, list) and single:
                    return [float(x) for x in single]
    except Exception:
        return None
    return None


async def generate_resource_insights(
    *,
    url: str,
    platform: str,
    title: str,
    user_note: str,
    description: str,
    main_text: str,
) -> Tuple[Optional[StructuredAIInsight], Optional[str], Optional[str]]:
    """
    Call local Ollama to produce structured JSON insights.
    Returns (insight, model_used, error_message).
    """
    online, models = await check_ollama_status()
    if not online:
        return None, None, "Ollama is offline. Start Ollama locally to generate AI insights."

    model = resolve_chat_model(models)
    if not model:
        return None, None, "No local Ollama models found. Pull a Qwen model (e.g. `ollama pull qwen2.5:7b-instruct`)."

    context_text = (main_text or "")[:4500]
    prompt = f"""You are Memora, a local-first personal knowledge assistant.
Analyze the saved web resource below and return ONLY valid JSON matching this exact schema:
{{
  "summary": "2-3 concise sentences summarizing what this resource is about based strictly on the provided content.",
  "inferred_intention": "1 sentence explaining why the user likely saved this resource, using their personal note if provided.",
  "categories": ["1-2 short category slugs like developer-tool, ai-agents, ui-inspiration, tutorial, documentation, code-repository"],
  "technologies": ["up to 6 specific technologies, frameworks, or languages mentioned"],
  "suggested_tags": ["up to 6 lowercase hyphenated tags"],
  "suggested_actions": ["up to 3 short actionable next steps if applicable, e.g. 'Clone repo and test locally'"]
}}

Resource URL: {url}
Platform: {platform}
Title: {title}
User's Personal Note: {user_note or "(none provided)"}
Meta Description: {description or "(none)"}
Extracted Content:
{context_text or "(no body text extracted)"}
"""

    chat_url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You output strict JSON only, with no markdown fences or commentary."},
            {"role": "user", "content": prompt},
        ],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.2},
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(chat_url, json=payload)
            if resp.status_code != 200:
                return None, model, f"Ollama returned HTTP {resp.status_code}: {resp.text[:200]}"
            data = resp.json()
            raw_content = ((data.get("message") or {}).get("content") or "").strip()
            if not raw_content:
                return None, model, "Ollama returned an empty response."
            parsed_json = json.loads(raw_content)
            insight = StructuredAIInsight.model_validate(parsed_json)
            return insight, model, None
    except Exception as exc:
        return None, model, f"Ollama insight generation failed: {exc}"


async def generate_chat_answer(
    *,
    query: str,
    retrieved_context: str,
    history: List[dict],
) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Synthesize a grounded answer from retrieved database records using local Ollama.
    Returns (answer_text, model_used, error_message).
    """
    online, models = await check_ollama_status()
    if not online:
        return None, None, "Ollama is offline."

    model = resolve_chat_model(models)
    if not model:
        return None, None, "No Ollama models available."

    system_msg = (
        "You are Memora Memory AI. Answer the user's question ONLY using the SAVED RESOURCES provided below. "
        "Never invent or hallucinate resources, URLs, or facts not present in the saved records. "
        "Cite matching resources by their exact Title and explain why they match (e.g., user note, summary, or platform). "
        "If no saved resources match the question, state clearly that nothing matching was found in the vault."
    )

    messages = [{"role": "system", "content": system_msg}]
    for msg in history[-6:]:
        if msg.get("role") in {"user", "assistant"} and msg.get("content"):
            messages.append({"role": msg["role"], "content": msg["content"]})

    messages.append(
        {
            "role": "user",
            "content": f"User question: {query}\n\nSAVED RESOURCES FROM VAULT:\n{retrieved_context}",
        }
    )

    chat_url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                chat_url,
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "options": {"temperature": 0.2},
                },
            )
            if resp.status_code != 200:
                return None, model, f"Ollama HTTP {resp.status_code}"
            data = resp.json()
            content = ((data.get("message") or {}).get("content") or "").strip()
            return content or None, model, None
    except Exception as exc:
        return None, model, str(exc)
