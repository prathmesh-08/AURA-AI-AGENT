from dataclasses import dataclass
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import (
    InvalidAudienceError,
    InvalidIssuerError,
    InvalidTokenError,
)

from app.core.config import (
    SUPABASE_JWT_AUDIENCE,
    SUPABASE_JWT_SECRET,
    SUPABASE_JWKS_URL,
    SUPABASE_URL,
)


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedUser:
    id: str
    email: str | None
    role: str | None
    claims: dict[str, Any]


def _unauthorized(detail: str = "Invalid or expired access token") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def verify_supabase_access_token(token: str) -> dict[str, Any]:
    if not token or token.count(".") != 2:
        raise _unauthorized()

    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")

        if algorithm == "HS256":
            if not SUPABASE_JWT_SECRET:
                raise _unauthorized(
                    "Supabase JWT secret is not configured"
                )

            signing_key = SUPABASE_JWT_SECRET
            algorithms = ["HS256"]
        elif algorithm in {"RS256", "ES256", "PS256"}:
            if not SUPABASE_JWKS_URL:
                raise _unauthorized(
                    "Supabase JWKS URL is not configured"
                )

            jwk_client = PyJWKClient(
                SUPABASE_JWKS_URL,
                cache_keys=True,
                lifespan=3600,
            )
            signing_key = jwk_client.get_signing_key_from_jwt(token).key
            algorithms = [algorithm]
        else:
            raise _unauthorized()

        issuer = f"{SUPABASE_URL.rstrip('/')}/auth/v1" if SUPABASE_URL else None
        claims = jwt.decode(
            token,
            signing_key,
            algorithms=algorithms,
            audience=SUPABASE_JWT_AUDIENCE,
            issuer=issuer,
            options={
                "require": ["exp", "iat", "sub", "iss", "aud"],
                "verify_signature": True,
                "verify_exp": True,
                "verify_iat": True,
                "verify_aud": True,
                "verify_iss": True,
            },
        )

        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject.strip():
            raise _unauthorized()

        return claims

    except HTTPException:
        raise
    except (
        InvalidAudienceError,
        InvalidIssuerError,
        InvalidTokenError,
        jwt.PyJWTError,
    ):
        raise _unauthorized()
    except Exception:
        raise _unauthorized()


def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Missing bearer token")

    claims = verify_supabase_access_token(credentials.credentials)

    email = claims.get("email")
    role = claims.get("role")

    return AuthenticatedUser(
        id=claims["sub"],
        email=email if isinstance(email, str) else None,
        role=role if isinstance(role, str) else None,
        claims=claims,
    )
