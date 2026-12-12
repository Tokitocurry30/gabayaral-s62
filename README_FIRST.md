# GabayAral — S6.2 local integration candidate

## Read this first
This is a separate, runnable source copy prepared from the uploaded GabayAral-APPDEV archive. It is not a production deployment and does not replace or commit your original work. The upload contained the backend and only the School Administrator/authentication frontend (including its nested Latest-Frontend ZIP); the other five role frontend folders were absent. They were not recreated or redesigned. Unsupported screens stay unavailable instead of running demo data. No hosting account, network deployment, real database migration, or Git operation was performed.

### What changed
- Real same-origin session login, logout, role/school discovery and selected-school handling. Registration sends only first name, last name and email; email verification establishes the password. Resend and authenticated onboarding forms call the existing teacher invitation, student/parent code, and school registration APIs. No client assigns its own role.
- Nine School Admin pages: dashboard, grade levels, sections, subject library, subject offerings, teacher directory/assignments, teacher invitations, management activity history, and referred guardian review. Academic create/edit/archive/restore actions follow the existing API rules. Teacher assignment and invitation actions remain server validated. The guardian approval form requires explicit identity verification and a reason. Some of these paths are implemented but not yet browser-verified; see TEST_EVIDENCE.md.
- Existing layout/styles preserved. Unsupported navigation is disabled. School Admin notices, additional archive/deactivation, school profile/setup, access code management, enrollment management, copy-subjects, teacher replacement, announcements and EasyAccess screens remain pending. No invented fields, fake statistics or client-side prototype mutations are enabled.
- Exact guarded frontend routes; development/testing only. Live pages load the reviewed same-origin modules, not the prototype school-admin.js. Requests with a stale selected-school header fail with HTTP 409; this is a context precondition, not a replacement for backend role checks. Session, CSRF and active membership enforcement remain intact.
- Configurable local frontend root via GABAYARAL_FRONTEND_ROOT. Four new regression tests. No model or migration changes.

## Windows setup (new folder, not the original repository)
1. Extract this ZIP into `Documents\GabayAral-Local-Integration-S62` so the new folder contains `backend`, `frontend` and this README. If your extraction tool creates an extra folder, adjust `$release` below.
2. Open PowerShell. Stop any existing local Django development server before starting this copy. Run the following, adjusting only the paths if necessary.

```powershell
$original = Join-Path $HOME "Documents\GabayAral-APPDEV\backend"
$release = Join-Path $HOME "Documents\GabayAral-Local-Integration-S62"
$backend = Join-Path $release "backend"
$python = Join-Path $original ".venv\Scripts\python.exe"
if (!(Test-Path -LiteralPath $python)) { throw "Original virtual environment not found." }
if (!(Test-Path -LiteralPath (Join-Path $backend "manage.py"))) { throw "Check release extraction path." }
if (!(Test-Path -LiteralPath (Join-Path $backend ".env"))) {
    Copy-Item -LiteralPath (Join-Path $original ".env") -Destination (Join-Path $backend ".env")
}
$env:GABAYARAL_FRONTEND_ROOT = Join-Path $release "frontend"
$env:GABAYARAL_ENVIRONMENT = "DEVELOPMENT"
Set-Location -LiteralPath $backend
& $python -B manage.py check
```

The `.env` copy stays on your own computer. It is not included in this ZIP. Verify privately that it points to your **local development PostgreSQL database** and not a production database. Do not paste its contents into chat. If the environment is wrong, stop. Existing local database data is not copied or modified by this setup. No new migrations are included. For safe regression testing, ensure the `test_...` database is dedicated to tests only.

3. Run the targeted PostgreSQL acceptance suite using the same environment and terminal:

```powershell
& $python -B manage.py test tests.test_s61_dashboard_guards tests.test_s61_frontend_hosting tests.test_s61_workspace_entry tests.test_s61_workspace_database tests.test_s61_policy tests.test_s61_manager_password tests.test_s62_live_integration tests.test_onboarding_integration tests.test_role_onboarding tests.test_email_verification_service academics.test_school_teacher_s52 academics.test_multischool_s55 --keepdb --verbosity 1
```

4. If the tests pass, start the local server:

```powershell
& $python -B manage.py runserver 127.0.0.1:8000
```

Open http://127.0.0.1:8000/pages/auth/login.html. Use an existing authorized development School Admin test account; this release creates no real user or role. If you sign up, local email verification tokens are sent to the configured development mail backend (normally the console). Use only synthetic test accounts and records during acceptance testing. Keep credentials and tokens private.

## Acceptance checklist
- Sign in, choose the authorized school/role, open the workspace and dashboard.
- Verify real school counts; add a disposable grade, section, subject and offering. Verify edit, archive/restore rules, persistence after reload and management history. Test teacher invitation generation/revocation with synthetic accounts only.
- Verify permissions and school switching, and direct protected URLs after logout. Verify browser errors, real CSS layout, and empty/error states. The browser network test could not run in the preparation environment; offline DOM tests are not a substitute for this local run.
- Use the existing Django PostgreSQL configuration. Do not migrate, reset or delete an existing database merely to apply this candidate. If any test fails, retain the original work and send only sanitized error/test output.

## Next inputs and remaining work
Provide the approved frontend source folders for Teacher, Student, Parent, Platform Admin and Platform Developer together. Remaining School Admin management screens, AI/EasyAccess, full six-role workflows, production configuration, full PostgreSQL regression, browser acceptance and real email/provider integration still need completion. The source was not deployed to free hosting. Production hosting remains a separate explicitly authorized step. Review CHANGE_MANIFEST.txt for the exact changes and TEST_EVIDENCE.md for limitations.
