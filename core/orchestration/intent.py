"""Deterministic MAXIMUS intent routing hints; classification never executes work."""
from __future__ import annotations

import re


_RULES = (
    ("paper_trading", "titan", ("paper trade", "paper trading", "simulate trade", "trading journal", "buy simulation", "sell simulation")),
    ("finance_research", "titan", ("dividend", "valuation", "financial statement", "portfolio analysis", "shariah screen", "halal stock", "accounting", "cash flow")),
    ("pc_operator", "blaze", ("click", "type on my pc", "open app", "open browser", "take screenshot", "move mouse", "desktop", "windows pc")),
    ("coding_project", "axel", ("write code", "fix bug", "debug", "build app", "build website", "create website", "programming", "repository", "codebase", "api endpoint")),
    ("research", "ares", ("research", "fact check", "compare sources", "find evidence", "market research", "analyse report", "analyze report", "summarize paper")),
    ("ecommerce_business", "hunter", ("product listing", "e-commerce", "ecommerce", "supplier", "wholesale catalogue", "inventory", "carton order", "marketplace")),
    ("marketing_creative", "nolan", ("seo", "keyword research", "social media campaign", "video script", "storyboard", "logo concept", "design brief", "content calendar")),
    ("business_workflow", "hunter", ("business plan", "lead generation", "prospect list", "sales pipeline", "customer onboarding", "client outreach")),
    ("system_security", "orion", ("security audit", "system health", "pc scan", "hardware scan", "permissions audit", "backup check", "emergency stop")),
    ("productivity", "maximus", ("make a schedule", "study plan", "remind me", "prioritize tasks", "weekly plan", "meeting preparation")),
)

_EXTERNAL_ACTIONS = (
    "send email", "send whatsapp", "send message", "publish", "post this", "submit form",
    "purchase", "buy now", "pay", "transfer", "delete files", "delete folder", "install software",
    "deploy publicly", "change password", "change account", "refund",
)


def classify_intent(message: str) -> dict:
    """Suggest a destination agent/mode with explicit confidence and approval boundaries."""
    if not isinstance(message, str):
        raise ValueError("Intent message must be text.")
    text = message.strip()
    if not text or len(text) > 4000:
        raise ValueError("Intent message must contain 1-4000 characters.")
    lowered = re.sub(r"\s+", " ", text.casefold())
    matches = []
    for intent, agent, phrases in _RULES:
        signals = [phrase for phrase in phrases if phrase in lowered]
        if signals:
            matches.append((len(signals), intent, agent, signals))
    matches.sort(key=lambda item: (item[0], item[1]), reverse=True)
    external_signals = [phrase for phrase in _EXTERNAL_ACTIONS if phrase in lowered]
    if not matches:
        return {
            "intent": "conversation", "suggested_agent": "maximus", "suggested_mode": "chat",
            "confidence": 0.35, "signals": [], "alternatives": [],
            "owner_approval_required": bool(external_signals),
            "approval_reasons": external_signals,
            "execution_started": False,
            "next_step": "Continue in MAXIMUS chat or explicitly request a specialist plan.",
        }
    top = matches[0]
    alternatives = [
        {"intent": item[1], "agent": item[2], "signals": item[3]}
        for item in matches[1:3]
    ]
    confidence = 0.92 if top[0] >= 2 and (len(matches) == 1 or top[0] > matches[1][0]) else 0.68
    if alternatives and confidence < 0.9:
        intent, agent, mode = "ambiguous", "maximus", "chat"
    else:
        intent, agent = top[1], top[2]
        mode = "research" if intent in {"research", "finance_research"} else (
            "operator" if intent == "pc_operator" else (
                "project" if intent == "coding_project" else (
                    "agent" if intent in {"paper_trading", "ecommerce_business", "marketing_creative",
                                          "business_workflow", "system_security"} else "chat"
                )
            )
        )
    return {
        "intent": intent, "suggested_agent": agent, "suggested_mode": mode,
        "confidence": confidence, "signals": top[3], "alternatives": alternatives,
        "owner_approval_required": bool(external_signals),
        "approval_reasons": external_signals,
        "execution_started": False,
        "next_step": (
            "Review the intent and explicitly create/approve a FALCON plan before specialist work starts."
            if mode != "chat" else
            "Continue with MAXIMUS chat; ask for a specialist plan if multi-step work is required."
        ),
    }
