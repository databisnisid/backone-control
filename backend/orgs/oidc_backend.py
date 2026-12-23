from mozilla_django_oidc.auth import OIDCAuthenticationBackend
from django.core.exceptions import SuspiciousOperation
from mozilla_django_oidc.utils import import_from_settings
import jwt


class RetailOIDCBackend(OIDCAuthenticationBackend):
    """mozilla-django-oidc backend + aud/iss verification (SPEC V12, R8)."""

    def _verify_jws(self, payload, key):
        try:
            jws = jwt.get_unverified_header(payload)
        except jwt.PyJWTError as exc:
            raise SuspiciousOperation(f"malformed token: {exc}") from exc
        alg = jws.get("alg")
        if alg != self.OIDC_RP_SIGN_ALGO:
            raise SuspiciousOperation("OIDC alg mismatch")
        try:
            # Verify signature, audience and issuer explicitly; do not disable aud.
            return jwt.decode(
                payload,
                key,
                algorithms=[alg],
                audience=self.OIDC_RP_CLIENT_ID,
                issuer=import_from_settings("OIDC_OP_ISSUER"),
                options={"verify_aud": True, "verify_iss": True},
            )
        except jwt.PyJWTError as exc:
            raise SuspiciousOperation(f"OIDC token verification failed: {exc}") from exc

    def verify_claims(self, claims):
        if not super().verify_claims(claims):
            return False
        # V9/V18: verified provider email required for auto-linking/signup.
        return bool(claims.get("email_verified")) and bool(claims.get("email"))

    def filter_users_by_claims(self, claims):
        email = (claims.get("email") or "").lower()
        if not email:
            return self.UserModel.objects.none()
        return self.UserModel.objects.filter(email__iexact=email)

    def create_user(self, claims):
        email = claims["email"].lower()
        user = self.UserModel.objects.create_user(
            username=email,
            email=email,
            name=claims.get("name", ""),
            email_verified=True,
        )
        # No org: social signups complete via /api/auth/complete-signup/ (V17).
        return user

    def update_user(self, user, claims):
        if claims.get("name") and not user.name:
            user.name = claims["name"]
            user.save(update_fields=["name"])
        return user

    def get_or_create_user(self, access_token, id_token, payload):
        claims = self.get_userinfo(access_token, id_token, payload)
        if not claims or not claims.get("email_verified") or not claims.get("email"):
            raise SuspiciousOperation("OIDC email not verified")
        email = claims["email"].lower()
        users = self.UserModel.objects.filter(email__iexact=email)
        if users.exists():
            user = users.first()
            # V9/V18: never link to an existing account on unverified email.
            if not user.email_verified:
                raise SuspiciousOperation("existing account email unverified")
            return self.update_user(user, claims)
        if not self.get_settings("OIDC_CREATE_USER", True):
            raise SuspiciousOperation("OIDC user creation disabled")
        return self.create_user(claims)
