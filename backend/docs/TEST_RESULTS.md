# GabayAral Test Results
Version: S6.1 current local test record

## 1. Latest reported executions

| Test run | Result | Status |
|---|---:|---|
| Full regression: python -B manage.py test --keepdb --verbosity 1 | 435 tests passed | PASS |
| Targeted S6.1 suite: nine specified authentication, dashboard, frontend-hosting, policy, and workspace test modules | 48 tests passed | PASS |

Full regression runtime reported: 67.315 seconds.
Targeted S6.1 runtime reported: 5.028 seconds.
Django system checks reported no issues.
The targeted run reported no migrations to apply in its test database.

## 2. Interpretation
These results record the latest test executions reported by the developer.
They do not prove production readiness or complete end-to-end frontend
integration.

"No migrations to apply" means the test database had no pending migrations.
It does not prove that the planned physical 65-entity database schema
has been implemented.

## 3. Acceptance tests not yet executed
The consolidated S6.1 acceptance inventory contains 127 proposed test
records marked PROPOSED_NOT_RUN. These must not be counted as passed.

## 4. Known remaining verification
- Complete frontend/backend end-to-end browser verification.
- Review and execute the remaining approved acceptance tests.
- Verify the complete physical database schema against the approved
  data dictionary and ERD before any migration work.
- Complete remaining school-resource authorization and School Admin
  permission work.
- Verify production email provider configuration and delivery controls.
- Complete documentation, owner review, and release handoff.

## 5. Environment limitations
Testing was performed in local development/testing.
No production deployment or external email delivery is claimed.
No unapproved migrations, Git commits, or pushes are authorized by this report.

## 6. Evidence note
The 435-test and 48-test results are recorded from the developer's latest
reported terminal output. Retain the original terminal logs as supporting
evidence if formal audit evidence is required.

## S6.1 Regression Update - 2026-12-09 08:08

- Full Django regression suite: 442/442 PASS.
- Runtime: 69.119 seconds.
- Django system check: no issues.
- New email verification service tests: 7/7 PASS.
- The seven service tests are included in the 442-test full regression.
- PostgreSQL test database preserved.
- The 127 proposed acceptance records remain subject to individual coverage reconciliation.
- No production deployment, migrations, commits, or pushes performed.
