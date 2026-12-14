"""Transactional welcome email delivery via the Resend REST API.

Uses the Python standard library, so no additional package is required.
"""
import html
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


RESEND_EMAILS_URL = "https://api.resend.com/emails"


def send_welcome_email(recipient_email: str, full_name: str, user_id: str) -> dict:
    """Send a welcome email using a stable per-user idempotency key."""
    api_key = os.getenv("RESEND_API_KEY", "").strip()
    sender = os.getenv("RESEND_FROM", "").strip()

    if not api_key:
        return {"sent": False, "error": "RESEND_API_KEY is not configured."}
    if not sender:
        return {"sent": False, "error": "RESEND_FROM is not configured."}
    if not recipient_email or "@" not in recipient_email:
        return {"sent": False, "error": "Recipient email address is invalid."}

    safe_name = html.escape((full_name or "").strip() or "there")
    site_url = "https://ventureorbital.online"
    message_html = f"""<!doctype html>
<html>
  <body style="margin:0;padding:32px 16px;background:#f4f6fa;font-family:Arial,sans-serif;color:#10213a;">
    <main style="max-width:600px;margin:0 auto;background:#ffffff;border:1px solid #e5e9f0;border-radius:16px;overflow:hidden;">
      <header style="padding:28px 32px;background:#0b1b36;border-bottom:4px solid #d4af37;">
        <p style="margin:0;color:#d4af37;font-size:12px;letter-spacing:2px;text-transform:uppercase;">The Venture Orbital</p>
        <h1 style="margin:12px 0 0;color:#ffffff;font-size:26px;">Welcome aboard.</h1>
      </header>
      <section style="padding:30px 32px;font-size:15px;line-height:1.7;">
        <p>Hello <strong>{safe_name}</strong>,</p>
        <p>Welcome to The Venture Orbital. We're glad you're here.</p>
        <p>Your account is ready. You can now explore the platform and take the next step in shaping your venture.</p>
        <p style="margin:28px 0;">
          <a href="{site_url}" style="display:inline-block;padding:12px 20px;background:#0b1b36;color:#ffffff;text-decoration:none;border-radius:8px;font-weight:bold;">Visit Venture Orbital</a>
        </p>
        <p>Wishing you clarity, momentum, and success on your journey.</p>
        <p>Best regards,<br><strong>Team Venture Orbital</strong></p>
      </section>
      <footer style="padding:18px 32px;background:#f8fafc;color:#64748b;font-size:12px;">
        <a href="{site_url}" style="color:#64748b;">ventureorbital.online</a>
      </footer>
    </main>
  </body>
</html>"""

    payload = {
        "from": sender,
        "to": [recipient_email],
        "subject": "Welcome to Venture Orbital!",
        "html": message_html,
        "text": (
            f"Hello {full_name or 'there'},\n\n"
            "Welcome to The Venture Orbital. We're glad you're here.\n"
            "Your account is ready. Visit https://ventureorbital.online to explore the platform.\n\n"
            "Best regards,\nTeam Venture Orbital"
        ),
    }
    request = Request(
        RESEND_EMAILS_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Idempotency-Key": f"venture-orbital-welcome-{user_id}",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=20) as response:
            data = json.loads(response.read().decode("utf-8"))
        message_id = data.get("id")
        if not message_id:
            return {"sent": False, "error": "Resend returned success without an email id."}
        return {"sent": True, "id": message_id}
    except HTTPError as exc:
        try:
            detail = exc.read().decode("utf-8", errors="replace")
        except Exception:
            detail = "No error details returned."
        return {"sent": False, "error": f"Resend HTTP {exc.code}: {detail[:700]}"}
    except URLError as exc:
        return {"sent": False, "error": f"Could not reach Resend: {str(exc.reason)[:300]}"}
    except (TimeoutError, json.JSONDecodeError, OSError) as exc:
        return {"sent": False, "error": f"Resend request failed: {str(exc)[:300]}"}
