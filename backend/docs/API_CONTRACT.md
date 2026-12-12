# GabayAral API Contract
Version: S6.1 working contract
Status: Backend implementation reference — local development/testing only

## 1. Scope
This document records verified backend endpoints and their current behavior.
It does not authorize production deployment or imply that every application
workflow is complete.

Base URL: /api

Session authentication uses Django session cookies.
For unsafe requests, first call GET /api/auth/csrf/ and send the returned
csrfToken in the X-CSRFToken header. Keep same-origin credentials enabled.

## 2. Authentication endpoints

### GET /api/auth/csrf/
Returns a CSRF token.
Response: {"csrfToken":"<token>"}

### POST /api/auth/register/
Public registration. Accepts exactly:
{"first_name":"...","last_name":"...","email":"..."}

Success: HTTP 202
{"message":"If registration is eligible, verification instructions will be sent."}

The account is created inactive and pending verification. Public registration
does not accept roles, permissions, active status, or passwords.

### POST /api/auth/verify-email/
Request:
{"token":"...","password":"...","confirm_password":"..."}

Success: HTTP 200
{"message":"Email verified successfully. You may now log in.",
 "is_email_verified":true,"is_active":true}

Invalid or expired tokens are rejected. Passwords must match and pass the
configured password validators.

### POST /api/auth/resend-verification/
Request: {"email":"..."}

Success: HTTP 202
{"message":"If your account is eligible for verification, a verification email will be sent."}

The response does not confirm account existence or actual email delivery.

### POST /api/auth/login/
Request: {"email":"...","password":"..."}

Success: HTTP 200
{"message":"Login successful.","user":{
"id":1,"email":"...","first_name":"...","last_name":"..."}}

Missing credentials: HTTP 400.
Invalid credentials: HTTP 401.
Successful login clears the previous active school context.

### POST /api/auth/logout/
Authenticated success: HTTP 200
{"message":"Logout successful."}
Anonymous request: HTTP 401.

### GET /api/auth/me/
Returns the authenticated user's identity and active_school_id.
Anonymous request: HTTP 401.

### GET /api/auth/schools/
Returns the authenticated user's active school memberships and active
school-role assignments.
Anonymous request: HTTP 401.

### POST /api/auth/select-school/
Request: {"school_id":1}

Success: HTTP 200
{"message":"School selected successfully.","school_id":1,"roles":["..."]}

Invalid input: HTTP 400.
No active membership or active role: HTTP 403.
This changes the active school context; it does not grant a role.

## 3. School registration

### POST /api/schools/registration/
Requires an authenticated, active, verified requester.

Request:
{"school_name":"...","school_code":"...","registration_details":"..."}

Success: HTTP 201.
Duplicate school or pending school code: HTTP 409.

### GET /api/schools/registration/me/
Returns the authenticated requester's school registration records.

### GET /api/platform/admin/school-registrations/
Platform Admin only. Supports status filters ALL, PENDING, APPROVED,
and REJECTED. Returns up to 100 records.

### POST /api/platform/admin/school-registrations/<registration_id>/review/
Platform Admin only.

Request:
{"action":"APPROVE","reason":"..."}

Or:
{"action":"REJECT","reason":"..."}

Approval creates the school, an active SchoolMembership, and an active
SCHOOL_ADMIN role assignment for the requester, subject to eligibility
and conflict checks. Self-review is prohibited.

## 4. Platform identity
GET /api/platform/me/ provides platform-role context.
Platform roles are checked against active database role assignments.
PLATFORM_ADMIN and PLATFORM_DEVELOPER are distinct roles.
Senior Platform Administrator is an attribute of PLATFORM_ADMIN,
not a separate role.

## 5. Other mounted API areas
The URL configuration also mounts:
- /api/academics/
- /api/communications/
- /api/assessments/
- /api/guardians/
- /api/accessibility/
- /api/dashboard/
- /api/platform/

A mounted URL prefix does not establish that every planned endpoint or
workflow is implemented. Consult source views and tests before relying on
individual routes.

## 6. Security and implementation limits
- Session authentication and CSRF protection apply to unsafe session requests.
- School selection does not grant roles.
- Public registration cannot assign roles or activate accounts.
- Verification responses do not prove external email delivery.
- General school-resource authorization remains fail-closed where the
  authorization blueprint is not implemented.
- School Admin authorization and invitation functionality remain incomplete
  where source code explicitly denies access.
- Dashboard pages are development/test previews, not completed live dashboards.
- Do not treat historical v0.1 proposals or platform draft documents as
  authoritative implemented API contracts.

## 7. Environment and release limits
Verified in local development/testing only.
The development email backend is console-based.
Production SMTP/provider configuration, complete frontend end-to-end
verification, physical database schema implementation, and remaining
acceptance gates are not established by this contract.

## S6.2 local integration candidate
S6.2 local UI candidate: `/api/auth/*` and the existing School Admin/academic/guardian APIs are consumed by the version-marked local frontend. `X-GabayAral-School` is an optional stale-context precondition, not a grant of permission. Nine School Admin pages are served only after authorization in DEVELOPMENT/TESTING. Unknown or unsupported actions remain unavailable. See release TEST_EVIDENCE.md.
