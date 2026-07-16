"""Central configuration: cross-platform paths, reference data, and secrets.

This module is the single source of truth for filesystem paths (all derived
from ``PROJECT_ROOT`` via :mod:`pathlib`) and for reading values out of
``.streamlit/secrets.toml`` through ``st.secrets``.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

# --------------------------------------------------------------------------- #
# Paths (cross-platform, no "./" or string concatenation anywhere else)
# --------------------------------------------------------------------------- #
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
MOCKS_DIR = SRC_DIR / "mocks"
IMAGES_DIR = PROJECT_ROOT / "images"
USERS_DIR = PROJECT_ROOT / "users"
AUTH_FILE = USERS_DIR / "user_auth.yml"
BG_IMAGE = IMAGES_DIR / "ta_ai.png"

# --------------------------------------------------------------------------- #
# Reference data (non-secret) — was hardcoded / parallel lists in the pages
# --------------------------------------------------------------------------- #
# Display name -> Canvas institution subdomain code.
INSTITUTIONS: dict[str, str] = {
    "University of Arizona Global Campus": "uagc",
    "Walden University": "waldenu",
}

# APA course-text references keyed by institution code (was a parallel list).
COURSE_TEXT: dict[str, str] = {
    "uagc": (
        "<p>Tanner, D. (2016). <i>Statistics for the Behavioral &amp; Social "
        "Sciences (2 ed.)</i>. San Diego, CA: Bridgepoint Education, Inc.</p>"
    ),
    "waldenu": (
        "<p>Aronson, E., Wilson, T. D., Akert, R. M., &amp; Sommers, S. R. "
        "(Eds.). (2019). <i>Social psychology (10th ed.)</i>. Boston, MA: "
        "Pearson.</p>"
    ),
}

# Low-cost Anthropic model suited to short discussion replies.
DEFAULT_MODEL = "claude-haiku-4-5-20251001"


def institution_code(display_name: str) -> str | None:
    """Map a university display name to its Canvas subdomain code."""
    return INSTITUTIONS.get(display_name)


# --------------------------------------------------------------------------- #
# Secrets access (via .streamlit/secrets.toml)
# --------------------------------------------------------------------------- #
def _secrets() -> dict:
    """Return st.secrets as a plain dict, or {} if no secrets file exists."""
    try:
        return dict(st.secrets)
    except Exception:
        return {}


def anthropic_key() -> str | None:
    return _secrets().get("anthropic_key")


def model() -> str:
    return _secrets().get("model", DEFAULT_MODEL)


def canvas_token(institution_code: str) -> str | None:
    """Canvas API token for an institution code, or None if not configured."""
    canvas = _secrets().get("canvas", {})
    if isinstance(canvas, dict):
        return canvas.get(institution_code)
    return None


def cookie_key() -> str | None:
    auth = _secrets().get("auth", {})
    if isinstance(auth, dict):
        return auth.get("cookie_key")
    return None
