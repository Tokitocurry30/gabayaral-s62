# S6.2 local integration candidate — test evidence

Preparation used the uploaded source snapshot and its bundled Django 6.1.3 Python modules (not the user's private environment). An isolated SQLite test database, synthetic fixture accounts, and temporary local settings were used. PostgreSQL was not available in this environment. No external AI/email provider was contacted and no original user database was used. The test-only settings and fixture database are not distributed.

## Verified
- `manage.py check`: 0 issues.
- `manage.py makemigrations --check --dry-run`: No changes detected.
- Existing S6.1 suite (32) + new S6.2 tests (4) + selected existing onboarding, email verification, school/teacher and multischool tests (74): 110/110 passed, no failures. Final test runner reported 1.314 seconds in the isolated test environment. This is not the full project regression suite and not PostgreSQL acceptance.
- JavaScript syntax checks (Node): live-api.js, auth.js, school-admin-live.js passed.
- A real HTTP browser navigation attempt was blocked by the preparation environment (`ERR_BLOCKED_BY_ADMINISTRATOR`). A separate offline Chromium DOM test used actual HTML/JavaScript with an in-process Django test client and a disposable database; it did not use browser networking or external CSS/CDN. The following nine flows passed:
PASS offline UI login / role discovery against Django test client
PASS live dashboard data bindings
PASS grade create/edit/archive/restore UI and backend persistence
PASS section UI create
PASS subject UI create
PASS offering UI create
PASS teacher UI assignment
PASS teacher invitation UI create/revoke
PASS activity history and pending guardian empty state

## Not verified or still incomplete
- Normal browser HTTP session flow, network cookies/redirects, CDN styles/fonts, accessibility and mobile layout require local verification. Sign-up/verification/resend and all onboarding UI submit flows are implemented, but not individually covered by the offline UI run. The existing backend onboarding and email verification tests passed.
- Guardian approve/reject positive UI path, full invitation acceptance UI, assignment archive, and all academic edit/archive/restore variations were not individually exercised by the offline browser test. Guardian queue empty state was exercised. Backend authorization and existing business-rule tests remain authoritative.
- Existing direct teacher-assignment API rejects duplicate membership/offering pairs; it does not visibly enforce a universal one-active-teacher-per-offering rule in the inspected code. The UI filters out occupied offerings, but that is not a concurrency guarantee. Review this backend policy with the approved requirements before production. No new business rule was introduced.
- Invitation listing can mark expired invitations in the existing backend. The integrated invitation screen therefore is not strictly read-only. It does not send external invitation email; the one-time invitation code is shown only to the authorized admin.
- Lists with backend limits (invitation and guardian list 100, history 200) show the returned subset and total; searches on these screens are limited to loaded rows. Unknown statistics are not shown as zero.
- Five role frontend layouts are missing in the upload. School Admin additional screens, AI/EasyAccess, actual provider configuration, full PostgreSQL regression and production deployment remain incomplete. Production frontend guards intentionally remain disabled.
