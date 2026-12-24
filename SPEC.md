# SPEC — backone-control

## §G Goal

Self-serve retail portal for BackOne networks: sign up (email or social) → pick plan → create network → enroll device → authorize → see online. Multi-tenant, private networks only.

## §C Constraints

- Fresh repo `backone-control/` = monorepo `backend/` + `frontend/`, own DB, root `SPEC.md`. No shared code or DB with `backone-manage`.
- Backend: Django, same proven stack as backone-manage — session auth, FBV `JsonResponse` API, `full_clean()` before `save()`, model `save()` overrides call the controller. No DRF.
- Frontend: Nuxt 4 SPA (`ssr: false`), separate container behind nginx, cross-origin to API.
- Auth: backone-manage cross-domain pattern — session cookie `SameSite=None; Secure`, CSRF token read from login form HTML, `X-CSRFToken` on mutations, `credentials: include`, SPA route guard. No JWT.
- Social login: OIDC provider from env, same session issued as password login. A social signup lands in the signup completion flow (plan pick + org create); an existing account is matched by email only when both the account's email and the provider's `email_verified` claim are true. Unverified provider email is refused. Same role/limit rules apply.
- Tenant: signup creates Org + owner user. Multi-user orgs from day one via email invite link (email, org, token, expiry, accepted_at); invitee sets password (or signs in with social) and joins the owner's org.
- Roles: `member` = read-only; `admin` = all writes (networks, devices, authorize/revoke, invite up to plan limit); `owner` = admin + plan change, delete org, manage admins.
- Plans: DB catalog rows (name, display price, limits: users/networks/devices/admins). Superuser-only SPA page `/admin/plans` does catalog CRUD and lists orgs to switch plan (up or down). Owner self-serve plan change is **downgrade-or-equal only** (every target limit <= current limit) because no payment exists — upgrades are superuser-assigned; owner upgrade attempt → 403 `plan_upgrade_not_self_serve`.
- No payment processing in v1. Plan selection records intent only — no card, no invoice.
- Limits enforced app-side. Limit hit → 403 + machine-readable reason; UI disables the action with a "limit reached (N/N)" hint from the `/api/me` capability block. Hiding is never enforcement.
- Devices: web UI shows per-OS one-line install/join command embedding the network ID (copy button). Controller has no create-member API — node joins, appears in list as pending, owner/admin authorizes. All networks private. No public toggle. No `.conf`/cert download.
- Presence: controller has **no member online/lastSeen field** (R1, R5). Online = member has ≥1 controller peer path (`GET /peer/<addr>` → `paths[]`); `last_seen` is retail DB state, written by the poller when the member is observed online (server clock). No MQTT ingest, no charts. Poller runs on a schedule; a failed controller read leaves prior state untouched.
- Controllers: retail DB models controllers (name, URI, token). Superuser-only screen adds/maintains them. New network goes to the first configured controller. Token never leaves server. Contract = ZeroTier local controller REST (`/controller/network`, `/controller/network/<nwid>/member`, `/peer/<addr>`, `X-ZT1-Auth`) — verified R1–R6. `/controller/network/<nwid>/active` is not in the current spec/source — never used (R6).
- Social sign-in library: `mozilla-django-oidc` 5.0.2 pinned, one backend per configured provider (R7); a thin subclass adds `aud` = client id + `iss` = configured issuer verification (R8) — the stock library disables `verify_aud` and checks no issuer.
- Stack storage: `postgres` bound to `/data/db/postgresdb/backone-control/data:/var/lib/postgresql` (postgres 18 PGDATA root), `backup` bound to `/data/db/postgresdb/backone-control/backup:/backups`; both pinned `node.hostname==server5.saltis.id`; stateful dirs pre-created on that node (`chown 999:999 data`). Stateless services (`backend`, `frontend`, `poller`, `mailpit`) bind `/mnt/nfs/server5.saltis.id/data/backone-control` at the same path (`NFS_DATA_DIR`); NFS must be mounted on nodes that can run them.
- Version: build-time `APP_VERSION` (git describe via `./make-version.sh` / Docker build arg, default `dev`) + `GIT_COMMIT`; public `GET /api/version/` (Cache-Control no-store, 405 on non-GET) and muted SPA nav/footer tag; git tags are the single source, `package.json` not used for display.
- Out of scope v1: real payment processing, general operator console (only two superuser carve-outs: plans, controllers), public networks, telemetry/MQTT, config-file download, headscale, `/active` endpoint.
- Invite/verification email uses Django `send_mail` with env-driven SMTP (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_BACKEND`, `DEFAULT_FROM_EMAIL`; console backend when unset in DEBUG). Stack includes optional `mailpit` profile for QA; production uses external relay env.
- OIDC: single provider configured from env (`OIDC_RP_CLIENT_ID`, `OIDC_RP_CLIENT_SECRET`, `OIDC_OP_*`); provider list endpoint returns one entry or empty. Multi-provider selection out of scope v1.

## §I Interact

Surfaces:
- SPA at `/` on own domain: login, signup, plan picker, org completion (social), invite accept page.
- Nav: Dashboard, Networks, Devices, Members (org users + invites), Settings (plan, profile), superuser-only Admin (Plans, Controllers, Organizations).
- Auth endpoints:
  - `GET /login/` → HTML containing `csrfmiddlewaretoken`; `POST /login/` `{username(email), password}` → session cookie + `{user}` JSON.
  - `POST /logout/` → clears session.
  - `GET /api/me/` → user, org, role, plan + limits + usage, permission block + denial reasons; valid for orgless users/superusers.
  - `POST /api/auth/signup/` `{email, password, name, org_name, plan_id}` → creates org + owner; sends verification link.
  - `POST /api/auth/verify-email/` `{token}` → marks email verified.
  - GET `/api/auth/providers/` → `{providers: [...]}` from env.
  - `POST /api/auth/complete-signup/` `{org_name, plan_id}` → authenticated orgless user (social signup) creates org as owner.
  - OIDC: `GET /oidc/authenticate/`, `GET /oidc/callback/` (mozilla-django-oidc + aud/iss subclass).
- Plans endpoints:
  - `GET /api/plans/` public read; `POST /api/plans/`; `GET/PUT/DELETE /api/plans/<id>/` superuser only.
  - `POST /api/organizations/plan/` `{plan_id}` owner downgrade-or-equal only.
  - `GET /api/admin/organizations/`; `POST /api/admin/organizations/<id>/plan/` `{plan_id}` superuser assign.
- Members/invites endpoints:
  - `GET /api/members/` org users; `PUT /api/members/<id>/role/`; `DELETE /api/members/<id>/`.
  - `GET /api/members/invites/`; `POST /api/members/invites/` `{email, role}`; `DELETE /api/members/invites/<id>/`.
  - `GET /api/invites/<token>/` public invite preview; `POST /api/invites/<token>/accept/` `{password, name}`.
- Controllers endpoints (superuser only): `GET/POST /api/controllers/`; `GET/PUT/DELETE /api/controllers/<id>/`.
- Networks/devices endpoints:
  - `GET /api/networks/`; `POST /api/networks/` `{name, description}`.
  - `GET /api/networks/<network_id>/` (includes `join_commands`); `PUT /api/networks/<network_id>/`; `DELETE /api/networks/<network_id>/`.
  - `GET /api/networks/<network_id>/devices/` (syncs controller members into pending rows); `POST .../devices/<member_id>/authorize/`; `POST .../devices/<member_id>/revoke/`; `DELETE .../devices/<member_id>/`.
  - `GET /api/summary/` org counts (members, online/offline, networks, devices).
- External: configured OIDC provider; SMTP for invites/verification; BackOne controller REST (ZeroTier-compatible).
- Django superuser bootstrap via `createsuperuser`.

## §R Research

| id | finding | source |
|----|---------|--------|
| R1 | Local controller member JSON has no online/lastSeen field: `authorized`, `activeBridge`, `ipAssignments`, `noAutoAssignIps`, `creationTime`, `revision`, `lastAuthorizedTime`, `lastDeauthorizedTime`, `lastAuthorizedCredential`, `vMajor/vMinor/vRev/vProto` only. | `zerotier/ZeroTierOne` `nonfree/controller/EmbeddedNetworkController.cpp:1423-1516`; `zerotier/zerotier-one-api-spec main.tsp:100-122` |
| R2 | `vMajor`/`vMinor`/`vRev`/`vProto` are written only when the node reports a config request — absent until the node has checked in. | `EmbeddedNetworkController.cpp:1939-1942` |
| R3 | Presence is derived: `GET /peer/<addr>` returns `paths[]` each with `active`, `lastSend`, `lastReceive`, `expired`, `preferred`; backone-manage treats ≥1 path as online. | `zerotier/ZeroTierOne` `service/README.md` /peer table; `backone-manage members/models.py:131-155,686-698` |
| R4 | `lastOnline`/`lastSeen` are ZeroTier **Central-only** fields; local controller has nothing equivalent. | `docs.zerotier.com/openapi/central/v1.json`; `sinamics/ztnet src/utils/memberStatus.ts` |
| R5 | Local controller keeps no member last-seen timestamp; it must be stored app-side. | `dec0dOS/zero-ui` issue #40; ZeroTier forum "controller only knows the last time the node checked in" |
| R6 | `/controller/network/<nwid>/active` not in current api-spec or controller source — do not call it. | `zerotier-one-api-spec main.tsp:112-190`; `EmbeddedNetworkController.cpp:1078-1080`; `ZeroTierOne#921` |
| R7 | `mozilla-django-oidc` 5.0.2 (2025-12-19) is a maintained provider-agnostic OIDC RP for Django; one backend/settings set per provider. | PyPI `mozilla-django-oidc 5.0.2`; `mozilla/mozilla-django-oidc` HISTORY.rst |
| R8 | `mozilla-django-oidc` decodes ID token with `options={"verify_aud": False}` and no issuer check; nonce (`OIDC_USE_NONCE`) and state are verified. | `mozilla-django-oidc` `mozilla_django_oidc/auth.py:144-145,209,285` |
| R9 | Authlib `OIDCClient` is the alternative (discovery-driven, multi-provider glue manual) — not chosen. | `docs.authlib.org/en/stable/oauth2/client/web/django.html` |

## §V Invariants

- V1. Every API call scopes data server-side by the authenticated user's org — zero cross-tenant leakage.
- V2. Role checks happen server-side on every write; UI gating is only a hint. Denial carries a machine-readable reason.
- V3. Plan limits (users/networks/devices/admins) enforced server-side before create; hit → 403 with reason, nothing created.
- V4. Only `owner` may change org plan, delete org, or manage admins; only superuser may manage plans and controllers.
- V5. Controller tokens never appear in any API response.
- V6. New network is private (`private: true` always sent to controller). No path creates a public network in v1.
- V7. Limit counts: admins limit counts owner + admins; users limit counts all org members (including owner) + pending non-expired invites.
- V8. Invite tokens single-use, expiring, org-scoped; accept grants the role stored on the invite.
- V9. Social login is email-verified or provider-verified; never links to an existing account on an unverified email.
- V10. Device authorization/revocation goes through the controller then DB, in one path mirroring backone-manage `Members.save()`/`delete()`.
- V11. Online means the controller reports ≥1 peer path for the member (`GET /peer/<addr>` `paths` non-empty); the code never reads a nonexistent controller `lastSeen` field and never calls `/controller/network/<nwid>/active`. `last_seen` is written only when online is observed, with server clock; a failed controller read leaves both values unchanged.
- V12. OIDC ID token is accepted only after signature, nonce, state, `aud` == client id, and `iss` == configured issuer all pass; any failure creates no session and no user.
- V13. Invite accept re-checks users/admins limits; over-limit accept fails 403 + reason and creates no user.
- V14. An org always retains at least one owner; demoting or deleting the last owner is refused 409.
- V15. Controller token is write-only: never returned in any response (only `has_token`); editing with a blank/missing token keeps the stored value.
- V16. Network create with zero configured controllers fails 409 `no_controller`, creating nothing. Controller deletion while networks reference it fails 409.
- V17. Superuser `/api/me/` is valid with no org (`is_superuser`, `org: null`); org-scoped endpoints return 403 for orgless users; `createsuperuser` bootstrap works without an org.
- V19. `/api/version/` is public, read-only (GET only), no-store, returns `{version, commit}` from build-env values; untagged/unknown builds return `dev`/`unknown` without error; SPA displays the same build values as muted text, never blocking or requiring auth.
- V18. A social login auto-links to an existing account only when both `User.email_verified` and the provider's verified-email claim are true; otherwise 403 and no session. Password signup sets `email_verified=False` until the verification token is accepted.

## §T Tasks

| id | status | task | cites |
|----|--------|------|-------|
| T1 | x | Django scaffold: project, `accounts`/`orgs`/`plans`/`controllers`/`networks`/`devices` apps, settings, DB | |
| T2 | x | Models: Org, User (org FK, role), Invite, Plan, Controller, Network, Member/Device + migrations | V7 |
| T3 | x | Auth: login/logout/signup FBV, cross-domain session+CSRF settings, social login via `mozilla-django-oidc` 5.0.2 + aud/iss subclass + callback + account link | V2,V9,V12 |
| T4 | x | RBAC + plan-limit checks module with denial reasons; `/api/me/` capability block | V2,V3,V4,V7 |
| T5 | x | Invite flow: create/send email, accept page, role grant, expiry/single-use | V8 |
| T6 | x | Controller client (ZeroTier-compatible REST) + Controller model; token server-side only | V5 |
| T7 | x | Superuser plans CRUD API + org plan switch; owner self-serve plan change | V4 |
| T8 | x | Superuser controllers CRUD API/screen | V4,V5 |
| T9 | x | Networks CRUD API: private enqueue on controller, first-controller assignment, org-scoped | V1,V6 |
| T10 | x | Devices API/UI: install/join command per OS, pending list, authorize/revoke via controller | V10 |
| T11 | x | Presence poller: derive online from controller `GET /peer/<addr>` paths, write `last_seen` on observation; dashboard summary reads DB | V1,V11 |
| T12 | x | Nuxt 4 SPA scaffold: ssr false, routing, auth guard, API client with CSRF/cross-origin credentials | |
| T13 | x | SPA pages: login/signup/plan pick/invite accept | |
| T14 | x | SPA pages: dashboard, networks, devices (command copy, authorize/revoke), org members/invites | |
| T15 | x | SPA pages: settings (plan change), Admin plans + controllers (superuser-gated) | V4 |
| T16 | x | Docker: backend container + frontend static nginx container; CORS/CSRF env config | |
| T17 | x | Tests: multi-tenant isolation, role gates, limit gates, invite accept re-check, last-owner guard, write-only controller token, zero-controller 409, orgless superuser /me, private-only network | V1,V2,V3,V6,V7,V8,V13,V14,V15,V16,V17,V18 |
| T19 | x | Build version surfacing: `/api/version/` public no-store endpoint + muted SPA nav/footer `<VersionTag>`; `APP_VERSION`/`GIT_COMMIT` Docker build args from `./make-version.sh` (git describe) with dev fallback | V19 |
| T20 | x | Full stack: backend healthcheck + poller service (loop `poll_presence`) + backup service (`prodrigestivill/postgres-backup-local` to `/data/db/postgresdb/backone-control/backup`, `SCHEDULE`/retention env); `postgres`+`backup` pinned to `server5.saltis.id`, host bind mounts `/data/db/postgresdb/backone-control/{data,backup} + optional `mailpit` profile + all SMTP env passthrough | V11, §C |
| T18 | x | Deploy on Docker Swarm behind existing Traefik (`traefik-net`): frontend router Host|`control.backone.cloud` + label `id.proit.routing=mvnet`, same-host nginx proxy for Django paths, Postgres service, backend entrypoint waits DB + migrates, images env-overridable | §C |

## §B Bugs

| id | date | cause | fix |
|----|------|-------|-----|
