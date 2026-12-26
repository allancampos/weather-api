"""An account to test with."""

import httpx

EMAIL = "ada@example.com"
PASSWORD = "correct horse battery"
CREDENTIALS = {"email": EMAIL, "password": PASSWORD}
NATIVE = {"X-Client-Type": "native"}


def bearer(login: httpx.Response) -> dict[str, str]:
    """The header that proves who is asking."""
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}
