# Presentation acceptance

The backend command is `python manage.py test --noinput` from `backend/` with a dedicated, disposable PostgreSQL instance and an isolated mailbox. The release rehearsal used a freshly initialized loopback PostgreSQL cluster. Django created and removed only its own test database. The browser harness separately checked `current_database()` before loading rollback-only fixtures.

| Check | Result and evidence |
|---|---|
| Full backend regression | 474 tests passed, including the presentation workflow and mocked HTTPS provider acceptance/failure. Django system checks passed. |
| Academic workflow | The School Administrator created the grade, section, subject and offering, assigned a teacher and enrolled a student. The teacher saw the roster, saved a hidden draft, published it, reviewed the submitted link, graded and released the score. The student and linked guardian saw 17/20; unreleased feedback stayed private. See `backend/tests/test_presentation_release.py`. |
| Account flow | Chrome submitted registration, activated the new account with its isolated mailbox token, then exercised login, selection/access and logout with each of the six roles. Protected requests after logout returned 401. The earlier Gmail Primary result used SMTP. Hosted Resend delivery remains open. |
| Frontend | Chrome loaded 86 guarded pages at 360, 768 and 1366 pixels. All 258 final loads had linked stylesheets, resolvable local links and no horizontal overflow or recorded JavaScript exception. The Developer migration-status request correctly required a grant. All 27 JavaScript files passed syntax checks. |
| API and permissions | All 269 distinct API patterns resolved to their registered view. The full backend suite covers role and school scope, guardian links, private downloads, session/CSRF controls and duplicate prevention. |
| Production profile | Synthetic Neon-style connection URL against the isolated database, Render hostname handling, Resend selection, private-upload gate, public login, readiness and protected-page denial passed locally. |
| Live release | Pending provider connection. Recheck signup and actual inbox arrival, select the intended school, perform the academic scenario with four separate sessions, confirm wrong-role denial and restart persistence, then sign out and repeat the protected-page request. |
