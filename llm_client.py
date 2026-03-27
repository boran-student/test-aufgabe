"""LLM clients: OpenAI (preferred) or Anthropic."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parent


def _load_all_secrets() -> None:
    """Load .env, then optional key-only files (workaround when .env does not save from the IDE)."""
    load_dotenv(_ROOT / ".env", override=True)
    if not os.getenv("OPENAI_API_KEY", "").strip():
        for name in (".openai_api_key", "openai_api_key.txt"):
            p = _ROOT / name
            if p.is_file():
                txt = p.read_text(encoding="utf-8").strip()
                if txt and not txt.startswith("#"):
                    os.environ["OPENAI_API_KEY"] = txt
                    break
    if not os.getenv("ANTHROPIC_API_KEY", "").strip():
        for name in (".anthropic_api_key", "anthropic_api_key.txt"):
            p = _ROOT / name
            if p.is_file():
                txt = p.read_text(encoding="utf-8").strip()
                if txt and not txt.startswith("#"):
                    os.environ["ANTHROPIC_API_KEY"] = txt
                    break


_load_all_secrets()

Provider = Literal["openai", "anthropic"]


def _has_openai() -> bool:
    return bool(os.getenv("OPENAI_API_KEY", "").strip())


def _has_anthropic() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY", "").strip())


def _env_file_hint() -> str:
    path = Path(__file__).resolve().parent / ".env"
    if not path.is_file():
        return f" Create '{path}' (copy from .env.example) or export the variable in your shell."
    if path.stat().st_size == 0:
        return (
            f" '{path}' is empty on disk — paste your key, then save the file (e.g. Cmd+S). "
            "Unsaved editor buffers are not read by Python."
        )
    alt = _ROOT / ".openai_api_key"
    return (
        f" Put your key in '{path}' as OPENAI_API_KEY=sk-... (save the file), "
        f"or create '{alt}' containing only the key on one line (some IDEs do not save .env to disk). "
        "Or run: export OPENAI_API_KEY='sk-...' && python main.py ..."
    )


def select_provider() -> Provider:
    """Prefer OpenAI when both keys are set."""
    if _has_openai():
        return "openai"
    if _has_anthropic():
        return "anthropic"
    raise RuntimeError(
        "No LLM API key found."
        + _env_file_hint()
    )


def load_system_prompt(prompt_path: Path) -> str:
    if not prompt_path.is_file():
        raise FileNotFoundError(f"Prompt file missing: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8").strip()


def complete_extraction(system_prompt: str, invoice_text: str) -> str:
    """Send invoice text to the configured LLM; return raw assistant content."""
    provider = select_provider()
    if provider == "openai":
        return _openai_complete(system_prompt, invoice_text)
    return _anthropic_complete(system_prompt, invoice_text)


def _openai_complete(system_prompt: str, invoice_text: str) -> str:
    from openai import OpenAI

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    user = (
        "Below is the extracted text of one invoice PDF. "
        "Apply the rules and respond with JSON only.\n\n---\n\n"
        + invoice_text
    )
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    content = resp.choices[0].message.content
    if not content:
        raise RuntimeError("OpenAI returned empty content.")
    return content


def _anthropic_complete(system_prompt: str, invoice_text: str) -> str:
    from anthropic import Anthropic

    model = (
        os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-latest").strip()
        or "claude-3-5-sonnet-latest"
    )
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    user = (
        "Below is the extracted text of one invoice PDF. "
        "Apply the rules and respond with JSON only (no markdown).\n\n---\n\n"
        + invoice_text
    )
    msg = client.messages.create(
        model=model,
        max_tokens=4096,
        temperature=0,
        system=system_prompt,
        messages=[{"role": "user", "content": user}],
    )
    parts = []
    for block in msg.content:
        if hasattr(block, "text"):
            parts.append(block.text)
    text = "".join(parts).strip()
    if not text:
        raise RuntimeError("Anthropic returned empty content.")
    return text
