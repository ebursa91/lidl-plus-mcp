"""Interactive login. YOU sign in, in your own browser. This script never sees your password.

1. It prints a Lidl login URL (OAuth2 + PKCE). Open it and sign in (reCAPTCHA / SMS may appear).
2. After login the browser tries to open  com.lidlplus.app://callback?code=...
   Copy that full address (browser DevTools > Network, or the address bar) and paste it here.
3. The code is exchanged for tokens, which are stored in your OS keychain.
"""
from __future__ import annotations

import base64
import hashlib
import secrets
import sys
import uuid
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from .client import AUTH, CLIENT_ID, COUNTRY, REDIRECT, SCOPES, basic_auth, save_tokens


def main() -> None:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip("=")
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    q = urlencode({"client_id": CLIENT_ID, "redirect_uri": REDIRECT, "response_type": "code", "scope": SCOPES,
                   "state": secrets.token_urlsafe(16), "nonce": secrets.token_urlsafe(16),
                   "code_challenge": challenge, "code_challenge_method": "S256",
                   "language": f"{COUNTRY}-{COUNTRY}", "Country": COUNTRY})
    print(f"Open this URL in your browser and sign in:\n\n{AUTH}/connect/authorize?{q}\n")
    cb = input("Paste the final com.lidlplus.app://callback?code=... address: ").strip()
    code = parse_qs(urlparse(cb).query).get("code", [None])[0]
    if not code:
        sys.exit("No 'code' found in that address.")
    r = requests.post(f"{AUTH}/connect/token", headers={"Authorization": basic_auth()},
                      data={"grant_type": "authorization_code", "code": code,
                            "code_verifier": verifier, "redirect_uri": REDIRECT}, timeout=30)
    r.raise_for_status()
    d = r.json()
    save_tokens({"access_token": d["access_token"], "refresh_token": d.get("refresh_token"),
                 "device_id": str(uuid.uuid4()).upper()})
    print("Logged in. Tokens stored in the OS keychain (service 'lidl-plus-mcp').")


if __name__ == "__main__":
    main()
