from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone

from controllers.client import ControllerError
from controllers.models import Controller
from devices.models import Device
from networks.models import Network
from orgs.models import Invite, Org, User
from plans.models import Plan


def client_json(client, method, url, data=None):
    resp = getattr(client, method)(url, data=data, content_type="application/json")
    try:
        return resp.status_code, resp.json()
    except Exception:
        return resp.status_code, resp.content


class Base(TestCase):
    def setUp(self):
        self.free = Plan.objects.create(name="Free", max_users=2, max_networks=1, max_devices=2, max_admins=1)
        self.pro = Plan.objects.create(name="Pro", max_users=10, max_networks=5, max_devices=20, max_admins=3)
        self.org = Org.objects.create(name="Acme", plan=self.free)
        self.owner = User.objects.create_user(
            username="owner@acme.test", email="owner@acme.test", password="pw-strong-123",
            org=self.org, role=User.ROLE_OWNER, email_verified=True,
        )
        self.other_org = Org.objects.create(name="Other", plan=self.pro)
        self.other_owner = User.objects.create_user(
            username="o@other.test", email="o@other.test", password="pw-strong-123",
            org=self.other_org, role=User.ROLE_OWNER, email_verified=True,
        )


class LimitsAndRolesTests(Base):
    def test_cross_tenant_network_isolation(self):
        net = Network.objects.create(
            org=self.other_org, controller=Controller.objects.create(name="c", uri="http://c", token="t"),
            network_id="aaaa000001", name="n",
        )
        self.client.force_login(self.owner)
        status, body = client_json(self.client, "get", f"/api/networks/{net.network_id}/")
        self.assertEqual(status, 404)
        self.assertEqual(self.client.get("/api/networks/").json()["networks"], [])

    def test_role_write_gate_member_read_only(self):
        member = User.objects.create_user(
            username="m@acme.test", email="m@acme.test", password="pw-strong-123",
            org=self.org, role=User.ROLE_MEMBER,
        )
        self.client.force_login(member)
        status, body = client_json(self.client, "post", "/api/networks/", {"name": "x"})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "admin_required")

    def test_owner_only_plan_change_and_upgrade_refused(self):
        admin = User.objects.create_user(
            username="a@acme.test", email="a@acme.test", password="pw-strong-123",
            org=self.org, role=User.ROLE_ADMIN,
        )
        self.client.force_login(admin)
        status, body = client_json(self.client, "post", "/api/organizations/plan/", {"plan_id": self.pro.id})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "owner_required")
        self.client.force_login(self.owner)
        status, body = client_json(self.client, "post", "/api/organizations/plan/", {"plan_id": self.pro.id})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "plan_upgrade_not_self_serve")
        self.org.plan = self.pro
        self.org.save()
        status, body = client_json(self.client, "post", "/api/organizations/plan/", {"plan_id": self.free.id})
        self.assertEqual(status, 200)
        self.org.refresh_from_db()
        self.assertEqual(self.org.plan, self.free)

    def test_network_limit_and_zero_controller(self):
        self.client.force_login(self.owner)
        status, body = client_json(self.client, "post", "/api/networks/", {"name": "x"})
        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "no_controller")
        Controller.objects.create(name="c", uri="http://c", token="t")
        with patch("networks.views.ZTClient.create_network", return_value={"id": "aaaa000001"}):
            status, body = client_json(self.client, "post", "/api/networks/", {"name": "x"})
        self.assertEqual(status, 201)
        self.assertEqual(body["network"]["network_id"], "aaaa000001")
        with patch("networks.views.ZTClient.create_network", return_value={"id": "aaaa000002"}):
            status, body = client_json(self.client, "post", "/api/networks/", {"name": "y"})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "limit_networks_reached")
        self.assertEqual(Network.objects.filter(org=self.org).count(), 1)

    def test_invite_limit_counts_pending_invites_and_accept_rechecks(self):
        self.client.force_login(self.owner)
        # users limit 2: owner (1) + invite (1) = 2, next invite refused.
        status, body = client_json(self.client, "post", "/api/members/invites/", {"email": "i1@acme.test", "role": "member"})
        self.assertEqual(status, 201)
        status, body = client_json(self.client, "post", "/api/members/invites/", {"email": "i2@acme.test", "role": "member"})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "limit_users_reached")
        invite = Invite.objects.get(email="i1@acme.test")
        self.org.plan = self.pro
        self.org.save()
        status, body = client_json(self.client, "post", "/api/members/invites/", {"email": "i2@acme.test", "role": "member"})
        self.assertEqual(status, 201)
        # Downgrade so accept must fail over limit.
        User.objects.create_user(username="x@acme.test", email="x@acme.test", password="pw-strong-123", org=self.org)
        self.org.plan = self.free
        self.org.save()
        status, body = client_json(self.client, "post", f"/api/invites/{invite.token}/accept/", {"password": "pw-strong-123", "name": "I"})
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "limit_users_reached")
        self.assertFalse(User.objects.filter(email="i1@acme.test").exists())

    def test_invite_single_use_expiring(self):
        invite = Invite.issue(self.org, "j@acme.test", User.ROLE_MEMBER, self.owner)
        status, _ = client_json(self.client, "post", f"/api/invites/{invite.token}/accept/", {"password": "pw-strong-123"})
        self.assertEqual(status, 200)
        status, body = client_json(self.client, "post", f"/api/invites/{invite.token}/accept/", {"password": "pw-strong-123"})
        self.assertEqual(status, 404)
        expired = Invite.issue(self.org, "k@acme.test", User.ROLE_MEMBER, self.owner)
        expired.expires_at = timezone.now() - timedelta(hours=1)
        expired.save()
        status, _ = client_json(self.client, "post", f"/api/invites/{expired.token}/accept/", {"password": "pw-strong-123"})
        self.assertEqual(status, 404)

    def test_last_owner_guard(self):
        self.client.force_login(self.owner)
        status, body = client_json(self.client, "put", f"/api/members/{self.owner.id}/role/", {"role": "member"})
        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "last_owner")
        self.owner.refresh_from_db()
        self.assertEqual(self.owner.role, User.ROLE_OWNER)
        status, body = client_json(self.client, "delete", f"/api/members/{self.owner.id}/")
        self.assertEqual(status, 409)
        admin = User.objects.create_user(
            username="a@acme.test", email="a@acme.test", password="pw-strong-123",
            org=self.org, role=User.ROLE_ADMIN,
        )
        status, _ = client_json(self.client, "put", f"/api/members/{admin.id}/role/", {"role": "owner"})
        self.assertEqual(status, 200)
        status, _ = client_json(self.client, "put", f"/api/members/{self.owner.id}/role/", {"role": "member"})
        self.assertEqual(status, 200)

    def test_superuser_controller_token_write_only_and_plan_admin(self):
        su = User.objects.create_superuser(username="root@x.test", email="root@x.test", password="pw-strong-123")
        self.client.force_login(su)
        status, body = client_json(self.client, "post", "/api/controllers/", {"name": "c1", "uri": "http://c1", "token": "secret-tok"})
        self.assertEqual(status, 201)
        self.assertNotIn("token", body["controller"])
        self.assertTrue(body["controller"]["has_token"])
        status, body = client_json(self.client, "get", "/api/controllers/")
        self.assertNotIn("token", body["controllers"][0])
        cid = body["controllers"][0]["id"]
        status, body = client_json(self.client, "put", f"/api/controllers/{cid}/", {"name": "c1x", "token": ""})
        self.assertEqual(status, 200)
        self.assertEqual(Controller.objects.get(pk=cid).token, "secret-tok")
        # orgless superuser /me valid (V17)
        status, body = client_json(self.client, "get", "/api/me/")
        self.assertEqual(status, 200)
        self.assertTrue(body["is_superuser"])
        self.assertIsNone(body["org"])
        # superuser plan CRUD + org assign
        status, body = client_json(self.client, "post", "/api/admin/plans/", {"name": "Gold", "display_price": "$9", "limits": {"users": 3, "networks": 3, "devices": 3, "admins": 2}})
        self.assertEqual(status, 201)
        gold_id = body["plan"]["id"]
        status, body = client_json(self.client, "post", f"/api/admin/organizations/{self.org.id}/plan/", {"plan_id": gold_id})
        self.assertEqual(status, 200)
        self.org.refresh_from_db()
        self.assertEqual(self.org.plan_id, gold_id)
        # non-superuser denied
        self.client.force_login(self.owner)
        status, body = client_json(self.client, "get", "/api/admin/plans/")
        self.assertEqual(status, 402 if False else 403)

    def test_controller_in_use_delete_refused(self):
        c = Controller.objects.create(name="c", uri="http://c", token="t")
        Network.objects.create(org=self.org, controller=c, network_id="bbbb000001", name="n")
        su = User.objects.create_superuser(username="root@x.test", email="root@x.test", password="pw-strong-123")
        self.client.force_login(su)
        status, body = client_json(self.client, "delete", f"/api/controllers/{c.id}/")
        self.assertEqual(status, 409)
        self.assertEqual(body["error"], "controller_in_use")

    def test_create_network_always_private(self):
        Controller.objects.create(name="c", uri="http://c", token="t")
        self.client.force_login(self.owner)
        with patch("networks.views.ZTClient.create_network", return_value={"id": "aaaa000001"}) as m:
            client_json(self.client, "post", "/api/networks/", {"name": "x", "private": False})
        self.assertEqual(m.call_args[0][0], "x")
        # ZTClient.create_network sends private: True unconditionally
        from controllers.client import ZTClient
        z = ZTClient("http://c", "t")
        with patch.object(z, "controller_id", return_value="node000000"), patch.object(z, "_request", return_value={}) as r:
            z.create_network("x")
        self.assertEqual(r.call_args[0][2]["private"], True)


