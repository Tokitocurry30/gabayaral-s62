## S5R.6D — Historical Security Review Disposition

**Date:** December 5, 2026
**Decision authority:** Frontend-side reviewer
**Review artifact:** Historical Security Review v1.0
**Decision:** ACCEPT WITH CONDITIONS
**Phase status:** IN REVIEW

### Accepted Evidence

- 263 historical findings assessed.
- 225 exact current-content mappings.
- Seven outer archives and eight nested ZIP archives assessed.
- No genuine historical credential exposure established.
- Historical exposure and scanner limitations documented.

### Binding Conditions

1. All seven historical archives must remain local-preservation-only.
2. Provisional and unresolved classifications, particularly HS-00262, must be retained.
3. Future distribution requires a separately reviewed package.
4. Fresh source parity and regression verification are required before source freeze.
5. Historical exposure limitations must remain documented.

### Authorization Boundaries

No unrestricted security clearance, source freeze, application source modifications, credential remediation, cleanup, Git staging, commits, pushes, migrations, or live API activation are authorized.

S5R.6E and S6.1 remain unauthorized.

### Next Action

Joint resolution of remaining API contract decisions, beginning with CR-S6.1-002.

**Overall status: IN REVIEW.**



## CR-S6.1-010 — Password Policy and Terms Consent

**Date:** December 5, 2026
**Checkpoint:** S5R.6D
**Reviewed revision:** v1.0
**Frontend disposition:** ACCEPTED WITH CONDITIONS
**Backend disposition:** ACCEPTED WITH CONDITIONS
**Joint owner confirmation:** PENDING

### Accepted Policy

- Minimum 12-character requirement for newly established passwords.
- Retain all four existing Django password validators.
- Backend-authoritative password validation.
- Preserve existing eligible passwords and account access.
- No forced password resets or mass account deactivation.

### Binding Conditions

- Audit all real account-creation and password-setting pathways before implementation.
- Include account managers, administrative functions and management commands.
- Assess test fixtures and non-production demo accounts separately.
- Defer mandatory Terms and Conditions consent for MVP, subject to institutional and applicable legal requirements.
- Do not fabricate or retrospectively record consent.
- Preserve applicable privacy notices and guardian authorization requirements.
- Block registration release if mandatory consent is required but not implemented and tested.
- Keep future consent architecture outside the current implementation scope.
- Resolve CR-S6.1-003 separately.

### Acceptance Testing

All 30 acceptance tests remain PROPOSED_NOT_RUN.

### Authorization

No source modifications, database changes, migrations, API activation, permission assignments, Git operations or source freeze are authorized.

**Overall status: IN REVIEW.**


# S5R.6E — Consolidated final decision record (2026-12-05)
Date: 2026-12-05. Source: both-owner consolidated confirmations and Frontend conditional authorization; final baseline signatures pending.

## Accepted decisions
### CR-S5R.6-001 — Source freeze
CONDITIONALLY AUTHORIZED; NOT EFFECTIVE
Fresh candidate parity both sides; resolve deviations; isolated regression; security and inventory conditions preserved; separate explicit joint freeze authorization. No execution now. Final exact archive baseline, documentation and exclusions accepted conditionally; explicit both-owner confirmation still required.

### CR-S5R.6-002 — Same-origin hosting
JOINTLY ACCEPTED WITH CONDITIONS
Use one Django origin http://127.0.0.1:8000 in development; reviewed allowlist of public pages/assets only; API/admin routes before frontend mounts; deny repository, private files, traversal, symlink escapes, archives and uploads. No CORS/CSRF relaxation.

### CR-S6.1-001 — Duplicate CSRF route
JOINTLY ACCEPTED WITH CONDITIONS
Remove redundant identical declaration only in authorized implementation; verify resolve/reverse, cookie/token and login rotation.

### CR-S6.1-002 — Dual-role policy
JOINTLY ACCEPTED
Preserve v1.2.1 and 28 unexecuted tests; explicit chooser, independent role/school/resource authorization, no navigation precedence; issue-specific precedence separate.

