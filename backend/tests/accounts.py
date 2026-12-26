"""An account to test with."""

import httpx

EMAIL = "ada@example.com"
PASSWORD = "correct horse battery"
CREDENTIALS = {"email": EMAIL, "password": PASSWORD}
NATIVE = {"X-Client-Type": "native"}


def bearer(login: httpx.Response) -> dict[str, str]:
    """The header that proves who is asking."""
    return {"Authorization": f"Bearer {login.json()['data']['access_token']}"}


async def join(client: httpx.AsyncClient, email: str = EMAIL) -> dict[str, str]:
    """Create an account and log in. Returns the header for its requests."""
    credentials = {"email": email, "password": PASSWORD}
    await client.post("/api/v1/auth/register", json=credentials)
    return bearer(await client.post("/api/v1/auth/login", json=credentials))