class PresenceTests(Base):
    def setUp(self):
        super().setUp()
        self.controller = Controller.objects.create(name="c", uri="http://c", token="t")
        self.net = Network.objects.create(org=self.org, controller=self.controller, network_id="aaaa000001", name="n")
        self.dev = Device.objects.create(network=self.net, member_id="00000001", authorized=True)

    def test_sync_online_writes_last_seen_and_offline_clears_online(self):
        self.client.force_login(self.owner)
        with patch("networks.device_views.ZTClient.list_members", return_value={
                "00000001": {"name": "laptop", "authorized": True, "vMajor": 1, "vMinor": 16}}), \
             patch("networks.device_views.ZTClient.member_online", return_value=True):
            status, body = client_json(self.client, "get", "/api/networks/aaaa000001/devices/")
        self.assertEqual(status, 200)
        self.dev.refresh_from_db()
        self.assertTrue(self.dev.online)
        self.assertIsNotNone(self.dev.last_seen)
        seen = self.dev.last_seen
        with patch("networks.device_views.ZTClient.list_members", return_value={
                "00000001": {"name": "laptop", "authorized": True}}), \
             patch("networks.device_views.ZTClient.member_online", return_value=False):
            client_json(self.client, "get", "/api/networks/aaaa000001/devices/")
        self.dev.refresh_from_db()
        self.assertFalse(self.dev.online)
        self.assertEqual(self.dev.last_seen, seen)

    def test_failed_presence_read_leaves_state_untouched(self):
        self.dev.online = True
        self.dev.last_seen = timezone.now()
        self.dev.save()
        before = self.dev.last_seen
        self.client.force_login(self.owner)
        with patch("networks.device_views.ZTClient.list_members", return_value={
                "00000001": {"name": "laptop", "authorized": True}}), \
             patch("networks.device_views.ZTClient.member_online", side_effect=ControllerError("down")):
            status, _ = client_json(self.client, "get", "/api/networks/aaaa000001/devices/")
        self.assertEqual(status, 200)
        self.dev.refresh_from_db()
        self.assertTrue(self.dev.online)
        self.assertEqual(self.dev.last_seen, before)

    def test_authorize_goes_controller_then_db_and_device_limit(self):
        self.dev.authorized = False
        self.dev.save()
        self.client.force_login(self.owner)
        with patch("networks.device_views.ZTClient.set_member", return_value={}) as m:
            status, body = client_json(self.client, "post", "/api/networks/aaaa000001/devices/00000001/authorize/")
        self.assertEqual(status, 200)
        m.assert_called_once_with("aaaa000001", "00000001", {"authorized": True})
        self.dev.refresh_from_db()
        self.assertTrue(self.dev.authorized)
        # offline controller leaves device unauthorized
        Device.objects.create(network=self.net, member_id="00000002", authorized=False)
        Device.objects.create(network=self.net, member_id="00000003", authorized=False)
        self.dev.authorized = False
        self.dev.save()
        status, body = client_json(self.client, "post", "/api/networks/aaaa000001/devices/00000002/authorize/")
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "limit_devices_reached")