### CR-S6.1-003 — Registration and verification
JOINTLY ACCEPTED WITH CONDITIONS
Exact three-field registration (first_name, last_name, email); reject unexpected fields; generic duplicate 202; no automatic activation at registration, roles, or login after verification; no creation/delivery claims. Separate first/last name UI; move passwords to verification and pathway fields to onboarding. Audit all real creation paths and verify case-insensitive uniqueness and concurrent registration across them before release. If database enforcement needs migration, separate CR and approval required.

### CR-S6.1-004 — Onboarding envelopes
JOINTLY ACCEPTED WITH CONDITIONS
All onboarding separate from public registration. Retain existing four candidate write contracts and school-registration status GET; only legitimate verified/authorized workflows may establish assignments. Parent section-code submission remains disabled until legitimate section_enrollment_id lookup/selection is approved. No guessed identifiers, automatic roles from registration, simulated approvals or generic 202 interpreted as approval.

### CR-S6.1-005 — Shared API/session client
JOINTLY ACCEPTED WITH CONDITIONS
One shared same-origin session client and page guard, six role logout controls; obtain CSRF before unsafe requests and refresh after login; 401 clear presentation and login; 403 deny without replay; 409 refresh; 404 unavailable; robust non-JSON errors; no passwords/tokens/authority in browser storage.

### CR-S6.1-006 — Session policy
JOINTLY ACCEPTED WITH CONDITIONS
Set browser-close cookie and explicit 1209600-second server expiry with no save-every-request/sliding renewal on reads; do not claim absolute lifetime if session writes renew expiry. No custom idle timeout in MVP; browser restoration caveat; no Remember Me. Effective settings and expiry behavior must be verified; if absolute cap required separate design.

### CR-S6.1-007 — Verification delivery
JOINTLY ACCEPTED WITH CONDITIONS
Retain Django MAILERS console in development; isolated locmem/on_commit tests; one-hour token expiry, 60-second creation cooldown, generic 202 not delivery proof; no token/password logs outside explicitly isolated local console; SMTP/provider config, abuse controls and external delivery evidence required before real-user registration release.

### CR-S6.1-008 — Recovery and account status
JOINTLY ACCEPTED WITH CONDITIONS
Preserve only eligible existing accounts; no mass deactivation, forced resets or retroactive verification. Private owner review must establish account provenance, legitimate ownership, account status and suspension/revocation history, current authorized assignments and applicable verification requirements; classify eligible, restricted or unresolved with rationale. Privileged legacy accounts require individual review and explicit owner confirmation of each role/scope. Unresolved accounts must not receive newly approved login or privileged access solely on is_active; agree safe restricted/recovery handling separately before release, without changing current records now. Pending inactive registrations cannot log in; retain verified onboarding guards. Unsupported public recovery remains disabled. No identifiers in shared review.

### CR-S6.1-009 — School context
JOINTLY ACCEPTED WITH CONDITIONS
School roles exclusively SCHOOL_ADMIN, TEACHER, STUDENT, PARENT from GET /api/auth/schools/; platform roles exclusively PLATFORM_ADMIN, PLATFORM_DEVELOPER from GET /api/platform/me/. One chooser may display both groups separately. No role from browser storage or URL. POST /api/auth/select-school/ changes school context only, never role or permissions. Exclude inactive assignments and empty role arrays; revalidate stale context; fail closed; preserve prior valid context on failed selection. Independent endpoint membership/role/resource/scope checks; platform roles do not confer school membership. Keep CR-S6.1-002 unchanged.

### CR-S6.1-010 — Password and terms
JOINTLY ACCEPTED WITH CONDITIONS
12-character new usable passwords, all four validators; real password-setting audit incl manager/admin/commands; existing eligible passwords preserved; terms deferral conditional on institutional/legal requirements; preserve privacy/guardian duties; 30 unexecuted tests.

### CR-S5R.6-003 — Shared documentation
JOINTLY ACCEPTED WITH CONDITIONS
Use one jointly owned versioned contract/master registry, retain original mappings and decision history; apply only approved deltas. v1.1 draft annex is not authoritative until both owners approve; all 15 live_enabled NO.

### CR-S5R.6-004 — Remaining scope
JOINTLY ACCEPTED WITH CONDITIONS
Defer unresolved ERD/governance/historical-access and unsupported operations from enabled MVP scope; preserve six roles and all security constraints; no implied acceptance of missing models or mappings; document exceptions and separately authorize future scope.

