import os
import requests
from dotenv import load_dotenv

load_dotenv()

# ---------- CONFIG ----------
API_URL = os.getenv(
    "WA_API_URL",
    "https://was.kushagragupta.co.in/api/sessions"
)

# Supports both the old and new environment variable names.
API_KEY = os.getenv("WAHA_API_KEY") or os.getenv("WA_API_KEY")

SESSION_NAME = "Default"

# Alert after this many consecutive failed checks.
FAILURE_THRESHOLD = 1

# Sticky state to avoid repeatedly sending the same alert.
_fail_count = 0
_api_down = False


def probe_whatsapp_api():
    """
    Check WAHA API availability and WhatsApp session status.
    Return (ok, reason).
    """
    if not API_KEY:
        return False, "WAHA API key is not configured"

    try:
        response = requests.get(
            API_URL,
            headers={
                "X-Api-Key": API_KEY,
                "Accept": "application/json",
            },
            timeout=20,
        )

    except requests.RequestException as e:
        return False, f"Request failed: {e}"

    if not 200 <= response.status_code < 300:
        return False, (
            f"HTTP {response.status_code}: "
            f"{response.text[:150]}"
        )

    try:
        sessions = response.json()

    except ValueError:
        return False, "Invalid JSON response from WAHA API"

    if not isinstance(sessions, list):
        return False, "Unexpected response format from WAHA API"

    # Find the configured WhatsApp session.
    session = next(
        (
            item for item in sessions
            if isinstance(item, dict)
            and item.get("name") == SESSION_NAME
        ),
        None,
    )

    if session is None:
        return False, f"Session '{SESSION_NAME}' does not exist"

    status = session.get("status")

    if status != "WORKING":
        return False, (
            f"Session '{SESSION_NAME}' is not working. "
            f"Current status: {status}"
        )

    return True, ""


def whatsapp_api_alert():
    """
    Return an alert message when WAHA remains unavailable.
    Returns None when healthy or when an alert was already sent.
    """
    global _fail_count, _api_down

    ok, reason = probe_whatsapp_api()

    if ok:
        _fail_count = 0
        _api_down = False
        return None

    _fail_count += 1

    if _fail_count < FAILURE_THRESHOLD:
        return None

    if _api_down:
        return None

    _api_down = True

    return (
        f"⚠️ WhatsApp API is not working "
        f"({_fail_count} consecutive failures, "
        f"last error: {reason})."
    )