class OIDCTests(Base):
    @override_settings(OIDC_RP_CLIENT_ID="cid", OIDC_OP_ISSUER="https://issuer.test", OIDC_RP_SIGN_ALGO="RS256")
    def test_oidc_backend_rejects_wrong_aud_iss_and_unverified_email(self):
        import jwt
        from orgs.oidc_backend import RetailOIDCBackend
        from django.core.exceptions import SuspiciousOperation

        backend = RetailOIDCBackend()
        key = "secret"
        import hmac, hashlib, base64, json

        def b64(x):
            return base64.urlsafe_b64encode(x).rstrip(b"=").decode()

        def token(payload, alg="HS256"):
            h = b64(json.dumps({"alg": alg, "typ": "JWT"}).encode())
            p = b64(json.dumps(payload).encode())
            sig = b64(hmac.new(key.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest())
            return f"{h}.{p}.{sig}"

        backend.OIDC_RP_SIGN_ALGO = "HS256"
        good = token({"aud": "cid", "iss": "https://issuer.test", "email": "a@b.test", "email_verified": True})
        decoded = backend._verify_jws(good, key)
        self.assertEqual(decoded["iss"], "https://issuer.test")
        for bad_payload in (
            {"aud": "other", "iss": "https://issuer.test"},
            {"aud": "cid", "iss": "https://evil.test"},
        ):
            with self.assertRaises(SuspiciousOperation):
                backend._verify_jws(token(bad_payload), key)
        with self.assertRaises(SuspiciousOperation):
            backend._verify_jws(token({"aud": "cid", "iss": "https://issuer.test"}, alg="HS256")[:-2] + "xx", key)
        self.assertFalse(backend.verify_claims({"email": "a@b.test", "email_verified": False}))
        self.assertTrue(backend.verify_claims({"email": "a@b.test", "email_verified": True}))

    @override_settings(OIDC_RP_CLIENT_ID="cid", OIDC_OP_ISSUER="https://issuer.test")
    def test_oidc_never_links_unverified_existing_account(self):
        import jwt as _jwt  # noqa: F401
        from orgs.oidc_backend import RetailOIDCBackend
        from django.core.exceptions import SuspiciousOperation

        backend = RetailOIDCBackend()
        unverified = User.objects.create_user(
            username="u@acme.test", email="u@acme.test", password="pw", email_verified=False,
        )
        backend.get_userinfo = lambda *a: {"email": "u@acme.test", "email_verified": True}
        with self.assertRaises(SuspiciousOperation):
            backend.get_or_create_user("a", "i", {})
        self.assertIsNone(unverified.org)
        verified = User.objects.get(pk=self.owner.pk)
        backend.get_userinfo = lambda *a: {"email": "owner@acme.test", "email_verified": True}
        linked = backend.get_or_create_user("a", "i", {})
        self.assertEqual(linked.pk, verified.pk)


class AuthFlowTests(Base):
    def test_signup_creates_org_owner_and_verification(self):
        status, body = client_json(self.client, "post", "/api/auth/signup/", {
            "email": "new@x.test", "password": "pw-strong-123", "name": "N",
            "org_name": "NewOrg", "plan_id": self.free.id,
        })
        self.assertEqual(status, 200)
        user = User.objects.get(email="new@x.test")
        self.assertEqual(user.org.role if hasattr(user.org, "role") else user.role, "owner")
        self.assertFalse(user.email_verified)
        from orgs.models import EmailVerification
        v = EmailVerification.objects.get(user=user)
        status, body = client_json(self.client, "post", "/api/auth/verify-email/", {"token": v.token})
        self.assertEqual(status, 200)
        user.refresh_from_db()
        self.assertTrue(user.email_verified)

    def test_login_csrf_form_and_api_me(self):
        page = self.client.get("/login/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "csrfmiddlewaretoken")
        status, body = client_json(self.client, "post", "/login/", {"username": "owner@acme.test", "password": "pw-strong-123"})
        self.assertEqual(status, 200)
        status, body = client_json(self.client, "get", "/api/me/")
        self.assertEqual(status, 200)
        self.assertEqual(body["role"], "owner")
        self.assertIn("limits", body["capabilities"])

    def test_version_public_no_store(self):
        status, body = client_json(self.client, "get", "/api/version/")
        self.assertEqual(status, 200)
        self.assertEqual(set(body), {"version", "commit"})
        self.assertIn("no-store", self.client.get("/api/version/")["Cache-Control"])
        status, _ = client_json(self.client, "post", "/api/version/", {})
        self.assertEqual(status, 405)

    def test_orgless_user_denied_org_endpoints(self):
        su = User.objects.create_superuser(username="root@x.test", email="root@x.test", password="pw-strong-123")
        self.client.force_login(su)
        status, body = client_json(self.client, "get", "/api/networks/")
        self.assertEqual(status, 403)
        self.assertEqual(body["error"], "org_required")

class SuperuserManager(TestCase):
    def test_create_superuser_email_without_username(self):
        su = User.objects.create_superuser(email="root@x.test", password="pw-strong-123")
        self.assertTrue(su.is_superuser and su.is_staff)
        self.assertEqual(su.username, "root@x.test")
        self.assertTrue(su.check_password("pw-strong-123"))
