import os

from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from google_auth_oauthlib.flow import InstalledAppFlow
from oauthlib.oauth2.rfc6749.errors import OAuth2Error
from requests.exceptions import RequestException


class GoogleAuthenticationError(RuntimeError):
    pass


def authenticate_google_user(status_callback=None):
    def report(message):
        if status_callback:
            status_callback(message)

    client_id = os.environ.get("GOOGLE_DESKTOP_CLIENT_ID")
    client_secret = os.environ.get("GOOGLE_DESKTOP_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise GoogleAuthenticationError(
            "Set GOOGLE_DESKTOP_CLIENT_ID and GOOGLE_DESKTOP_CLIENT_SECRET "
            "for a Google OAuth Desktop client."
        )

    allowed_emails = {
        email.strip().casefold()
        for email in os.environ.get("GOOGLE_ALLOWED_EMAILS", "").split(",")
        if email.strip()
    }
    if not allowed_emails:
        raise GoogleAuthenticationError(
            "Set GOOGLE_ALLOWED_EMAILS to the permitted Google email address(es)."
        )

    report("OAuth credentials loaded. Starting the local callback listener...")

    client_config = {
        "installed": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost"],
        }
    }
    try:
        flow = InstalledAppFlow.from_client_config(
            client_config,
            scopes=["openid", "email", "profile"],
        )
        credentials = flow.run_local_server(
            host="127.0.0.1",
            bind_addr="127.0.0.1",
            port=0,
            open_browser=True,
            timeout_seconds=180,
            authorization_prompt_message=None,
            success_message=(
                "AirGesture sign-in completed. You can close this browser tab "
                "and return to the desktop app."
            ),
            prompt="select_account",
            access_type="online",
        )
        report("Browser callback received. Verifying the Google identity...")
        if not credentials.id_token:
            raise GoogleAuthenticationError("Google did not return an ID token.")
        claims = id_token.verify_oauth2_token(
            credentials.id_token,
            Request(),
            client_id,
        )
    except (AttributeError, TimeoutError) as exc:
        raise GoogleAuthenticationError(
            "Google sign-in timed out before the browser returned to AirGesture. "
            "Allow Python through Windows Firewall, then try again."
        ) from exc
    except (GoogleAuthError, OAuth2Error, RequestException, OSError, ValueError) as exc:
        raise GoogleAuthenticationError(f"Google sign-in failed: {exc}") from exc

    email = claims.get("email")
    if not isinstance(email, str) or claims.get("email_verified") is not True:
        raise GoogleAuthenticationError("Google did not verify this account's email.")
    if email.casefold() not in allowed_emails:
        raise GoogleAuthenticationError("This Google account is not permitted.")

    report("Google identity verified. Completing desktop sign-in...")

    return {
        "email": email,
        "name": claims.get("name") or email,
    }
