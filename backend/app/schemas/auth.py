"""What clients send to log in, and what they get back."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field

# Stored in lowercase, so Ada@example.com and ada@example.com are one account.
type Email = Annotated[EmailStr, AfterValidator(str.lower)]


class RegisterRequest(BaseModel):
    email: Email
    # Length is what makes a password strong. Rules about digits and symbols are left out because
    # they lead to predictable passwords.
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: Email
    # No minimum: a password that is too short is simply wrong.
    password: str = Field(max_length=128)


class RefreshTokenRequest(BaseModel):
    """For native apps. Browsers send the cookie and no body."""

    refresh_token: str = Field(max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["Bearer"] = "Bearer"  # noqa: S105  (the kind of token, not a secret)
    expires_in: int = Field(description="Seconds until the access token expires")
    refresh_token: str | None = Field(
        description="Only for native apps. Browsers get it in a cookie that scripts cannot read"
    )
