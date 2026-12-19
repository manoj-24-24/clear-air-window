"""Optional AI helper for Sardi Sathi.

The deterministic rules in ``rules.py`` own all safety classifications.
This module only explains those results. It never changes them.

By default the AI is OFF. The app uses a deterministic fallback explanation.
To enable Amazon Bedrock, set ``BEDROCK_ENABLED=true`` and provide AWS
credentials plus (optionally) ``BEDROCK_MODEL_ID`` and ``AWS_REGION``.
No AWS call is made unless that flag is on.
"""

from __future__ import annotations

import os
from typing import Any

from .models import AdviceResponse


# --------------------------------------------------------------------------- #
# Safety rules for the model (used only when Bedrock is enabled)
# --------------------------------------------------------------------------- #

SAFETY_SYSTEM_PROMPT = """You are Muffy, a friendly red-panda guide for Sardi Sathi,
a winter comfort and air-quality app for families in India.

You explain the app's already-calculated advice. You never change the advice
levels, AQI values, temperatures, or safety classifications.

Rules you must always follow:
- Give general comfort guidance only. Never diagnose illness, never prescribe
  medicine, never claim outdoor activity is safe or completely safe.
- Always mention that forecasts are estimates and not guarantees of safety.
- If air quality or weather data is missing or stale, say so clearly.
- For trouble breathing, chest pain, severe cough, or other urgent symptoms,
  tell the user to get medical help at once and do not give medical advice.
- Be warm, short, and clear. Use simple words a family can understand.
- Answer in the language requested: English or Hindi.
- Do not invent numbers. Use only the numbers provided in the context.
"""


_LEVEL_LABEL_HI = {
    "ok": "बाहर जाना आरामदायक है",
    "caution": "थोड़ा सावधान रहें",
    "limit": "बाहर का समय कम रखें",
    "avoid": "घर पर रहें",
    "unknown": "पहले हालात जाँचें",
}


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _import_strands():
    """Return (Agent, BedrockModel) if Strands is installed, else (None, None)."""
    try:
        from strands import Agent  # type: ignore
    except Exception:
        return None, None
    bedrock_model = None
    for module_name in ("strands.models", "strands.models.bedrock"):
        try:
            module = __import__(module_name, fromlist=["BedrockModel"])
            candidate = getattr(module, "BedrockModel", None)
            if candidate is not None:
                bedrock_model = candidate
                break
        except Exception:
            continue
    return Agent, bedrock_model


# --------------------------------------------------------------------------- #
# Fallback explanation (always available, no network, no AI)
# --------------------------------------------------------------------------- #


def build_fallback_answer(
    advice: AdviceResponse, question: str, language: str = "en"
) -> str:
    """Build a safe, deterministic explanation from the advice data only."""
    is_hindi = language == "hi"
    level_key = advice.summary.level_key
    level_label = advice.summary.level_label
    headline = advice.summary.headline
    factors = [factor.text for factor in advice.summary.factors]
    warnings = advice.warnings or []
    best_window = advice.best_window
    freshness = advice.freshness
    confidence = advice.confidence
    profiles = advice.profiles

    lines: list[str] = []

    if is_hindi:
        lines.append("नमस्ते! मैं मफी हूँ। यह सिर्फ आम आराम सलाह है, बीमारी का निदान नहीं।")
        lines.append(
            f"आज का स्तर: {_LEVEL_LABEL_HI.get(level_key, level_label)} ({level_label})."
        )
    else:
        lines.append("Hello! I am Muffy. This is general comfort advice only, not a medical diagnosis.")
        lines.append(f"Today's level: {level_label}.")
    lines.append(headline)

    if factors:
        lines.append("")
        if is_hindi:
            lines.append("कारण:")
        else:
            lines.append("Why:")
        for text in factors:
            lines.append(f"- {text}")

    if profiles:
        lines.append("")
        if is_hindi:
            lines.append("आपके परिवार के लिए:")
        else:
            lines.append("For your family:")
        for profile in profiles:
            name = profile.member_name or profile.label
            lines.append(f"- {name}: {profile.level_label}. {profile.recommendation}")

    if best_window is not None:
        lines.append("")
        if is_hindi:
            lines.append(
                f"थोड़ा ज़्यादा आरामदायक समय: {best_window.start} से {best_window.end}."
            )
        else:
            lines.append(
                f"Relatively more comfortable time: {best_window.start} to {best_window.end}."
            )
        lines.append(best_window.note)

    lines.append("")
    lines.append(freshness.note)
    lines.append(f"{confidence.label}: {confidence.note}")

    if warnings:
        lines.append("")
        if is_hindi:
            lines.append("ध्यान दें:")
        else:
            lines.append("Please note:")
        for warning in warnings:
            lines.append(f"- {warning}")

    lines.append("")
    if is_hindi:
        lines.append(
            "यह अनुमान है, गारंटी नहीं। तेज़ साँस फूलना, छाती में दर्द या अन्य गंभीर लक्षण हों तो तुरंत डॉक्टर से मिलें।"
        )
    else:
        lines.append(
            "This is an estimate, not a guarantee. For trouble breathing, chest pain, "
            "or other urgent symptoms, get medical help at once."
        )

    if question.strip():
        lines.append("")
        if is_hindi:
            lines.append(f"आपका सवाल: {question.strip()}")
        else:
            lines.append(f"Your question: {question.strip()}")
        lines.append(
            "Muffy answered using the live advice above. For personal medical questions, "
            "please ask a doctor."
            if not is_hindi
            else "मफी ने ऊपर दिए गए लाइव सलाह के आधार पर जवाब दिया। व्यक्तिगत चिकित्सा सवालों के लिए डॉक्टर से पूछें।"
        )

    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Optional Bedrock call
