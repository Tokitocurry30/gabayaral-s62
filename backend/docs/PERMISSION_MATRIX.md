# GabayAral Permission Matrix
Version: S6.1 working evidence matrix
Status: Source- and test-informed; not a declaration that all permissions are complete.

## 1. Official roles

| Role | Scope | Evidence / current status |
|---|---|---|
| PLATFORM_ADMIN | Platform | Active database role assignment checked by platform permission helpers. |
| PLATFORM_DEVELOPER | Platform | Separate active database role assignment; does not inherit Platform Admin access. |
| SCHOOL_ADMIN | School | Active school membership and active role assignment are used for workspace entry. General School Admin resource authorization and invitations remain fail-closed/incomplete. |
| TEACHER | School | Active membership and active role assignment are used for workspace entry. |
| STUDENT | School | Active membership and active role assignment are used for workspace entry. |
| PARENT | School | Active membership and active role assignment are used for workspace entry. |

Senior Platform Administrator is an attribute of PLATFORM_ADMIN, not a seventh role.

## 2. School context rules
- School roles require an active school membership and active role assignment.
- School roles require a selected active school context for their workspace.
- A user may hold more than one role; each role is checked independently.
- Platform roles do not require school membership.
- Selecting a school changes context only and does not grant permissions.
- Suspended or inactive memberships must not grant workspace access.
- Revoked role assignments must block access, including in an existing session.

## 3. Verified platform checks
Platform permission helpers check that the user is authenticated and active,
then look for the corresponding active PlatformRoleAssignment.
Senior platform access additionally checks the is_senior attribute on the
PLATFORM_ADMIN assignment.

## 4. Verified workspace checks
Workspace entry checks authentication, active user status, role validity,
environment restrictions, and the applicable school membership/role
assignment or platform assignment.

The S6.1 workspace database and entry tests cover the six-role matrix,
dual-role behavior, school selection, revocation, suspended membership,
and denied access.

## 5. Explicit limitations
- General school-resource permission enforcement is not complete.
  The school permission blueprint fails closed.
- School Admin-specific authorization and invitation functionality remain
  fail-closed/incomplete where the source explicitly denies access.
- Dashboard pages are previews and must not be represented as live,
  fully operational dashboards.
- Other workflows, including guardian verification and platform recovery
  or restoration, have their own role-specific checks. Their presence does
  not establish that all application permissions are complete.
- Frontend-provided role values are not trusted as authorization evidence.

## 6. Release rule
Do not enable production access or change real-user permissions based only
on this matrix. Complete the approved authorization work, review the
remaining acceptance tests, and obtain the required owner approvals.
