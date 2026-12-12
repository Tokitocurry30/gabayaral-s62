# GabayAral — Backend Implementation Checklist

**Reference baseline:** Master Log v4.1  
**Current phase:** Authentication and authorization planning

## Phase 1 — Backend Foundation

- [x] Initialize Django project
- [x] Create six Django application modules
- [x] Configure PostgreSQL connection
- [x] Configure local environment variables
- [x] Create temporary global User model
- [ ] Confirm latest Django and PostgreSQL verification outputs

## Phase 2 — Database Design

- [x] Document multi-school identity requirements
- [x] Identify approved Grade Records Option B decision
- [ ] Obtain authoritative SQL DDL
- [ ] Obtain final Physical Data Dictionary
- [ ] Reconcile entity count and schema versions
- [ ] Approve Django model mappings
- [ ] Create and review migrations
- [ ] Apply migrations to development database

## Phase 3 — Authentication

- [x] Draft Authentication API Contract v0.1
- [ ] Approve authentication mechanism
- [ ] Approve endpoint names and payloads
- [ ] Approve registration and verification workflows
- [ ] Implement authentication endpoints
- [ ] Implement secure password recovery
- [ ] Test authentication workflows

## Phase 4 — Authorization

- [x] Draft Role Permission Matrix v0.1
- [ ] Approve permission matrix
- [ ] Implement school membership checks
- [ ] Implement school role checks
- [ ] Implement platform role checks
- [ ] Implement resource-level authorization
- [ ] Test unauthorized and cross-school requests

## Phase 5 — Frontend Integration

- [x] Obtain Frontend ZIP for review
- [ ] Approve API integration contract
- [ ] Connect authentication forms to Django
- [ ] Connect authorized school selector
- [ ] Replace demonstration data with Backend responses
- [ ] Test end-to-end workflows

## Phase 6 — Quality Assurance

- [ ] Unit tests
- [ ] Authentication security tests
- [ ] School isolation tests
- [ ] Permission tests
- [ ] Database integrity tests
- [ ] Integration tests
- [ ] Team review and sign-off

## Current Blockers

1. Authoritative SQL DDL has not been provided.
2. Final Physical Data Dictionary has not been provided.
3. Authentication API Contract requires team approval.
4. Permission matrix requires team approval.

## Next Milestone

Complete documentation review and obtain approval before implementing database models or authentication endpoints.
## S6.1 Status Addendum — 2026-12-09

### Completed / verified
- [x] S5R.6E source freeze accepted.
- [x] S6.1 local development/testing authorized.
- [x] Latest full regression: 435 tests passed.
- [x] Latest targeted S6.1 suite: 48 tests passed.
- [x] API_CONTRACT.md created.
- [x] PERMISSION_MATRIX.md created.
- [x] TEST_RESULTS.md created.

### Remaining
- [ ] Execute and reconcile the 127 proposed acceptance test records.
- [ ] Complete frontend/backend end-to-end verification.
- [ ] Confirm and implement the approved physical database schema through the proper review process.
- [ ] Complete remaining school-resource and School Admin authorization work.
- [ ] Configure and verify production email delivery and abuse controls.
- [ ] Complete documentation review and owner handoff.
- [ ] Verify release conditions before any production deployment.

This addendum does not authorize migrations, production activation, Git commits, or pushes.

## S6.1 Verification Correction — 2026-12-09

The earlier S6.1 addendum recorded 435/435 tests. This was superseded by the later full regression run:

- [x] Latest full regression: 442/442 tests passed.
- [x] Email verification service tests: 7/7 passed.
- [x] Django system check: passed.

The earlier 435-test result is retained as historical evidence. The 127 proposed acceptance scenarios remain subject to individual reconciliation; the 442-test result does not establish that all 127 have been separately executed.