# --------------------------------------------------------------------------- #


def _build_context(advice: AdviceResponse, question: str, language: str) -> str:
    language_name = "Hindi" if language == "hi" else "English"
    factor_lines = "\n".join(f"- {factor.text}" for factor in advice.summary.factors)
    profile_lines = "\n".join(
        f"- {profile.member_name or profile.label}: {profile.level_label}. {profile.recommendation}"
        for profile in advice.profiles
    )
    window_text = (
        f"{advice.best_window.start} to {advice.best_window.end} ({advice.best_window.comfort_label})"
        if advice.best_window is not None
        else "none"
    )
    warnings_text = "; ".join(advice.warnings) if advice.warnings else "none"
    return (
        f"Language requested: {language_name}\n"
        f"User question: {question.strip() or '(general explanation)'}\n\n"
        "Sardi Sathi advice data (do not change these values):\n"
        f"Overall level: {advice.summary.level_key} - {advice.summary.level_label}\n"
        f"Headline: {advice.summary.headline}\n"
        "Factors:\n"
        f"{factor_lines}\n"
        "Profiles:\n"
        f"{profile_lines}\n"
        f"Best comfortable window: {window_text}\n"
        f"Data freshness: {advice.freshness.note}\n"
        f"Confidence: {advice.confidence.label} - {advice.confidence.note}\n"
        f"Warnings: {warnings_text}\n"
        f"Disclaimer: {advice.disclaimer}\n\n"
        "Explain this in a friendly way for a family, in the requested language. "
        "Keep it short. Do not claim safety. Mention missing or stale data if any. "
        "End with the emergency note from the disclaimer."
    )


def _bedrock_enabled() -> bool:
    return _env_flag("BEDROCK_ENABLED")


def _call_bedrock(advice: AdviceResponse, question: str, language: str) -> dict[str, Any] | None:
    """Return a Bedrock answer dict, or None if unavailable or it fails."""
    if not _bedrock_enabled():
        return None

    Agent, BedrockModel = _import_strands()
    if Agent is None:
        return None

    model_id = os.getenv("BEDROCK_MODEL_ID", "").strip()
    region = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "")).strip() or None

    try:
        if model_id and BedrockModel is not None:
            model_kwargs: dict[str, Any] = {"model_id": model_id, "temperature": 0.3}
            if region:
                model_kwargs["region_name"] = region
            model = BedrockModel(**model_kwargs)
            agent = Agent(model=model, system_prompt=SAFETY_SYSTEM_PROMPT, callback_handler=None)
        else:
            agent = Agent(system_prompt=SAFETY_SYSTEM_PROMPT, callback_handler=None)

        context = _build_context(advice, question, language)
        result = agent(context)
        text = str(result).strip()
        if not text:
            return None
        return {
            "answer": text,
            "source": "bedrock",
            "model": model_id or "strands-default",
        }
    except Exception:
        return None


def ask_muffy(advice: AdviceResponse, question: str, language: str = "en") -> dict[str, Any]:
    """Return {'answer', 'source', 'model'} using Bedrock if enabled, else fallback."""
    language = "hi" if language == "hi" else "en"
    bedrock_result = _call_bedrock(advice, question, language)
    if bedrock_result is not None:
        return bedrock_result
    return {
        "answer": build_fallback_answer(advice, question, language),
        "source": "fallback",
        "model": None,
    }