## Technical and preservation record
Historical security acceptance with conditions: 263 assessment routes, 225 exact mappings; HS-00262 and all provisional/unresolved classifications retained. Prior exposure unknown; remote/unreachable and binary coverage limitations remain. Seven historical archives and eight nested ZIPs local preservation only; future distribution requires separate review. No unrestricted clearance.
S5R.6D accepted: 375/375 parity, Frontend archive match, 402/402 existing regression, zero failures/errors, exit 0, 109.228 seconds, zero pending migrations/model drift; existing isolated test DB reused with creation/migration/teardown disabled. 127 proposed acceptance test records remain PROPOSED_NOT_RUN.
S5R.6E readiness inventory accepted with conditions: 21 modified tracked, 320 untracked, 31 ignored status entries; 9866 enumerated ignored files. Four unusual artifacts, two additional documentation artifacts, both private .env files, historical archives, caches, venv, documentation worktree and all noncandidate material preserved/excluded. No Git mutations. Inventory is prior accepted snapshot, not a new repository-wide inventory.
Backend baseline: fcbab332422d6702f4a6c142a89f2fb041da362861e63542affc6f46b8a34c8a
Frontend baseline: ad1e7cc488713ed64c5c2d54b45d680c680ca50e1ea6c6c34c456b406d1d344b
Git HEAD 44b5f12dc019cef2df92835e4250f731319abc48 is context only, not frozen source.
## Conditional authorization
Source freeze not effective until documentation, manifest, exclusions and explicit both-owner baseline confirmation complete. S6.1 local development/test only after effective freeze and both-owner confirmation. Scope: shared client/session, CSRF, login/logout, identity/workspaces, registration/verification/resend, guards and browser tests. No production operations, migrations, real-user permission changes, external email activation or deployment. Routine internal decisions delegated only after S6.1 begins; breaking API, role/permission, schema/migrations, security controls, external providers, irreversible operations and production release require owner approval. Report at 50%, 75%, 90%. No reopening accepted policy decisions.
Overall project IN REVIEW. Final both-owner frozen-baseline confirmation PENDING.



## S5R.6E final acceptance and S6.1 commencement
Both-owner confirmation: COMPLETE. Source freeze: EFFECTIVE. S5R.6E: ACCEPTED.
Frozen Backend and Frontend archive hashes remain unchanged; Git HEAD is not the frozen snapshot.
S6.1: AUTHORIZED; implementation STARTED on backend/s6.1-authentication-integration (local development/test only).
First task: CR-S6.1-001 duplicate CSRF route removed; targeted route test added; execution pending.
127 acceptance test records remain PROPOSED_NOT_RUN. Existing 402/402 is historical baseline evidence.
All 14 accepted decisions and preservation/release conditions remain binding. No production deployment, external email, unapproved migrations or real-user permission changes. Progress reports at 50%, 75%, 90%. Overall IN REVIEW.

## S6.1 Documentation and Test Status — 2026-12-09

The following S6.1 documentation files have been created in backend/docs:
- API_CONTRACT.md
- PERMISSION_MATRIX.md
- TEST_RESULTS.md

Latest developer-reported local test results:
- Full regression: 435 tests passed.
- Targeted S6.1 suite: 48 tests passed.

These test results do not constitute completion of the 127 proposed acceptance test records, which remain PROPOSED_NOT_RUN. They also do not establish production readiness, complete frontend end-to-end integration, physical implementation of the 65-entity schema, or completion of all school-resource authorization.

The last reported S6.1 milestone was 75%. No new percentage is certified by this entry. Source freeze remains effective and S5R.6E remains accepted. S6.1 remains limited to local development/testing. All previously accepted decisions and release conditions remain binding.

No production deployment, unapproved migrations, real-user permission changes, Git commits, or pushes are authorized by this entry.

## S6.1 Regression Evidence - 2026-12-09 08:08

The local full Django regression suite passed 442/442 tests in 69.119 seconds. Django system check reported no issues. The seven newly added email verification service tests passed and are included in the full regression result.

This result does not independently establish completion of the 127 proposed acceptance scenarios. Those records remain subject to evidence-based reconciliation. Existing source-freeze and S6.1 scope restrictions remain unchanged.
