"""Optional Cloudflare Access check inside the app (defence in depth).

Cloudflare Access already blocks strangers at the edge. This check makes the app
refuse any request that didn't come through Access, for example if the tunnel or
the Access application is ever misconfigured. It verifies the signed token that
Access adds to every request (the Cf-Access-Jwt-Assertion header).

Turn it on by setting both:
  CF_ACCESS_TEAM_DOMAIN  e.g. yourteam.cloudflareaccess.com
  CF_ACCESS_AUD          the Application Audience (AUD) tag of the Access application
"""

import os

TEAM_DOMAIN = os.environ.get("CF_ACCESS_TEAM_DOMAIN", "").strip().removeprefix("https://").rstrip("/")
AUDIENCE = os.environ.get("CF_ACCESS_AUD", "").strip()

_client = None


def enabled() -> bool:
    return bool(TEAM_DOMAIN and AUDIENCE)


def _jwks():
    global _client
    if _client is None:
        import jwt

        _client = jwt.PyJWKClient(f"https://{TEAM_DOMAIN}/cdn-cgi/access/certs", cache_keys=True, lifespan=3600)
    return _client


def verify(token: str) -> bool:
    if not token:
        return False
    try:
        import jwt

        key = _jwks().get_signing_key_from_jwt(token)
        jwt.decode(token, key.key, algorithms=["RS256"], audience=AUDIENCE, issuer=f"https://{TEAM_DOMAIN}",
                   options={"require": ["exp", "iat", "aud", "iss"]})
        return True
    except Exception:
        return False
