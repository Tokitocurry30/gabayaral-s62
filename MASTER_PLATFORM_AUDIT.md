# GabayAral S6.2 platform audit

Baseline dated 2026-12-11. Percentages measure verified checklist coverage. Repeated requirements in different sections count in their own section. Unchecked items await implementation or sufficient evidence; a blank box alone does not establish a missing feature.

| Workstream | Verified | Partial | Blocked | Unverified | Verified % |
|---|---:|---:|---:|---:|---:|
| A. Development controls | 0/19 | 0 | 0 | 19 | 0.0% |
| B. Configuration and inventory | 14/32 | 16 | 0 | 2 | 43.8% |
| C. Authentication | 62/62 | 0 | 0 | 0 | 100.0% |
| D. School Admin | 80/80 | 0 | 0 | 0 | 100.0% |
| E. Teacher | 99/99 | 0 | 0 | 0 | 100.0% |
| F. Student | 77/77 | 0 | 0 | 0 | 100.0% |
| G. Guardian | 37/37 applicable (1 N/A) | 0 | 0 | 0 | 100.0% |
| H. Shared functionality | 36/36 | 0 | 0 | 0 | 100.0% |
| I. Security | 33/33 | 0 | 0 | 0 | 100.0% |
| J. Hosting | 41/65 | 12 | 12 | 0 | 63.1% |
| K. Testing | 78/80 | 2 | 0 | 0 | 97.5% |
| L. Release documentation | 0/13 | 0 | 0 | 13 | 0.0% |

Platform checklist coverage is 557/634 (87.9%) on the original denominator, or 557/633 (88.0%) excluding the conditional attendance item. Teacher coverage is 99/99 (100%). Configuration and inventory is 14/32 (43.8%).

## Evidence and limitations

### School Admin invitation delivery verification

The School Admin can opt into email when creating a Teacher invitation. The configured mailer receives the single-use code only after transaction commit, addressed solely to the normalized email on the saved invitation. Manual handoff remains available. The UI distinguishes mailer submission, deferred delivery and failure.

All 67 selected School Admin regression tests passed on verified PostgreSQL database `test_gabayaral_dev`. Synthetic invitations used an in-memory mailbox. Tests verified one message to the recorded address, no extra recipient, successful acceptance, replay denial, and no mail on rollback, duplicate creation or manual handoff. Django system checks and JavaScript syntax validation passed. External inbox delivery was outside the test scope.

School Admin coverage is 80/80 (100%). Platform coverage is 321/634 (50.6%), or 321/633 applicable items (50.7%).

### Earlier School Admin integration, 2026-12-11

All 20 original S6.1 navigation targets have guarded S6.2 pages. The ten additional live pages cover school profile, school setup, student enrollments, student and parent codes, copying subjects, teacher replacement, archives, accessibility preferences and workspace deactivation requests. Original pages supplied the headings and role styles; the newly integrated workflows use live form and directory panels.

| Checklist | Verification |
|---|---|
| D1–D2 | Synthetic School Admin credentials and selected-school session. PostgreSQL totals for students, teachers, grade levels, sections, subjects, offerings and enrollments matched fixtures. Chrome displayed the live dashboard, activity history, announcements and notifications. Profile name changes persisted; the school code stayed server-controlled. Foreign-school selectors, inactive schools and wrong roles were denied. |
| D3–D6 | Verified school-scoped CRUD, duplicate prevention, invalid subject codes, safe archiving and relationship preservation. Only unused offerings can change subject/section. A cross-school edit was denied and a linked offering returned 409. Chrome displayed actual placement counts and assigned teachers; the offering directory derives its roster from active subject enrollment records. Copy preview and confirmed copy passed. |
| D7 | Teacher invitation creation, one-time acceptance, wrong-account denial, membership/role and assignment provisioning, expiry and replay protection. Assignment replacement retires the prior assignment in one transaction and records the change. Teacher membership deactivation revoked Teacher dashboard access. Outbound invitation email remains blocked: automatic approval review rejected delivery of the single-use code to externally entered addresses without specific authorization for payload and destinations. Existing manual code handoff remains available. |
| D8 | Student admission via school-issued codes, students directory, section placement, subject enrollment and valid archive/restore ordering. Attempts to use a foreign student or archive a placement with active subject enrollments were denied. |
| D9–D10 | School Admin reviewed referred requests, approved only after identity confirmation, rejected a second request and verified the resulting guardian links. Management history returned responsible actors, actions and timestamps, denied Teacher access and rejected POST. |

65 regression tests passed. Additional rollback-only fixtures exercised administration workflows on PostgreSQL database `test_gabayaral_dev` after checking its connected name. Chrome loaded all 20 pages at 1280 × 850 and 390 × 844 without horizontal overflow after the teacher-replacement selector fix. Live profile updates, enrollment display, code generation, subject copying and saved text-size persistence passed. Workspace deactivation testing submitted a synthetic request for platform review and confirmed the school stayed active. External CDN rendering, pixel-level parity and production delivery were outside these checks.

School Admin coverage is 79/80 (98.8%). Platform verified coverage is 320/634 (50.5%) on the original denominator, or 320/633 applicable items (50.6%). This change requires no new database migration.

### Guardian integration, 2026-12-11

The nine original S6.1 Parent pages map to nine exact, guarded S6.2 pages. They use the Parent role stylesheet, original page headings and live content panels. The browser used local assets at 1280 × 850 and 390 × 844. Both sweeps loaded all nine pages without horizontal overflow. External CDN rendering and pixel-level parity were outside these checks.

| Checklist | Evidence |
|---|---|
| G1 | Public pending-account registration, verification and first-time Parent onboarding tests passed. A synthetic guardian authenticated and selected a school. Anonymous requests to all nine pages received 401, Teachers received 403 and the Parent received 200. Profile delivery, persistent accessibility preferences and logout were verified. |
| G2 | Chrome submitted a valid section-code and placement reference. A pending guardian saw their request and had no access to the child. Tests exercised invalid codes/references, duplicate requests, referred School Admin review, mandatory identity-verification confirmation, approval, rejection and retained request status. Two verified children were available to one guardian. |
| G3 | Dashboard delivery used the selected school, verified child links and authorized academic, announcement and notification APIs. Switching children changed the live academic results. The selected child persisted into Calendar through the sidebar. |
| G4 | Chrome displayed linked-child activities, submission status, subject progress, a released score and released feedback. Other-guardian denial, cross-school isolation, independent releases and correction withholding passed backend regressions. No attendance page, model or API was identified. The conditional attendance item is N/A. |
| G5 | The inbox delivered academic notifications and the browser marked them read. School bulletins appeared in Announcements, Dashboard and Notifications only when the School Admin included guardians. Previously published and default Student-only bulletins remain excluded. An explicit two-school test verified the audience boundary. Child announcement acknowledgments persisted as receipts; duplicate and unrelated acknowledgment tests passed. |

66 selected regression tests passed in isolated PostgreSQL. Additional browser and fixture checks verified the live workflows and role guards. No application database migration was run. Apply `communications.0011_guardian_bulletin_audience` and its dependencies before serving the updated application from another database.

Guardian coverage is 37/37 applicable checks (100%), with one conditional item outside scope. Platform verified coverage is 241/634 (38.0%) on the original denominator or 241/633 applicable items (38.1%).

### Student completion, 2026-12-11

**School-wide announcements (S7).** An authorized School Admin published from Chrome. A Student saw the bulletin on the dashboard and Announcements page and marked it read. Isolated PostgreSQL tests verified delivery without an active subject offering, independent read status per membership, denial of cross-school reads, and denial of publication by Teachers and Students.

**Released grade corrections (S6).** Students can open Released corrections for their own released grade or feedback. Tests exercised withheld corrections, intermediate drafts, independent score and feedback release, and another student's request. Chrome displayed the released score change from 15 to 19. The Student API returns only the field, previously released value, new released value and release time. Teacher reasons, staff identities and raw snapshots stay private. An additional isolated quiz test verified corrected feedback after re-release.

All 12 academic regression tests passed. The browser checked the Student workflows at 1280 × 850 and 390 × 844. Django system checks, migration consistency and both JavaScript syntax checks passed. Migration `communications.0010_school_bulletins` was applied only to `test_gabayaral_dev`. Apply it before serving the updated workspace against another database.

Student checklist coverage is 77/77 (100%). Platform checklist coverage is 204/634 (32.2%).

### Earlier Student browser and PostgreSQL verification, 2026-12-11

All twelve S6.1 Student navigation targets have exact S6.2 routes. All returned 401 for an anonymous request, 403 for the synthetic Teacher and 200 for the authorized Student. Chrome rendered live data at 1280 × 850 and 390 × 844 without horizontal overflow. The browser used local assets with external network requests blocked. The pages reuse the Student shell and role stylesheet with new live content panels. Pixel-level parity and external CDN rendering remain unmeasured.

| Evidence | Verified behavior |
|---|---|
| S1 | Role onboarding and email verification regressions passed. Synthetic Student credentials authenticated, selected the correct school and opened the dashboard. An unauthorized school selection was denied. Browser logout returned to login and the session check returned 401. |
| S2 | A seeded Grade 7 student in section A saw the enrolled Math offering, school and profile. Pending, overdue and submitted counts matched seeded records. Separate fixtures verified upcoming activities and quizzes, recent released grades and notifications. |
| S3 | A draft was absent from the activity and task lists. Its detail and checklist endpoints returned 404. The live activity exposed the published instructions, category, deadline, score, requirements, methods and status. The server rejected late and duplicate submissions. |
| S4 | Isolated fixtures covered legacy text, link and file submissions. Upload validation rejected an unsupported extension, an oversized file and an incorrect file signature. Private storage returned the original bytes and denied another Student access. This checks signatures and private delivery. Browser checks verified a receipt, timestamp, history and a revision response. Enrollment checks rejected submission to a foreign offering. |
| S5 | The quiz list excluded unpublished quizzes. Chrome started, saved, resumed and submitted an attempt. PostgreSQL checks covered time expiration, attempt limits, another Student's attempt, invalid option IDs, server scoring and release gates including future timestamps. |
| S6 | Independently released activity grades and feedback, released quiz results, another Student's exclusion and grade review submission/status passed. The browser showed a dated release timeline. The only correction-history endpoint returns Teacher snapshots and internal reasons. Historical Student-visible corrections need a disclosure contract. |
| S7 | The enrolled Student received a Teacher announcement and marked it read. The inbox reflected activity, quiz, grade and revision events. Chrome marked notifications read and verified the unread count became zero. The API scopes announcements through enrolled offerings. S6.1 contains a School Admin announcements page, but S6.2 has no verified school-wide publication/feed contract. |
| S8 | Chrome toggled and reloaded the personal checklist, saved text size across pages, displayed action confirmation and invalid-code errors, and exercised keyboard focus, Enter and Escape. A Student without the enrollment could not update the checklist. |

Django system checks and JavaScript syntax validation passed. The selected regression run passed 61 suite tests, including 10 academic workflow tests. Seven commit-sensitive verification test methods also passed using session-private PostgreSQL tables. The earlier email regression used the console mailer because the test configured the legacy setting. The corrected test uses the project's Django MAILERS setting and the in-memory outbox. All database checks used PostgreSQL database `test_gabayaral_dev` after checking its connected name. The initial broader test run included Django TransactionTestCase cleanup on this isolated database. Subsequent commit-sensitive checks used temporary tables to avoid a database flush.

Student coverage is 75/77 (97.4%). Platform coverage is 202/634 (31.9%).

**FR1. Default frontend delivery**

On 2026-12-11, the candidate and installed Django routes passed delivery checks. With `GABAYARAL_FRONTEND_ROOT` unset, `backend/config/frontend_views.py` selected the S6.2 project `frontend` directory. An explicit override took precedence in the root-selection check.

| Guarded Teacher page | HTTP | Scripts delivered in order |
|---|---:|---|
| My Offerings (`my-offerings.html`) | 200 | `live-api.js`, `layout.js`, `teacher-offerings-live.js` |
| My Students (`my-students.html`) | 200 | `live-api.js`, `layout.js`, `teacher-students-live.js` |
| Activities (`activities.html`) | 200 | `live-api.js`, `layout.js`, `teacher-activities-live.js` |
| Submissions (`submissions.html`) | 200 | `live-api.js`, `layout.js`, `teacher-submissions-live.js` |

All four routes requested the Teacher guard. All six distinct script URLs returned HTTP 200 and matched the S6.2 files byte for byte. Authorization was simulated and database connections were blocked. Platform-wide route and asset coverage remains partial.

- **A1** Current local audit: workspace and directories resolved, 297 Python files compiled in memory and scanned for literal $0, 12 JavaScript files passed node --check.
- **T1** Migration package PROGRESS_LOG.md / PROJECT_HANDOFF.md, Teacher Activities and Teacher Submissions delivery entries. Prior project-venv, Django system, route/bundle and isolated PostgreSQL checks. S6.2 frontend override was necessary in the audited process.
- **T2** Migration PROGRESS_LOG.md sections A and B: prior My Offerings/My Students roster and role checks. Detailed browser filter coverage is still open.
- **T3** Migration PROGRESS_LOG.md, Teacher Activities verification results and follow-up run; backend/assessments/test_academic_workflows_s53.py. Nine regressions passed; Chrome covered drafts, publication, enrolled-student visibility, filters, focus, logout and school isolation. These are historical results.
- **T4** Migration PROGRESS_LOG.md, Teacher Submissions & Revisions verification and follow-up; frontend/assets/js/teacher-submissions-live.js, backend/assessments/{activity_views,revision_views,download_views}. Chrome exercised versions, authorized/denied download, search, school isolation and legacy answers. Review and revision write actions disabled in the UI.
- **SA** TEST_EVIDENCE.md and backend/docs/TEST_RESULTS.md record historical results, including targeted SQLite/offline tests. Their scope differs from live PostgreSQL browser release acceptance.
- **MAIL** External delivery gate. Actual receipt, spam placement and verification/reset links in an authorized mailbox require delivery evidence. No mailbox or provider was contacted.
- **HOST** Hosted acceptance depends on a selected and configured deployment. No public deployment was performed or verified.

### R1. All-role frontend delivery audit

2026-12-11. The read-only audit used the default S6.2 frontend root, Django URL resolution and synthetic requests. Database connections were blocked. All six workspace entry routes and all 18 guarded HTML routes returned HTTP 401 for anonymous requests. Guarded page delivery was checked with successful authorization simulated.

| Surface | Registered HTML routes served | Local scripts in delivery order |
|---|---:|---|
| Landing | 2/2 | Both URLs served the landing page with `landing.js` and referenced external Bootstrap before it. |
| Authentication | 4/4 | `live-api.js`, `auth.js` |
| School Admin | 9/9 | `live-api.js`, `school-admin-live.js`, `layout.js` on the dashboard and eight pages |
| Teacher | 5/5 | `live-api.js`, `layout.js`, then `teacher-live.js`, `teacher-offerings-live.js`, `teacher-students-live.js`, `teacher-activities-live.js`, or `teacher-submissions-live.js` according to page |
| Student | 0/1 | Dashboard HTML and `student.css` missing |
| Parent / Guardian | 0/1 | Dashboard HTML and `parent.css` missing |
| Platform Admin | 0/1 | Dashboard HTML and `platform-admin.css` missing |
| Platform Developer | 0/1 | Dashboard HTML and `platform-developer.css` missing |

Django served 20/24 registered HTML routes (83.3%). On 19/23 registered static asset routes (82.6%), response bytes matched the S6.2 files. The four missing stylesheets returned HTTP 404. All 10 distinct local scripts used by delivered pages matched disk. External Bootstrap and Google Fonts availability and browser execution were outside this check.

The frontend route patterns in the mounted URL configuration had zero duplicate registrations. The public-file allowlist had zero duplicate entries. No delivered page repeated a script URL.

### Gaps found

- Each of the five delivered Teacher pages referenced 11 missing destinations under `pages/teacher/`: `activity-history`, `announcements`, `clearpost`, `easyaccess`, `grade-reviews`, `grades`, `guardian-requests`, `notifications`, `parent-acknowledgments`, `quizzes`, and `teacher-calendar` (all `.html`). Both routes and files were absent.
- Three auth pages existed without a route: `account-status.html`, `forgot-password.html`, and `reset-password.html`.
- Eleven School Admin pages existed without routes: `announcements`, `archives`, `copy-subjects`, `deactivation-request`, `easy-access`, `parent-codes`, `school-profile`, `school-setup`, `student-codes`, `student-enrollments`, and `teacher-replacement` (all `.html`). Their live integration remains unverified.
- Other unregistered files were `design-preview.html`, `index-f2-backup.html`, `layout-preview.html`, `assets/css/design-preview.css`, `assets/js/app.js`, and `assets/js/school-admin.js`. The delivered HTML and CSS reference scan found no missing dependency on these files.

### DP1. Guarded dashboard preview restoration, 2026-12-11

Student, Parent / Guardian, Platform Admin and Platform Developer each received their S6.1 dashboard HTML and role stylesheet at the existing S6.2 routes. All eight installed files matched the source backup. The four shared S6.2 stylesheets retained their original bytes.

| Installed check | Verified result |
|---|---|
| Guards | All four routes returned 401 anonymously, requested the expected role, propagated a simulated denial as 403 and served a simulated authorized preview with HTTP 200. Database connections were blocked. |
| Read-only previews | All four displayed the sample-content banner and inert dashboard wrapper, contained zero script tags and served a policy blocking scripts. |
| Stylesheets | Django served all four role stylesheets and all four shared stylesheets with the expected bytes. Each dashboard loaded its five local stylesheets in Chrome. |
| Desktop and mobile layout | All four previews rendered at 1440 x 900 and 390 x 844. All eight installed viewport checks showed content and no page-level horizontal overflow. External fonts and CDN styles were outside the local-asset browser check. |

The R1 inventory and this restoration together account for 24/24 registered HTML routes and 23/23 registered local static assets (100% each). These totals combine two runs. Outstanding navigation destinations and unregistered pages remain open. Live role workflows and record-backed authorization require separate acceptance evidence.

### TN1. Teacher Notifications browser acceptance, 2026-12-11

Chrome exercised the guarded `frontend/pages/teacher/notifications.html` page and `frontend/assets/js/teacher-notifications-live.js` against Django. PostgreSQL confirmed `test_gabayaral_dev` before synthetic fixture writes. The fixture transaction rolled back. The current Teacher inbox serves grade-review request notifications.

| Browser check | Observed result |
|---|---|
| Search and filters | Topbar search matched two records. Combining search with Read or Unread selected the corresponding record. Clear Filters restored all four. An unmatched directory search displayed the empty state. |
| Read actions and counts | School A started with three unread. An individual read reduced the count to two. Mark All as Read reduced it to zero and disabled the bulk button. |
| School isolation | The same Teacher switched to School B and saw only its one unread notification after the bulk action in A. Reading it reduced B to zero. Returning to A restored its four records, all read, with no B record visible. |

| Chrome viewport | S6.1 and S6.2 comparison using local stylesheets |
|---|---|
| Desktop, 1440 x 900 | Heading, stats, directory and filters retained their horizontal positions and widths. The live toolbar moved each down 40 px. Directory height changed from 1041 to 630 px with the synthetic dataset. |
| Mobile, 390 x 844 | The same four regions retained their horizontal positions and widths and moved down 40 px. Directory height changed from 1545 to 1087 px with the synthetic dataset. |

Neither viewport showed page-level horizontal overflow. External fonts and CDN styles were excluded from the comparison. Notifications closes one of the 11 Teacher navigation gaps identified in R1 (1/11, 9.1%). Ten targets remain. Shared cross-role notification acceptance remains open.

### TG1. Teacher Guardian Requests browser acceptance, 2026-12-11

Chrome exercised the read-only Teacher directory with two synthetic schools and five pending requests in PostgreSQL `test_gabayaral_dev`. The implementation uses `frontend/pages/teacher/guardian-requests.html` and `frontend/assets/js/teacher-guardian-requests-live.js`.

| Check | Verified result |
|---|---|
| Search and filters | Topbar search plus Pending selected the expected request. An unmatched directory search showed the empty state. Clear Filters restored both rows and All statuses. On Hold, Approved and Rejected were disabled. |
| Details | Details showed the selected guardian, relationship and grade level. Escape and the close control dismissed the dialog. |
| Disabled decisions | The verification controls and Submit Decision were disabled. Attempting to click Submit Decision produced zero guardian POSTs. All five synthetic requests were pending before rollback. |
| School and section isolation | The same Teacher switched A to B to A and saw two assigned requests, then one, then the original two. Each school's unassigned-section request stayed hidden. Details in B showed B's guardian. |

| Chrome viewport | Comparison with S6.1 using local stylesheets |
|---|---|
| Desktop, 1440 x 900 | Statistics, search and table kept their horizontal positions and widths. The live toolbar moved them 40 px lower. The heading box widened from 410 to 506 px. |
| Mobile, 390 x 844 | Statistics, search and table also moved down 40 px with their horizontal positions and widths preserved. Search began at 762 px and the table at 942 px. The table retained its 1050 px width. |

Neither viewport showed page-level horizontal overflow. Table height was 153 px with the live fixtures and 330 px with the original sample rows. External fonts and CDN styles were excluded. The fixture transaction rolled back.

Teacher Guardian Requests is the second of the 11 original Teacher navigation gaps integrated and browser-checked (2/11, 18.2%). Nine targets remain. This evidence strengthens existing Teacher school-switch and isolation checks. The checklist has no separate Teacher Guardian Requests directory item.

### TW2. Teacher workspace acceptance, 2026-12-11

All 16 Teacher page routes loaded in Chrome, including the 11 previously missing navigation targets. Chrome exercised synthetic records in the local PostgreSQL database test_gabayaral_dev. The test harness asserted the database identity before creating records and rolled back its fixture transactions. Browser tests used locally served stylesheets. These results cover the local Teacher checklist.

| Evidence | Observed results |
|---|---|
| Dashboard and isolation | Credential login reached the authorized school chooser, guarded entry and dashboard. The profile identified the signed-in Teacher and school. Dashboard class, student, ungraded submission and activity counts matched fixture values of 1, 2, 2 and 2. Notifications opened from the header. The menu contained only the two authorized schools. Switching to the empty school cleared the dashboard figures and grades directory. Profile-menu logout returned to login and subsequent guarded access returned 401. |
| Offerings and students | Chrome exercised offering search, status, roster Details, empty results, request failure and recovery. The student directory showed the assigned roster and supported search, combined grade/section/enrollment filters, clearing and Details. |
| Activities and revisions | Draft visibility and publication passed regression coverage. The file-only browser fixture retained a maximum of 37, category WRITTEN_ACTIVITY and its PDF requirement. December 2, 2030 at 23:59 in Asia/Manila persisted as 15:59 UTC. A separate link-only fixture notified exactly its two enrolled students. The browser requested a revision against the latest submission version, showed its instructions and deadline in history, and disabled a repeat request. PostgreSQL confirmed the version, deadline and student notification. Earlier T4 covers downloads and legacy submissions. |
| Grading | The browser rejected 21/20, accepted 17/20 with feedback, and released feedback and grade in separate actions. PostgreSQL confirmed independent release timestamps, student notifications and duplicate-grading denial (409). The earlier browser run verified correction with explicit withholding, grade history and review resolution. |
| Quizzes | Chrome created a draft with questions, choices and a correct answer, edited the draft, published it and opened results. A submitted synthetic attempt combined an auto-graded choice with a manually graded short answer. PostgreSQL confirmed 5 total points and released grade and feedback. API checks verified duration, attempt limit, points, availability, exact publication recipients, protected answer keys and denial for another Teacher or student. |
| Communications and other routes | Chrome published an announcement to an assigned offering, searched the directory and filtered its version-specific guardian acknowledgment roster. Notifications and Guardian Requests retain TN1/TG1 evidence. Management history and Details, private calendar creation/listing and isolation, and EasyAccess preference save/reload/reset passed targeted browser checks. |
| Layout and regressions | All 16 pages rendered at 1440 x 900 and 390 x 844, with no page-level horizontal overflow in the final 32 checks. A long dashboard profile name initially expanded the 390 px page to 470 px. Allowing the greeting to wrap resolved it. Django system checks passed. All 41 targeted tests passed in 18.350 seconds across academic workflows, quiz security, live delivery, dashboard guards, workspace membership, family workflows and parent security. |

**Remaining limitations.** External ClearPost AI drafting is disabled. Automatic approval review rejected enabling transmission of Teacher-entered prompts to an external AI service without specific approval for that provider and its data handling. Manual validation and publication were verified. Guardian decisions and the standalone Mark Reviewed action remain disabled. Grade reviews support the backend pending/resolved workflow; separate prototype follow-ups remain unavailable. The browser layout sweep measured rendered content and horizontal overflow. External CDN availability, pixel-level visual parity, production deployment and full multi-role acceptance remain outside these results.

## Next work by dependency

- **A** Standing engineering controls. A successful stage provides example evidence; compliance across the whole release requires review.
- **B** Teacher navigation gaps in R1 are closed. Review the remaining unregistered auth and School Admin pages. Verify migration consistency across every app.
- **C** Trace registration through verification, login, logout and password recovery. Establish provider/sender configuration and use an owner-authorized test mailbox for actual receipt.
- **D** Earlier School Admin evidence covers selected workflows. Verify the complete management operations and cross-school denials in a live browser.
- **E** The 99 Teacher checklist entries have local verification evidence. See TW2 for test scope, external AI approval and intentionally unavailable actions.
- **F** Academic API tests cover selected student operations. Audit the Student frontend and verify a complete student browser session.
- **G** Trace guardian onboarding, authorized linking and released-grade visibility for linked and unrelated children.
- **H** Verify notifications across roles and persistent private storage across hosted restarts. Audit shared UI beyond the accepted pages.
- **I** Run the complete multi-role security matrix and review session, rate-limit, upload and audit controls in the intended deployment configuration.
- **J** No hosted acceptance evidence identified. Confirm provider, HTTPS, persistent PostgreSQL/private media and email before a deployment rehearsal.
- **K** Run the full current backend suite, browser tests for each role and one continuous Admin-to-Guardian academic journey.
- **L** Assemble and verify the release documentation and final evidence bundle.

## Current repository inventory

### Frontend pages

- frontend/pages/auth/account-status.html
- frontend/pages/auth/email-verification.html
- frontend/pages/auth/forgot-password.html
- frontend/pages/auth/login.html
- frontend/pages/auth/reset-password.html
- frontend/pages/auth/signup.html
- frontend/pages/auth/verify-email.html
- frontend/pages/school-admin/activity-history.html
- frontend/pages/school-admin/announcements.html
- frontend/pages/school-admin/archives.html
- frontend/pages/school-admin/copy-subjects.html
- frontend/pages/school-admin/dashboard.html
- frontend/pages/school-admin/deactivation-request.html
- frontend/pages/school-admin/easy-access.html
- frontend/pages/school-admin/grade-levels.html
- frontend/pages/school-admin/guardian-requests.html
- frontend/pages/school-admin/parent-codes.html
- frontend/pages/school-admin/school-profile.html
- frontend/pages/school-admin/school-setup.html
- frontend/pages/school-admin/sections.html
- frontend/pages/school-admin/student-codes.html
- frontend/pages/school-admin/student-enrollments.html
- frontend/pages/school-admin/subject-library.html
- frontend/pages/school-admin/subject-offerings.html
- frontend/pages/school-admin/teacher-invitations.html
- frontend/pages/school-admin/teacher-replacement.html
- frontend/pages/school-admin/teachers.html
- frontend/pages/teacher/activities.html
- frontend/pages/teacher/dashboard.html
- frontend/pages/teacher/my-offerings.html
- frontend/pages/teacher/my-students.html
- frontend/pages/teacher/submissions.html

### Backend source, models, routes and tests


**academics**

Model declarations: GradeLevelSpace, Section, Subject, SubjectOffering, TeacherAssignment, StudentSectionEnrollment, StudentEnrollment, AccessCode, SchoolManagementHistory.

- backend/academics/urls.py - grade-levels/, sections/, subjects/, subject-offerings/, teacher-assignments/, teacher/my-classes/, section-enrollments/, subject-enrollments/, teacher/classes/<int:offering_id>/students/, student/my-subjects/, access-codes/, access-codes/<int:code_id>/change/, student/join-code/, parent/section-code/, management/history/, management/<str:resource_type>/, management/<str:resource_type>/<int:resource_id>/, copy-subjects/
- Test modules: test_multischool_s55.py, test_school_teacher_s52.py, tests.py

**accessibility**

Model declarations: AccessibilityPreference.

- backend/accessibility/urls.py - transform/, languages/, tts-test/, student/preferences/, student/preferences/reset/, parent/preferences/, parent/preferences/reset/
- Test modules: test_ai_integration_s37c.py, test_preferences_s37b.py, tests.py

**accounts**

Model declarations: User, PlatformRoleAssignment, EmailVerificationToken.

- backend/accounts/urls.py - csrf/, login/, logout/, me/, schools/, select-school/, school-admin/dashboard/, school-admin/users/, school-admin/users/invite/, school-admin/teacher-invitations/, school-admin/teacher-invitations/<int:invitation_id>/revoke/, teacher-invitations/accept/, school-admin/memberships/<int:membership_id>/status/, school-admin/overview/, register/, verify-email/, resend-verification/, student/profile/, student/change-password/, parent/profile/, parent/change-password/
- Test modules: test_cross_role_s51.py, test_session_integration_s5r5e5.py, tests.py

**assessments**

Model declarations: Activity, ActivitySubmission, ActivityGrade, Quiz, QuizVersion, QuizQuestion, QuizQuestionOption, QuizAttempt, QuizAnswer, QuizAnswerOption, StudentTaskChecklist, ActivityVersion, SubmissionVersion, SubmissionAttachment, RevisionRequest, GradeRecord, GradeRecordHistory, GradeReviewRequest.

- backend/assessments/urls.py - teacher/activities/, teacher/activities/<int:activity_id>/publish/, teacher/activities/<int:activity_id>/submissions/, teacher/submissions/<int:submission_id>/grade/, student/activities/, student/activities/<int:activity_id>/, student/activities/<int:activity_id>/submit/, student/my-tasks/, student/my-tasks/<int:activity_id>/checklist/, teacher/quizzes/, teacher/quizzes/<int:quiz_id>/, teacher/quizzes/<int:quiz_id>/publish/, student/quizzes/, student/quizzes/<int:version_id>/start/, student/quiz-attempts/, student/quiz-attempts/<int:attempt_id>/, student/quiz-attempts/<int:attempt_id>/submit/, teacher/quizzes/<int:quiz_id>/results/, teacher/quiz-attempts/<int:attempt_id>/, teacher/quiz-answers/<int:answer_id>/grade/, teacher/quiz-attempts/<int:attempt_id>/release/, attachments/<int:attachment_id>/download/, teacher/submissions/<int:submission_id>/revisions/, teacher/submissions/<int:submission_id>/history/, student/submissions/<int:submission_id>/history/, student/submissions/<int:submission_id>/revisions/<int:revision_id>/respond/, student/quiz-attempts/<int:attempt_id>/save/, student/quiz-attempts/recover/, teacher/submissions/<int:submission_id>/release/, student/my-grades/, student/grade-reviews/, teacher/grade-reviews/, teacher/grade-reviews/<int:review_id>/resolve/, teacher/grade-records/<int:grade_id>/correct/, teacher/grade-records/<int:grade_id>/history/
- Test modules: test_academic_workflows_s53.py, test_quiz_security_s34e.py, tests.py

**communications**

Model declarations: Announcement, AnnouncementVersion, AnnouncementTarget, AnnouncementRead, ParentAcknowledgment, NotificationEvent, Notification, PersonalCalendarEvent, SchoolAdminNotification.

- backend/communications/urls.py - teacher/announcements/, student/announcements/, student/announcements/<int:version_id>/read/, parent/children/<int:link_id>/dashboard/, parent/children/<int:link_id>/announcements/<int:version_id>/acknowledge/, teacher/announcements/<int:version_id>/acknowledgments/, notifications/, notifications/unread-count/, notifications/read-all/, notifications/<int:notification_id>/read/, student/announcements/<int:version_id>/, student/calendar/, student/calendar/personal/, student/calendar/personal/<int:event_id>/, teacher/notifications/, teacher/notifications/unread-count/, teacher/notifications/read-all/, teacher/notifications/<int:notification_id>/read/, parent/children/<int:link_id>/offerings/, parent/children/<int:link_id>/announcements/, parent/children/<int:link_id>/announcements/<int:version_id>/, parent/children/<int:link_id>/acknowledgments/, parent/children/<int:link_id>/grades/, parent/children/<int:link_id>/activities/, parent/children/<int:link_id>/calendar/, parent/notifications/, parent/notifications/unread-count/, parent/notifications/read-all/, parent/notifications/<int:notification_id>/read/, school-admin/notifications/, school-admin/notifications/unread-count/, school-admin/notifications/read-all/, school-admin/notifications/<int:notification_id>/read/
- Test modules: test_family_workflows_s54.py, test_parent_security_s48.py, tests.py

**config**

Model declarations: none in models.py.

- backend/config/urls.py - admin/, api/auth/, api/health/, api/academics/, api/communications/, api/assessments/, api/guardians/, api/accessibility/, api/dashboard/, api/platform/, api/schools/registration/, api/schools/registration/me/, api/platform/admin/school-registrations/, api/platform/admin/school-registrations/<int:registration_id>/review/

**dashboards**

Model declarations: none in models.py.

- backend/dashboards/urls.py - teacher/, student/, parent/
- Test modules: tests.py

**platform_ops**

Model declarations: GovernanceRequest, GovernanceHistory, TechnicalIssue, TechnicalIssueHistory, DeveloperAccessGrant, SecurityIncident, IncidentHistory, MaintenanceAnnouncement, MaintenanceHistory, BackupRecord, RecoveryRecord, RecoveryHistory, PlatformNoticeRead, PlatformRoleHistory, ConfigurationProposal, ConfigurationHistory, PlatformEventNotice, CodeChange, QualityAssuranceRecord, CodeChangeHistory, ReleaseCandidate, ReleaseHistory, RollbackRecord, RollbackHistory, IntegrationRecord, TechnicalMaintenanceRequest, TechnicalMaintenanceHistory, TechnicalDocument, TechnicalDocumentRevision, TechnicalDocumentHistory.

- backend/platform_ops/urls.py - admin/service-health/, admin/dashboard/, developer/dashboard/, admin/schools/, admin/accounts/, me/, school/workspace-requests/, developer/requests/, admin/requests/, admin/requests/<int:request_id>/review/, admin/requests/<int:request_id>/deactivate/, developer/requests/<int:request_id>/result/, admin/requests/<int:request_id>/history/, issues/, issues/<int:issue_id>/update/, admin/role-authorizations/, admin/schools/<int:school_id>/, admin/restoration-requests/, admin/access-grants/, developer/access-grants/, admin/access-grants/<int:grant_id>/revoke/, admin/audit-events/, admin/audit-events/export/, admin/audit-events/<str:event_id>/, admin/incidents/, admin/incidents/<int:incident_id>/, admin/incidents/<int:incident_id>/history/, admin/incidents/<int:incident_id>/<str:action>/, developer/vulnerabilities/, developer/vulnerabilities/<int:incident_id>/, developer/vulnerabilities/<int:incident_id>/<str:action>/, admin/settings/, admin/maintenance/, admin/maintenance/<int:notice_id>/, admin/maintenance/<int:notice_id>/history/, admin/maintenance/<int:notice_id>/<str:action>/, admin/backups/, developer/backups/, admin/recovery/, developer/recovery/, developer/recovery/<int:recovery_id>/plan/, admin/recovery/<int:recovery_id>/review/, developer/recovery/<int:recovery_id>/execute/, admin/role-authorizations/appoint-developer/, admin/role-authorizations/<int:assignment_id>/revoke/, admin/role-authorizations/<int:assignment_id>/history/, admin/role-authorizations/<int:assignment_id>/reactivate/, admin/restoration-requests/<int:request_id>/, admin/restoration-requests/<int:request_id>/review/, admin/restoration-requests/<int:request_id>/execute/, admin/restoration-requests/<int:request_id>/cancel/, developer/protected/audit-summary/, admin/settings/proposals/, admin/settings/proposals/<int:proposal_id>/review/, school/maintenance/, issues/<int:issue_id>/, issues/<int:issue_id>/assign/, issues/<int:issue_id>/history/, developer/code-changes/, developer/code-changes/<int:change_id>/, developer/code-changes/<int:change_id>/<str:action>/, admin/code-changes/, admin/code-changes/<int:change_id>/, admin/code-changes/<int:change_id>/<str:action>/, developer/releases/, developer/releases/<int:release_id>/, developer/releases/<int:release_id>/withdraw/, admin/releases/, admin/releases/<int:release_id>/, developer/deployments/, developer/deployments/<int:request_id>/, developer/deployments/<int:request_id>/validate/, developer/deployments/<int:request_id>/cancel/, admin/deployments/, admin/deployments/<int:request_id>/, admin/deployments/<int:request_id>/cancel/, developer/rollbacks/, developer/rollbacks/<int:rollback_id>/, developer/rollbacks/<int:rollback_id>/<str:action>/, admin/rollbacks/, admin/rollbacks/<int:rollback_id>/, admin/rollbacks/<int:rollback_id>/<str:action>/, developer/integrations/, admin/integrations/, developer/migrations/, admin/migrations/, developer/maintenance-requests/, developer/maintenance-requests/<int:maintenance_id>/, developer/maintenance-requests/<int:maintenance_id>/cancel/, admin/maintenance-requests/, admin/maintenance-requests/<int:maintenance_id>/, admin/maintenance-requests/<int:maintenance_id>/review/, admin/maintenance-requests/<int:maintenance_id>/cancel/, admin/recovery/<int:recovery_id>/, developer/recovery/<int:recovery_id>/, admin/recovery/<int:recovery_id>/validation-review/, developer/documentation/, developer/documentation/<int:document_id>/, developer/documentation/<int:document_id>/submit/, developer/documentation/<int:document_id>/revise/, admin/documentation/, admin/documentation/<int:document_id>/, admin/documentation/<int:document_id>/review/
- Test modules: test_access_grants_s5b4.py, test_account_s5b9.py, test_admin_health_s5b1.py, test_admin_revocation_s5b10a3.py, test_approval_freshness_s5r5e3.py, test_audit_completion_s5b10d.py, test_audit_s5b5.py, test_audit_technical_s5r5e1.py, test_configuration_s5b10e.py, test_dashboard_completion_s5b10h.py, test_database_maintenance_s5c7.py, test_deployments_s5c5.py, test_developer_dashboard_s5c2.py, test_documentation_s5c10.py, test_enforcement_s5b10c.py, test_event_notices_s5b10g.py, test_incident_completion_s5c8.py, test_incidents_s5b6.py, test_issues_s5c1.py, test_lifecycle_s5r5e2.py, test_local_backup_s5b10f.py, test_maintenance_s5b7.py, test_qa_s5c3.py, test_reactivation_s5b10a4.py, test_recovery_completion_s5c9.py, test_recovery_s5b8.py, test_releases_s5c4.py, test_restoration_completion_s5b10b.py, test_role_completion_s5b10a.py, test_rollbacks_s5c6.py, test_root_senior_s5b10a2.py, test_senior_authority_s5b2.py, test_technical_notice_coverage_s5r5e4.py, test_technical_notices_s5c11.py, test_workspace_restoration_s5b3.py, tests.py

**schools**

Model declarations: School, SchoolMembership, SchoolRoleAssignment, GuardianConnectionRequest, GuardianStudentLink, TeacherInvitation, TeacherInvitationOffering, GuardianRequestReferral, SchoolRegistrationRequest.

- backend/schools/guardian_urls.py - parent/connection-requests/, parent/children/, teacher/connection-requests/, teacher/connection-requests/<int:request_id>/review/, admin/connection-requests/, admin/connection-requests/<int:request_id>/review/, admin/connections/<int:link_id>/revoke/
- Test modules: tests.py

**tests**

Model declarations: none in models.py.

- Test modules: test_api_routing.py, test_auth_configuration.py, test_auth_contract.py, test_email_auth_design.py, test_email_verification_service.py, test_health_api.py, test_login_api.py, test_onboarding_integration.py, test_role_onboarding.py, test_s61_dashboard_guards.py, test_s61_frontend_hosting.py, test_s61_manager_password.py, test_s61_policy.py, test_s61_workspace_database.py, test_s61_workspace_entry.py, test_s62_live_integration.py, test_school_admin_dashboard.py, test_school_admin_permissions.py, test_school_user_invitation_api.py, test_school_user_validation.py, test_security_blueprint.py

## Source checks to carry forward

- Frontend delivery environment gates present: True.
- Accounts route literals: csrf/, login/, logout/, me/, schools/, select-school/, school-admin/dashboard/, school-admin/users/, school-admin/users/invite/, school-admin/teacher-invitations/, school-admin/teacher-invitations/<int:invitation_id>/revoke/, teacher-invitations/accept/, school-admin/memberships/<int:membership_id>/status/, school-admin/overview/, register/, verify-email/, resend-verification/, student/profile/, student/change-password/, parent/profile/, parent/change-password/
- Email-related setting names (values omitted): DEFAULT_FROM_EMAIL, EMAIL_VERIFICATION_TIMEOUT

## Master checklist

# GABAYARAL S6.2 — MASTER PLATFORM COMPLETION AND RELEASE CHECKLIST

## PROJECT OBJECTIVE

Complete the existing GabayAral S6.2 platform so that all five user categories work correctly:

1. Public visitors and authentication
2. School Administrator
3. Teacher
4. Student
5. Parent / Guardian

The application must be fully connected to the existing Django backend and PostgreSQL database.

The objective is to prepare a working, secure, presentable application that can be deployed to a suitable free hosting environment for demonstration.

Do not create a replacement project. Continue the existing S6.2 integration.

---

# A. STRICT DEVELOPMENT INSTRUCTIONS

These instructions must be followed throughout the project.

- [ ] Inspect the existing implementation before modifying any file.
- [ ] Identify existing models, API endpoints, frontend pages, JavaScript, permissions and tests.
- [ ] Preserve all working S6.2 functionality.
- [ ] Do not overwrite the original S6.1 frontend source.
- [ ] Do not create duplicate API endpoints or duplicate URL registrations.
- [ ] Do not create duplicate database models or migrations.
- [ ] Do not replace existing functionality with demonstration data.
- [ ] Do not invent backend endpoints.
- [ ] Do not assume an existing file is fully functional just because it exists.
- [ ] Do not mark a task complete without test evidence.
- [ ] Make backups before modifying important files.
- [ ] Use small, controlled implementation stages.
- [ ] Run relevant tests after every implementation stage.
- [ ] Preserve database records and existing relationships.
- [ ] Never run destructive database operations against the actual application database.
- [ ] Never expose passwords, API keys, SMTP credentials or secret keys.
- [ ] Never put credentials directly into source code.
- [ ] Do not introduce SMS integration unless explicitly required.
- [ ] Use the existing authentication and authorization architecture wherever possible.

## Progress reporting rules

Maintain this checklist throughout development.

Status definitions:

- [ ] Not started.
- [ ] Implemented but not completely verified.
- [ ] Implemented and verified.
- [ ] Blocked by a dependency, configuration or missing requirement.

For every completed task, record:
1. Files involved.
2. Implementation performed.
3. Tests executed.
4. Test results.
5. Remaining limitations.

Do not mark a task [x] merely because its file or route exists.

Do not stop after the audit. Proceed with the next safe implementation task automatically. Only stop when an external credential, irreversible operation, missing requirement or genuine security decision requires the owner's involvement.

---

# B. PROJECT STRUCTURE AND INTEGRATION AUDIT

## B1. Project configuration

- [x] Verify the authoritative S6.2 project directory. (A1)
- [x] Verify the backend directory. (A1)
- [x] Verify the release frontend directory. (A1)
- [x] Verify the Python virtual environment. (T1)
- [ ] Verify Django settings configuration.
- [x] Verify PostgreSQL connection settings. (T1)
- [x] Verify GABAYARAL_FRONTEND_ROOT. (T1, FR1)
- [x] Ensure the backend serves the S6.2 frontend, not the old S6.1 source. (FR1)
- [~] Verify all frontend asset paths. (T1, R1, DP1)
- [x] Verify all static assets. (R1, DP1: registered local static assets)
- [~] Verify all frontend page routes. (T1, R1, DP1)
- [x] Check for duplicate URL registrations. (R1, frontend scope)
- [x] Check for duplicate public asset registrations. (R1, frontend scope)
- [x] Check for accidental PowerShell replacement strings such as literal $0 in Python files. (A1)
- [x] Compile Python source files. (A1)
- [x] Validate JavaScript syntax. (A1)
- [x] Run Django system checks. (T1)
- [ ] Run migration consistency checks.

## B2. Existing functionality inventory

Audit all existing applications and their relationships.

- [~] Accounts (Inventory below)
- [~] Schools (Inventory below)
- [~] Academics (Inventory below)
- [~] Assessments (Inventory below)
- [~] Communications (Inventory below)
- [~] Accessibility (Inventory below)
- [~] Platform operations (Inventory below)
- [~] Authentication (Inventory below)
- [~] Notifications (Inventory below)
- [~] Enrollment (Inventory below)
- [~] Grades (Inventory below)
- [~] Submissions (Inventory below)
- [~] Quizzes (Inventory below)
- [~] Guardian relationships (Inventory below)

Identify missing implementations before adding anything new.

---

# C. COMPLETE AUTHENTICATION SYSTEM

Authentication must work consistently for every user role.

## C1. Registration

- [x] Registration form works. (Shared authentication acceptance)
- [x] Required fields are validated. (Shared authentication acceptance)
- [x] Email addresses are normalized. (Shared authentication acceptance)
- [x] Duplicate email registration is prevented. (Shared authentication acceptance)
- [x] Password requirements are enforced. (Shared authentication acceptance)
- [x] Passwords are securely hashed. (Shared authentication acceptance)
- [x] Registration creates the correct account state. (Shared authentication acceptance)
- [x] Unverified accounts cannot bypass the intended verification process. (Shared authentication acceptance)
- [x] Registration errors are displayed properly. (Shared authentication acceptance)
- [x] Successful registration redirects to email verification. (Shared authentication acceptance)
- [x] Registration does not create duplicate accounts. (Shared authentication acceptance)

## C2. Gmail / email verification

- [x] Configure an actual transactional email service. (Operator-confirmed live Gmail check, 2026-12-12)
- [x] Configure SMTP or an approved email API. (Local authentication gap acceptance, 2026-12-12)
- [x] Store email credentials in environment variables. (Shared authentication acceptance)
- [x] Configure the sender address. (Shared authentication acceptance)
- [x] Create a professional verification email template. (Shared authentication acceptance)
- [x] Send a real verification email after registration. (Operator-confirmed live Gmail check, 2026-12-12)
- [x] Verify the email arrives in Gmail. (Operator-confirmed live Gmail check, 2026-12-12)
- [x] Check spam-folder behavior. (Operator confirmed Inbox / Primary for the live verification email.)
- [x] Implement secure verification tokens or codes. (Shared authentication acceptance)
- [x] Implement token expiration. (Shared authentication acceptance)
- [x] Prevent token reuse. (Shared authentication acceptance)
- [x] Implement resend verification. (Shared authentication acceptance)
- [x] Rate-limit repeated verification requests. (Shared authentication acceptance)
- [x] Display successful verification. (Shared authentication acceptance)
- [x] Display expired or invalid verification errors. (Shared authentication acceptance)
- [x] Update the database verification state. (Shared authentication acceptance)
- [x] Verify login behavior after successful verification. (Shared authentication acceptance)

## C3. Login

- [x] Login works with valid credentials. (Platform Developer integration, six-role session verification)
- [x] Invalid credentials are handled securely. (Shared authentication acceptance)
- [x] Unverified account behavior is enforced. (Local authentication gap acceptance, 2026-12-12)
- [x] Inactive accounts cannot log in. (Shared authentication acceptance)
- [x] Session authentication works. (Platform Developer integration, six-role session verification)
- [x] Session cookies use appropriate security settings. (Shared authentication acceptance)
- [x] Session rotation is implemented after authentication. (Shared authentication acceptance)
- [x] CSRF protection works. (Shared authentication acceptance)
- [x] Authentication state is checked on page load. (Shared authentication acceptance)
- [x] Multiple school memberships are handled. (Shared authentication acceptance)
- [x] Multiple user roles are handled. (Shared authentication acceptance)
- [x] Correct workspace selection is required. (Shared authentication acceptance)
- [x] Unauthorized users cannot access protected dashboards. (Shared authentication acceptance)

## C4. Logout

- [x] Logout button works. (T3)
- [x] Backend session is invalidated. (Platform Developer integration, six-role session verification)
- [x] Protected pages cannot be accessed after logout. (Platform Developer integration, six-role session verification)
- [x] Browser navigation does not reveal stale protected data. (Shared authentication acceptance)
- [x] Logout redirects appropriately. (T3)

## C5. Forgot password and reset password

- [x] Forgot password form works. (Shared authentication acceptance)
- [x] Password reset email is sent. (Shared authentication acceptance)
- [x] Reset token is secure and time-limited. (Shared authentication acceptance)
- [x] Reset token cannot be reused. (Shared authentication acceptance)
- [x] Password reset works. (Shared authentication acceptance)
- [x] New password meets requirements. (Shared authentication acceptance)
- [x] Existing sessions are appropriately invalidated. (Shared authentication acceptance)
- [x] Account enumeration is prevented. (Local authentication gap acceptance, 2026-12-12)
- [x] Success and error messages are displayed. (Shared authentication acceptance)

## C6. Account management

- [x] Profile information loads from the database. (Shared authentication acceptance)
- [x] User can update permitted profile fields. (Shared authentication acceptance)
- [x] Password change works. (Shared authentication acceptance)
- [x] Email change follows a secure verification process. (Shared authentication acceptance)
- [x] Account status is enforced. (Shared authentication acceptance)
- [x] User cannot modify privileged account fields. (Shared authentication acceptance)
- [x] Account activity is appropriately audited. (Local authentication gap acceptance, 2026-12-12)

---

# D. SCHOOL ADMINISTRATOR WORKSPACE

The School Administrator must manage their own school independently.

## D1. Dashboard

- [x] School Administrator login works.
- [x] Dashboard displays the correct school.
- [x] School statistics load from PostgreSQL.
- [x] Student totals are accurate.
- [x] Teacher totals are accurate.
- [x] Grade-level totals are accurate.
- [x] Section totals are accurate.
- [x] Subject totals are accurate.
- [x] Enrollment statistics are accurate.
- [x] Recent activity is displayed.
- [x] Notifications load correctly.
- [x] Dashboard does not display fabricated records.

## D2. School management

- [x] School profile loads.
- [x] School information can be updated where permitted.
- [x] School status is respected.
- [x] School administrators cannot modify another school's records.

## D3. Grade levels

- [x] Display grade levels.
- [x] Create grade levels.
- [x] Edit grade levels.
- [x] Deactivate grade levels safely.
- [x] Prevent invalid duplicate grade levels.
- [x] Validate school ownership.
- [x] Preserve existing section relationships.

## D4. Sections

- [x] Display sections.
- [x] Create sections.
- [x] Edit sections.
- [x] Deactivate sections safely.
- [x] Assign sections to correct grade levels.
- [x] Prevent duplicate section names where prohibited.
- [x] Display correct enrollment counts.

## D5. Subject library

- [x] Display subjects.
- [x] Create subjects.
- [x] Edit subjects.
- [x] Deactivate subjects safely.
- [x] Validate subject codes.
- [x] Prevent invalid duplicate subjects.
- [x] Enforce school ownership.

## D6. Subject offerings

- [x] Display offerings.
- [x] Create offerings.
- [x] Assign subjects to sections.
- [x] Edit offerings.
- [x] Deactivate offerings.
- [x] Display assigned teachers.
- [x] Display enrolled students.
- [x] Prevent invalid offering relationships.
- [x] Ensure all relationships belong to the same school.

## D7. Teacher management

- [x] Display teachers.
- [x] Invite teachers.
- [x] Send teacher invitations. (School Admin invitation delivery verification)
- [x] Verify invitation tokens.
- [x] Accept invitations.
- [x] Assign school memberships.
- [x] Assign teacher roles.
- [x] Assign subject offerings.
- [x] Edit teacher assignments.
- [x] Deactivate teacher memberships safely.
- [x] Prevent unauthorized teacher assignment.
- [x] Verify invitation expiration and reuse protection.

## D8. Student management

- [x] Display students.
- [x] Register or admit students through the intended workflow.
- [x] Assign students to sections.
- [x] Assign subject enrollments.
- [x] Update enrollment status.
- [x] Deactivate enrollments safely.
- [x] Prevent cross-school enrollment.
- [x] Display correct enrollment information.

## D9. Parent and guardian management

- [x] Display guardian requests.
- [x] Review guardian requests.
- [x] Approve legitimate requests.
- [x] Reject invalid requests.
- [x] Verify student relationship.
- [x] Maintain guardian-student relationships.
- [x] Prevent unauthorized student linking.
- [x] Record important management actions.

## D10. School activity history

- [x] Display school activity history.
- [x] Display relevant management actions.
- [x] Display responsible users.
- [x] Display timestamps.
- [x] Restrict history to authorized school administrators.
- [x] Prevent unauthorized history modification.

---

# E. TEACHER WORKSPACE

## E1. Teacher dashboard

- [x] Teacher login works. (TW2 dashboard)
- [x] Correct teacher profile loads. (TW2 dashboard)
- [x] Correct school workspace loads. (TW2 dashboard)
- [x] Assigned offerings load. (TW2 dashboard)
- [x] Assigned students load. (TW2 dashboard)
- [x] Dashboard statistics match database records. (TW2 dashboard)
- [x] Activity statistics are accurate. (TW2 dashboard)
- [x] Submission statistics are accurate. (TW2 dashboard)
- [x] Notifications work. (TW2 dashboard)
- [x] Profile menu works. (TW2 dashboard)
- [x] Logout works. (TW2 dashboard)

## E2. School switching

- [x] Display only authorized school memberships. (T3/T4) (TW2 isolation)
- [x] Switch schools through the backend. (T3/T4, TG1)
- [x] Validate the selected school. (T3/T4)
- [x] Verify teacher role in the selected school. (T3/T4)
- [x] Reload authorized workspace data. (T3/T4, TG1)
- [x] Clear school-specific frontend caches. (T3/T4) (TW2 isolation)
- [x] Prevent cross-school data leakage. (T3/T4, TG1)

## E3. My Subject Offerings

- [x] Existing integration reported successful automated tests. (T2)
- [x] Verify actual browser behavior. (TW2 offerings)
- [x] Verify offering search. (TW2 offerings)
- [x] Verify filters. (TW2 offerings)
- [x] Verify offering details. (TW2 offerings)
- [x] Verify authorized student roster. (T2)
- [x] Verify empty and error states. (TW2 offerings)

## E4. My Students

- [x] Existing integration reported successful automated tests. (T2)
- [x] Verify actual browser behavior. (TW2 students)
- [x] Verify student search. (TW2 students)
- [x] Verify grade-level filters. (TW2 students)
- [x] Verify section filters. (TW2 students)
- [x] Verify enrollment status filters. (TW2 students)
- [x] Verify student details. (TW2 students)
- [x] Verify student access restrictions. (T2)

## E5. Activities

- [x] Existing S6.2 page preparation. (T3)
- [x] Existing live JavaScript. (T3)
- [x] Existing backend draft and publishing workflow. (T3)
- [x] Nine academic workflow regression tests passed. (T3)
- [x] Verify complete browser integration. (T3)
- [x] Load real assigned subject offerings. (T3)
- [x] Create activities. (T3)
- [x] Save drafts. (T3)
- [x] Display drafts to their authorized teacher. (T3)
- [x] Prevent students from seeing unpublished drafts. (T3)
- [x] Publish activities. (T3)
- [x] Notify eligible students. (TW2 activity)
- [x] Display published activities to eligible students. (T3)
- [x] Verify maximum score. (T3) (TW2 activity)
- [x] Verify activity categories. (T3) (TW2 activity)
- [x] Verify due dates and timezone handling. (T3) (TW2 activity)
- [x] Verify file submission settings. (T3) (TW2 activity)
- [x] Verify link submission settings. (T3) (TW2 activity)
- [x] Verify submission requirements. (T3) (TW2 activity)
- [x] Verify activity search and filters. (T3)
- [x] Verify activity details. (T3)
- [x] Prevent unauthorized publishing. (T3)
- [x] Prevent cross-school activity access. (T3)

## E6. Submissions and revisions

- [x] Display student submissions. (T4)
- [x] Display student names. (T4)
- [x] Display submission timestamps. (T4)
- [x] Display submission status. (T4)
- [x] Display uploaded attachments. (T4)
- [x] Display submitted links. (T4)
- [x] Download authorized attachments. (T4)
- [x] Review student answers. (T4)
- [x] Request revisions. (T4) (TW2 revision)
- [x] Set revision deadlines. (T4) (TW2 revision)
- [x] View revision history. (T4)
- [x] Prevent unauthorized submission access. (T4)

## E7. Grading

- [x] Grade activity submissions. (TW2 grading)
- [x] Validate maximum scores. (TW2 grading)
- [x] Add teacher feedback. (TW2 grading)
- [x] Save grades. (TW2 grading)
- [x] Prevent duplicate grading. (TW2 grading)
- [x] Release grades. (TW2 grading)
- [x] Release feedback. (TW2 grading)
- [x] Notify students. (TW2 grading)
- [x] Display grade history. (TW2 grading)
- [x] Support authorized grade correction and review workflows. (TW2 grading)

## E8. Quizzes

- [x] Create quizzes. (TW2 quiz)
- [x] Save quiz drafts. (TW2 quiz)
- [x] Add questions. (TW2 quiz)
- [x] Add answer choices. (TW2 quiz)
- [x] Set correct answers securely. (TW2 quiz)
- [x] Set points. (TW2 quiz)
- [x] Configure availability. (TW2 quiz)
- [x] Configure duration. (TW2 quiz)
- [x] Configure attempt limits. (TW2 quiz)
- [x] Publish quizzes. (TW2 quiz)
- [x] Notify eligible students. (TW2 quiz)
- [x] View quiz results. (TW2 quiz)
- [x] Grade appropriate question types. (TW2 quiz)
- [x] Release quiz results. (TW2 quiz)
- [x] Prevent unauthorized quiz access. (TW2 quiz)

## E9. Teacher communications

- [x] View announcements. (TW2 communications)
- [x] Create authorized announcements if supported. (TW2 communications)
- [x] View notifications. (TN1)
- [x] Mark notifications as read. (TN1)
- [x] Access relevant school communications. (TW2 communications)
- [x] Display correct notification counts. (TN1)

---

# F. STUDENT WORKSPACE

## F1. Student authentication

- [x] Student registration or invitation workflow works. (S1)
- [x] Student account verification works. (S1)
- [x] Student login works. (S1)
- [x] Correct school membership loads. (S1)
- [x] Correct section placement loads. (S1)
- [x] Student cannot select unauthorized workspaces. (S1)
- [x] Student logout works. (S1)

## F2. Student dashboard

- [x] Student profile loads. (S2)
- [x] Student school loads. (S2)
- [x] Grade level loads. (S2)
- [x] Official section loads. (S2)
- [x] Subject offerings load. (S2)
- [x] Upcoming activities load. (S2)
- [x] Upcoming quizzes load. (S2)
- [x] Pending tasks load. (S2)
- [x] Recent grades load. (S2)
- [x] Notifications load. (S2)
- [x] Dashboard statistics match actual records. (S2)

## F3. Student activities

- [x] Display published activities only. (S3)
- [x] Restrict activities to authorized subject offerings. (S3)
- [x] Display activity instructions. (S3)
- [x] Display activity category. (S3)
- [x] Display deadline. (S3)
- [x] Display maximum score. (S3)
- [x] Display submission requirements. (S3)
- [x] Display submission methods. (S3)
- [x] Display submission status. (S3)
- [x] Display overdue status. (S3)
- [x] Prevent duplicate submissions. (T3)
- [x] Prevent submissions after the applicable deadline. (S3)

## F4. Student submissions

- [x] Submit text where supported by legacy workflows. (S4)
- [x] Submit links. (T4)
- [x] Upload files. (T4)
- [x] Validate file types. (S4)
- [x] Validate file sizes. (S4)
- [x] Validate file content safely. (S4)
- [x] Store attachments persistently. (S4)
- [x] Display submission receipts. (S4)
- [x] Display submission timestamps. (S4)
- [x] Prevent submission to another student's activity. (S4)
- [x] Prevent submission to another subject offering. (S4)
- [x] Support authorized revision requests. (S4)

## F5. Student quizzes

- [x] Display published quizzes. (S5)
- [x] Display availability. (S5)
- [x] Start quiz attempts. (S5)
- [x] Enforce duration. (S5)
- [x] Enforce attempt limits. (S5)
- [x] Save answers. (S5)
- [x] Resume permitted attempts. (S5)
- [x] Submit quizzes. (S5)
- [x] Prevent unauthorized answer access. (S5)
- [x] Prevent answer manipulation. (S5)
- [x] Calculate results on the backend. (S5)
- [x] Display results only when released. (S5)

## F6. Student grades

- [x] Display activity grades. (S6)
- [x] Display quiz grades. (S6)
- [x] Display feedback. (S6)
- [x] Display released grades only. (S6)
- [x] Display grade history where authorized. (S6, Student completion)
- [x] Submit grade review requests. (S6)
- [x] View grade review status. (S6)
- [x] Prevent access to another student's grades. (S6)

## F7. Student communications

- [x] View school announcements. (S7, Student completion)
- [x] View teacher announcements. (S7)
- [x] Receive activity notifications. (S7)
- [x] Receive quiz notifications. (S7)
- [x] Receive grade notifications. (S7)
- [x] Receive revision notifications. (S7)
- [x] Mark notifications as read. (S7)
- [x] Display unread notification counts. (S7)

## F8. Student tasks and accessibility

- [x] View assigned tasks. (S8)
- [x] Update permitted task checklists. (S8)
- [x] Preserve task ownership. (S8)
- [x] Verify accessibility settings. (S8)
- [x] Verify responsive mobile interface. (S8)
- [x] Verify keyboard navigation. (S8)
- [x] Verify readable error and success messages. (S8)

---

# G. PARENT / GUARDIAN WORKSPACE

## G1. Guardian registration and access

- [x] Guardian registration works.
- [x] Guardian email verification works.
- [x] Guardian login works.
- [x] Guardian role is validated.
- [x] Guardian workspace loads.
- [x] Guardian profile loads.
- [x] Guardian logout works.

## G2. Student linking

- [x] Guardian can submit a student relationship request.
- [x] Request is validated.
- [x] Student identity is verified through an appropriate process.
- [x] School administrator can review requests.
- [x] Approval works.
- [x] Rejection works.
- [x] Duplicate linking is prevented.
- [x] Unauthorized relationships cannot be created.
- [x] Relationship history is maintained.
- [x] Multiple authorized children are supported where permitted.

## G3. Guardian dashboard

- [x] Display only linked children.
- [x] Display correct child information.
- [x] Display school information.
- [x] Display grade level and section.
- [x] Display authorized academic information.
- [x] Display notifications.
- [x] Display important announcements.

## G4. Academic monitoring

- [x] View authorized student activities.
- [x] View submission status where permitted.
- [x] View released grades only.
- [x] View authorized teacher feedback.
- [x] View relevant academic progress.
- [x] View relevant school announcements.
- N/A — View authorized attendance information if included in the existing project scope. No attendance page, model or API was found in the audited project.
- [x] Prevent access to unrelated student information.

## G5. Guardian communications

- [x] Receive relevant school notifications.
- [x] Receive important academic notifications.
- [x] Receive authorized announcements.
- [x] Acknowledge announcements where supported.
- [x] Mark notifications as read.
- [x] Maintain guardian privacy.

---

# H. SHARED SYSTEM FUNCTIONALITY

## H1. Notifications

- [x] Centralized notification handling. (SH1)
- [x] Correct recipient selection. (SH1)
- [x] School-level isolation. (SH1)
- [x] Student-level isolation. (SH1)
- [x] Guardian-level authorization. (SH1)
- [x] Notification read/unread status. (SH1)
- [x] Unread count. (SH1)
- [x] Duplicate event prevention. (SH1)
- [x] Notification timestamps. (SH1)
- [x] Appropriate email notifications. (SH1)

## H2. File management

- [x] Secure upload validation. (SH1)
- [x] Persistent storage. (SH1)
- [x] Authorized downloads. (SH1)
- [x] File size limits. (SH1)
- [x] File type restrictions. (SH1)
- [x] Safe file naming. (SH1)
- [x] Prevent unauthorized file access. (SH1)
- [x] Prevent public exposure of private submissions. (SH1)

## H3. User interface

- [x] Consistent navigation. (SH1)
- [x] Consistent branding. (SH1)
- [x] Responsive layouts. (SH1)
- [x] Functional forms. (SH1)
- [x] Functional buttons. (SH1)
- [x] Search works. (SH1)
- [x] Filters work. (SH1)
- [x] Pagination works where required. (SH1)
- [x] Loading indicators. (SH2)
- [x] Empty states. (SH1)
- [x] Error messages. (SH2)
- [x] Success messages. (SH2)
- [x] No fake statistics. (SH2)
- [x] No fabricated user records. (SH2)
- [x] No inactive demonstration buttons. (SH2)
- [x] No JavaScript console errors. (SH1)
- [x] No broken assets. (SH1)
- [x] No broken page links. (SH1)

---

# I. SECURITY AND DATA PROTECTION

This section is mandatory before deployment.

- [x] Authentication enforced on protected APIs. (SI1)
- [x] Role-based authorization enforced on the backend. (SI1)
- [x] School-level data isolation. (SI1)
- [x] Student-level data isolation. (SI1)
- [x] Guardian-student relationship isolation. (SI1)
- [x] Prevent insecure direct object references. (SI1)
- [x] CSRF protection. (SI1)
- [x] XSS protection. (SI1)
- [x] SQL injection protection. (SI1)
- [x] Secure password hashing. (SI1)
- [x] Secure session cookies. (SI1)
- [x] Appropriate session expiration. (SI1)
- [x] Login rate limiting. (SI1)
- [x] Registration rate limiting. (SI1)
- [x] Email verification rate limiting. (SI1)
- [x] Password reset rate limiting. (SI1)
- [x] Secure file uploads. (SI1)
- [x] Secure download authorization. (SI1)
- [x] Appropriate Content Security Policy. (SI1)
- [x] Secure HTTP headers. (SI1)
- [x] No sensitive information in logs. (SI1)
- [x] No secrets in source code. (SI1)
- [x] Appropriate audit history. (SI1)
- [x] Proper handling of inactive users. (SI1)
- [x] Proper handling of deactivated memberships. (SI1)

## Role isolation acceptance tests

- [x] Anonymous user receives 401 or appropriate login redirection. (SI1)
- [x] Wrong role receives 403 or appropriate denial. (SI1)
- [x] Teacher cannot access another teacher's records. (SI1)
- [x] Student cannot access another student's records. (SI1)
- [x] Guardian cannot access an unlinked student. (SI1)
- [x] School Administrator cannot access another school's records. (SI1)
- [x] Changing an ID in an API request cannot bypass authorization. (SI1)
- [x] Switching schools cannot expose cached data from another school. (SI1)

---

# J. FREE HOSTING AND PRODUCTION DEPLOYMENT

Prepare the system for a free hosting environment suitable for the presentation.

## J1. Hosting compatibility

- [x] Identify a host supporting the Django/Python backend. (HJ1)
- [x] Confirm PostgreSQL compatibility. (HJ1)
- [x] Confirm environment variable support. (HJ1)
- [x] Confirm HTTPS support. (HJ1)
- [x] Confirm static file delivery. (HJ1)
- [x] Confirm database persistence. (HJ1)
- [x] Confirm media/file storage requirements. (HJ1)
- [x] Check free-tier sleep behavior. (HJ1)
- [x] Check database expiration or usage limits. (HJ1)
- [x] Check outbound email restrictions. (HJ1)
- [x] Check build and deployment limits. (HJ1)
- [x] Check available storage and bandwidth. (HJ1)

Do not assume a free hosting plan provides permanent database storage, persistent local files or reliable always-on service.

## J2. Production configuration

- [!] Configure production SECRET_KEY. (HJ2)
- [x] Set DEBUG=False. (HJ2)
- [~] Configure ALLOWED_HOSTS. (HJ2)
- [x] Configure DATABASE_URL or equivalent database settings. (HJ2)
- [!] Configure production database. (HJ2)
- [~] Configure CSRF_TRUSTED_ORIGINS. (HJ2)
- [x] Configure secure session cookies. (HJ2)
- [x] Configure secure CSRF cookies. (HJ2)
- [x] Configure HTTPS handling behind the host's proxy. (HJ2)
- [!] Configure production email. (HJ2)
- [~] Configure media storage. (HJ2)
- [x] Configure static files. (HJ2)
- [x] Configure logging. (HJ2)
- [~] Configure error reporting. (HJ2)
- [x] Configure health checks. (HJ2)

IMPORTANT EXISTING S6.2 AUDIT:

The previously inspected frontend_views.py contains DEVELOPMENT/TESTING environment restrictions around frontend delivery and workspace access.

- [x] Audit these environment restrictions. (HJ2)
- [x] Ensure production deployment can serve authorized workspaces. (HJ2)
- [x] Preserve the same authentication and role checks in production. (HJ2)
- [x] Never solve this by exposing development-only routes publicly. (HJ2)
- [x] Verify public and protected routes separately in production configuration. (HJ2)

## J3. Database deployment

- [!] Use PostgreSQL for hosted application data. (HJ3)
- [~] Configure database credentials securely. (HJ3)
- [x] Run migration consistency checks. (HJ3)
- [x] Apply reviewed migrations. (HJ3)
- [x] Verify all tables. (HJ3)
- [x] Verify relationships. (HJ3)
- [x] Verify indexes and constraints. (HJ3)
- [~] Configure backup procedures. (HJ3)
- [x] Verify restoration procedures. (HJ3)
- [~] Keep test database separate from production database. (HJ3)
- [x] Never reset production data during deployment. (HJ3)

## J4. Email deployment

- [!] Configure production sender. (HJ4)
- [!] Verify actual email delivery. (HJ4)
- [~] Verify email verification links. (HJ4)
- [~] Verify password reset links. (HJ4)
- [~] Verify notification emails. (HJ4)
- [!] Check spam and deliverability. (HJ4)
- [!] Configure sender-domain authentication where applicable. (HJ4)

## J5. Deployment preparation

- [x] Prepare requirements.txt. (HJ5)
- [x] Prepare production start command. (HJ5)
- [x] Prepare build command. (HJ5)
- [x] Prepare migration procedure. (HJ5)
- [x] Prepare static asset collection if applicable. (HJ5)
- [x] Prepare frontend root configuration. (HJ5)
- [x] Prepare environment variable documentation. (HJ5)
- [x] Prepare initial administrator bootstrap procedure. (HJ5)
- [x] Prepare deployment instructions. (HJ5)
- [!] Verify deployed pages. (HJ5)
- [!] Verify deployed APIs. (HJ5)
- [~] Verify login and logout. (HJ5)
- [!] Verify actual email delivery. (HJ5)
- [~] Verify all role restrictions. (HJ5)
- [!] Verify persistent database records. (HJ5)

Do not claim production readiness simply because the application works on localhost.

---

# K. COMPLETE TESTING PLAN

## K1. Backend tests

- [x] Accounts tests. (KR1)
- [x] Registration tests. (KR1)
- [x] Email verification tests. (KR1)
- [x] Login tests. (KR1)
- [x] Logout tests. (KR1)
- [x] Password reset tests. (KR1)
- [x] School authorization tests. (KR1)
- [x] School Administrator tests. (KR1)
- [x] Teacher tests. (KR1)
- [x] Student tests. (KR1)
- [x] Guardian tests. (KR1)
- [x] Enrollment tests. (KR1)
- [x] Activity tests. (KR1)
- [x] Submission tests. (KR1)
- [x] Quiz tests. (KR1)
- [x] Grading tests. (KR1)
- [x] Notification tests. (KR1)
- [x] File security tests. (KR1)
- [x] Cross-school security tests. (KR1)

## K2. Frontend tests

- [x] Public pages. (KR2)
- [x] Signup. (KR2)
- [x] Email verification. (KR2)
- [x] Login. (KR2)
- [x] School selection. (KR2)
- [x] School Administrator dashboard. (KR2)
- [x] Teacher dashboard. (KR2)
- [x] Teacher offerings. (KR2)
- [x] Teacher students. (KR2)
- [x] Teacher activities. (KR2)
- [x] Teacher submissions. (KR2)
- [x] Student dashboard. (KR2)
- [x] Student activities. (KR2)
- [x] Student quizzes. (KR2)
- [x] Student grades. (KR2)
- [x] Guardian dashboard. (KR2)
- [x] Guardian student linking. (KR2)
- [x] Notifications. (KR2)
- [x] Logout. (KR2)

## K3. End-to-end acceptance tests

Test using separate accounts for each role.

- [x] Register a new user. (KR3)
- [~] Receive an actual verification email. (KR3)
- [x] Verify the account. (KR3)
- [x] Log in. (KR3)
- [x] Select the correct school. (KR3)
- [x] Access the authorized workspace. (KR3)
- [x] Perform the role's main tasks. (KR3)
- [x] Verify that records are saved to PostgreSQL. (KR3)
- [x] Verify records appear in the appropriate accounts. (KR3)
- [x] Verify unauthorized accounts cannot access them. (KR3)
- [x] Log out. (KR3)
- [x] Verify protected access is denied. (KR3)

## K4. Full academic workflow

- [x] School Administrator creates grade level. (KR4)
- [x] School Administrator creates section. (KR4)
- [x] School Administrator creates subject. (KR4)
- [x] School Administrator creates subject offering. (KR4)
- [x] School Administrator assigns teacher. (KR4)
- [x] Student receives appropriate school enrollment. (KR4)
- [x] Teacher views assigned offering. (KR4)
- [x] Teacher creates an activity draft. (KR4)
- [x] Student cannot see the draft. (KR4)
- [x] Teacher publishes the activity. (KR4)
- [x] Student can see the published activity. (KR4)
- [x] Student submits work. (KR4)
- [x] Teacher views the submission. (KR4)
- [x] Teacher grades the submission. (KR4)
- [x] Teacher releases the grade. (KR4)
- [x] Student sees the released grade. (KR4)
- [x] Guardian sees only permitted released information for their linked child. (KR4)
- [x] Appropriate notifications are generated. (KR4)

## K5. Final quality checks

- [x] All required automated tests pass. (KR5)
- [x] No unresolved critical security issues. (KR5)
- [x] No broken frontend pages. (KR5)
- [x] No broken API routes. (KR5)
- [x] No unintended duplicate database records. (KR5)
- [x] No unauthorized data exposure. (KR5)
- [x] No critical browser console errors. (KR5)
- [x] No critical backend errors. (KR5)
- [x] Mobile layout verified. (KR5)
- [x] Desktop layout verified. (KR5)
- [~] Production configuration verified. (KR5)
- [x] Backup and recovery procedures documented. (KR5)

---

# L. FINAL RELEASE DOCUMENTATION

Prepare the following deliverables:

- [ ] Updated master completion checklist.
- [ ] Final backend API inventory.
- [ ] Final frontend page inventory.
- [ ] Database model and relationship inventory.
- [ ] Authentication configuration documentation.
- [ ] Email configuration documentation.
- [ ] Environment variable template without real secrets.
- [ ] Deployment instructions.
- [ ] Backup and recovery instructions.
- [ ] Test execution report.
- [ ] Security testing report.
- [ ] Outstanding issues report.
- [ ] Final release readiness report.

## DEFINITION OF DONE

GabayAral S6.2 is ready for presentation when:

1. All five user categories can authenticate and access their correct workspaces.
2. School Administrator workflows function correctly.
3. Teacher workflows function correctly.
4. Student workflows function correctly.
5. Parent/Guardian workflows function correctly.
6. Important data is stored and retrieved from PostgreSQL.
7. Email verification and password recovery work.
8. Role-based and school-based authorization is enforced.
9. Academic workflows work from beginning to end.
10. Notifications and file handling work as designed.
11. No demonstration records are presented as real records.
12. The deployed application passes its acceptance tests.
13. No critical security or data integrity issue remains.

FINAL INSTRUCTION:

First audit the existing GabayAral S6.2 implementation and update this checklist with evidence-based statuses.

Preserve all working implementations. Then complete the outstanding requirements in dependency order.

Do not redesign the entire application or replace working functionality unnecessarily.

Do not report success until the relevant functionality has been tested.

The final objective is a working, secure, integrated and presentable GabayAral platform.


## Platform Admin verification, 2026-12-12

Django served 17/17 Platform Admin pages to a synthetic admin. Each returned 401 when signed out and 403 for a synthetic Platform Developer. All 22 configured directory API sources returned 200. The shared bundle passed Node syntax validation. All 51 selected Django regressions passed across health, account, configuration, maintenance, incidents, access grants and restoration.

Chrome loaded live sections on 17/17 pages at 1366 × 768 and 390 × 844 (34/34 viewport checks). A configuration proposal submitted through the browser passed CSRF enforcement, saved and appeared after refresh. Requests used Django's test client against verified PostgreSQL database test_gabayaral_dev with synthetic fixtures and rollback. External resources were blocked during browser checks.

Outstanding acceptance includes S6.1 styled visual parity, pagination, school registration decisions, restoration review and execution, role lifecycle, incident handling, backup and recovery actions, and browser coverage for administrative writes beyond proposal creation. The 100% page-delivery result measures route coverage only. The master platform checklist remains 321/634 (50.6%), or 321/633 applicable (50.7%).


## Platform Admin workflow acceptance, 2026-12-12

The registration queue now pages beyond the original 100-record cap. Chrome navigated forward and back with 102 synthetic requests. Approval created the school and assigned the requester its active School Admin role. Rejection recorded the decision without creating a workspace. Independent directory paging was verified at the API boundary for schools, accounts, registrations, requests, restoration, grants and roles, including invalid-page rejection.

Chrome exercised workspace deactivation, independently reviewed restoration, developer appointment/revocation/reactivation, scoped grant approval and revocation, incident assignment/reassignment/remediation/reinvestigation and closure, backup observation, recovery assignment, plan approval and validation acceptance. It also verified governance case assignment, findings, closure and reopening, deployment review, rollback and maintenance plan decisions, technical reviewer assignment, document publication, integration observations, announcement drafting/editing/scheduling/publication/retirement, notification read state, profile and password changes, configuration submission and independent approval. Audit event detail, role history and governance case history loaded.

All 17 pages passed anonymous/admin/developer access checks. All 34/34 desktop/mobile page-load checks passed (100%). The 127 workflow regressions and 36 onboarding, issues, QA and documentation regressions passed (163/163, 100%). Chrome used the CSRF-enforcing Django test client. Tests verified PostgreSQL test_gabayaral_dev before creating synthetic fixtures and rolled back the workflow data. Onboarding tests used an in-memory mailbox. No provider backup, production restore, deployment or migration was executed.

The prior open functional items listed in the Platform Admin entry have browser evidence. Styled visual parity with S6.1 remains open. Browser acceptance sampled workflow paths; backend regressions also cover denied actions and conflicting state. Global checklist coverage remains 321/634 (50.6%), or 321/633 applicable (50.7%). The shared pagination checklist item covers all roles.


## Platform Admin visual acceptance, 2026-12-12

Compared all 17 original S6.1 pages to their guarded live equivalents in Chrome at 1366 x 768 and 390 x 844. Before correction the live shell lacked the role banners and grouped navigation, and the desktop dashboard top bar was 2 px shorter. Restored the sidebar, top bar, banners, footer treatment and dashboard summary grid; styled live panels and forms; removed a duplicate mobile search identified in screenshot inspection.

All 34/34 final page and viewport pairs (100%) matched the sidebar, top bar, banner and title bounds to the nearest CSS pixel. Bootstrap 5.3.8, Bootstrap Icons 1.13.2, Inter and the referenced font resources loaded. No page extended beyond the viewport. The desktop scrollbar accounts for the 15 px difference between innerWidth and content width. Chrome verified one visible search control, profile menus and mobile navigation. The synthetic Platform Admin browser workflow suite also passed against the restored markup in the isolated test database.

Live records, controls and content-dependent section heights differ from the original demonstration data. The Platform Admin visual check is closed. Global progress remains 321/634 (50.6%), or 321/633 applicable (50.7%). Responsive acceptance across other roles is tracked separately. Evidence: 68 screenshots and measurements.json in C:\Users\Jadon Espanillo\Documents\GabayAral_S62_Backups\PA_visual_20261212_055157\visual-evidence.


## Platform Developer integration and acceptance, 2026-12-12

The S6.1 inventory contained 12 pages; S6.2 previously delivered only a guarded dashboard preview. All 12 are now guarded live pages. The dashboard uses the developer summary and assigned queue. Technical Issues uses assigned issues and findings. Code Quality Assurance supports ownership, independent review and test evidence. Release, Deployment and Rollback Management use release records, approval requests, manual result attestations and validation. Database Integrations uses integration observations, grant-scoped migration status and maintenance plan requests. Security Vulnerabilities uses assigned incident findings and authorized validation. Backup Recovery shows assigned records and accepts recovery plans. Technical Documentation supports draft, revision and submission. Access Requests supports scoped read requests, grants and authorized audit summaries. Notifications Security supports reads, profile changes, password changes and logout.

Page delivery 12/12 (100%): each developer page served its bundle to a synthetic developer, denied a signed-out session with 401 and denied a Platform Admin-only session with 403. Selected backend regressions passed 95/95 using PostgreSQL test_gabayaral_dev. The final run used Django MAILERS with an in-memory backend. Synthetic browser checks covered issue assignment and findings, isolation between developers, independent change review, four QA types, release preparation, deployment approval and failed manual result, rollback approval and validation, maintenance plans, incident findings and validation, recovery planning, document submission, profile, password changes, notifications and logout. The grant-free migration status stayed restricted while other directory sections loaded. Matching grants enabled migration status and aggregate audit summary. Chrome navigated the second page of a personal queue exceeding 100 requests. All synthetic record changes were rolled back. Provider recovery execution remains unavailable; deployment and rollback results are manual records.

Styled Chrome page comparisons passed at 1366 x 768 and 390 x 844 on all 24 page/viewport combinations without horizontal overflow. The original sidebar, top bar, banner and title bounds matched in 24/24 pairs. Live data and forms determine body content. Menu and profile controls were exercised. External stylesheets included Bootstrap, Bootstrap Icons and Inter. Measurements and 48 screenshots are in C:\Users\Jadon Espanillo\Documents\GabayAral_S62_Backups\Platform_Developer_20261212_055836\visual-evidence.

Across all six roles, CSRF-protected login established a working session. Each of 86 registered role pages and all six workspace entry points returned 200 before logout and 401 afterward. Logout deleted each server-side session and replaying its old cookie returned 401. Four authentication checklist rows now have direct evidence. Authentication is 6/62 (9.7%). Platform progress is 325/634 (51.3%), or 325/633 applicable (51.3%). The Platform Developer delivery percentage is tracked separately because the master checklist has no standalone developer section.


## Shared authentication acceptance, 2026-12-12

The existing registration, verification, role chooser and session flows were checked against C1 through C6. The original recovery forms lacked backend delivery. The shared chooser now supports permitted profile edits, password change and verified email change for all six roles. The reset code is time-limited, checked under a row lock, consumed by the password change and invalidates previous sessions. Email-change proof uses a separate signing purpose, requires the current password and proof of access to the new mailbox. Successful shared account mutations create Django audit entries without passwords or codes.

All 75 selected regressions passed against verified PostgreSQL test_gabayaral_dev. Chrome verified registration, verification redirect, invalid-code feedback and successful activation. For School Admin, Teacher, Student, Parent, Platform Admin and Platform Developer it exercised reset request and completion, sign-in with the new password, profile edits, password change, new-address verification and logout. Browser Back to a protected dashboard after logout received 401. Additional checks verified two-school selection, session rotation, cookie settings and construction of the optional TLS SMTP transport. Mail was captured in memory and synthetic database writes rolled back. The tests include negative cases for expiry, reuse, weak passwords, privileged fields and CSRF.

Authentication verified 54/62 (87.1%), four partial and four blocked. SMTP host, credentials and sender are configurable through environment variables. An actual transactional service, external verification email, Gmail receipt and spam placement still require provider and mailbox evidence. The SMTP transport was constructed without connecting. Public pending-registration login denial was verified; legacy active accounts without verification metadata retain their existing login behavior. Recovery returned matching responses for unknown and known addresses, but delivery timing equivalence was not verified. The audit-table checks cover successful shared account mutations, not every historical account event.

Overall verified platform coverage is 373/634 (58.8%), or 373/633 applicable (58.9%). Backups: C:\Users\Jadon Espanillo\Documents\GabayAral_S62_Backups\Shared_Auth_20261212_061258.


## Local authentication gap acceptance, 2026-12-12

Four previously partial C2/C3/C5/C6 items passed. A real Django registration message reached a loopback SMTP receiver using certificate-verified STARTTLS and SMTP AUTH with synthetic credentials. A complete HTTP password-recovery receipt arrived before account lookup and mail dispatch for both an eligible and an unknown address. Status and response bytes matched, and only the eligible synthetic mailbox received mail. This test covers the public recovery response path in the local WSGI deployment. Dispatch occurs at response close in the serving process; an interrupted worker can require a new request.

All six legacy active role fixtures required their current password and a valid code sent to their recorded mailbox before receiving a session. Invalid and expired codes, pre-verification session cookies and unverified Django admin sign-in were denied. Role assignments and the existing password were retained. Account audit entries cover registration, verification, sign-in, sign-out, shared credential changes and role-specific profile and password changes. Logs record account IDs and event names. Historical events were not reconstructed.

All 87 selected Django tests passed on verified PostgreSQL test_gabayaral_dev. Chrome verified initial mailbox proof for all six roles and reran the existing registration, recovery, profile, password, verified-address and logout flows. The Django system check and accounts migration dry-run passed. Synthetic writes rolled back. Backups are in C:\Users\Jadon Espanillo\Documents\GabayAral_S62_Backups\Auth_gaps_20261212_102540.

Authentication is 58/62 (93.5%). Global coverage is 377/634 (59.5%), or 377/633 applicable (59.6%). The four external items await an approved live sender, a registration message sent through its provider, Gmail receipt and Gmail folder placement. No external message was sent.


## Operator-confirmed live Gmail delivery, 2026-12-12

The operator reported that the configured SMTP provider accepted one GabayAral registration verification email for the authorized test Gmail account and that the temporary registration rolled back. The operator confirmed Gmail receipt at 10:40 AM. The report did not specify a time zone or folder. Gmail folder placement is the remaining authentication check.

This delivery verifies three C2 items: live transactional sender configuration, sending a registration verification email, and Gmail receipt. Authentication is 61/62 (98.4%). Platform coverage is 380/634 (59.9%), or 380/633 applicable (60.0%).

## Gmail folder placement confirmed

The operator confirmed that the verification email received at 10:40 AM appeared in the Primary tab of the Gmail inbox. This completes the folder-placement check for that delivery. Authentication is 62/62 (100%). Platform coverage is 381/634 (60.1%), or 381/633 applicable (60.2%).

### SH1. Shared functionality, 2026-12-12

All six synthetic roles signed in to the isolated PostgreSQL database `test_gabayaral_dev`. Each could open its own inbox, its unread endpoint matched its inbox count, and all 30 other-role inbox requests were denied. The 76 passing Django regressions included scoped recipient delivery, guardian authorization, duplicate receipt prevention, read isolation, platform event fan-out and transaction rollback. The Django system check passed. School and platform event services retain separate recipient rules and timestamped receipts. Email evidence comes from the previously verified invitation and authentication flows.

School Admin, Teacher, Student and Parent directories now follow bounded notification pages with the selected school preserved. A 102-receipt fixture produced two disjoint pages and excluded the other school's receipt. A JavaScript transport check collected all 102 rows. Existing platform inbox pagination keeps its own API. Private-file tests covered PDF, PNG and JPEG signatures, size limits, opaque storage keys, persistence across separate requests, authorized byte-for-byte downloads, refusal of unrelated users and missing public asset/media routes. Exclusive creation now preserves the original file on a storage-key collision. Hosting durability is tracked separately in Section J.

Headless Chrome loaded 86 guarded routes at both 1366 × 768 and 390 × 844. All 172 observations had navigation and GabayAral branding, loaded linked stylesheets, resolvable local page links and no horizontal overflow or observed JavaScript exceptions or console.error calls. The Developer migration panel returned its expected grant-required 403. The missing favicon was fixed. Two obsolete Teacher demo descriptions were corrected and rechecked at both sizes. Existing role acceptance records supply the form, button, search, filter and empty-state workflow evidence.

Six UI criteria retain partial credit only. Delayed requests, failure and success feedback still need a systematic interaction matrix. Displayed statistics and user rows need reconciliation against seeded records on every relevant directory and dashboard, and disabled actions need a state-by-state check against their eligibility rules. A successful page load alone cannot verify those behaviors.

Section H is 30/36 (83.3%). Platform checklist coverage is 410/634 (64.7%), or 410/633 applicable (64.8%).

### SH2. Shared UI acceptance across six roles, 2026-12-12

Chrome exercised the real inbox workflow for School Admin, Teacher, Student, Parent, Platform Admin and Platform Developer. Each role displayed loading feedback during a delayed request and an error message on a simulated 503. On the healthy path, all seeded notification titles appeared. Mark all read showed success, the scoped API returned zero unread, every returned receipt was read and the bulk action became disabled or disappeared. The delays and 503s were injected in the browser. Successful writes used the real views in rollback-only PostgreSQL transactions on test_gabayaral_dev.

A second browser pass covered all 86 guarded pages with 14 synthetic accounts. Across 40 pages displaying fixture names or email addresses, every such identity was present in the corresponding authorized API responses. Six role-specific directories or account views matched the expected fixture identities, including the Teacher's two students, the Guardian's linked child and the Developer's own account. The run reconciled 88 visible summary values with fixture counts and scoped responses, including empty categories, nonzero totals and unavailable metrics. It checked 78 disabled pagination controls on single-page results, the restricted guardian-referral filter, the unavailable AI drafting action and the read-only review action. The six inbox transitions also verified the bulk action while eligible and after eligibility ended.

The Teacher inbox now explicitly confirms a saved read status. The accessibility preview displays its button style without an inactive button. Four obsolete captions on Quizzes, Grades, ClearPost and My Offerings were corrected. Backups preceded changes. The final browser inspection confirmed the revised copy, and all 76 selected Django regressions passed with a clean Django system check.

Section H is 36/36 (100%). Overall coverage is 416/634 (65.6%), or 416/633 applicable (65.7%). This acceptance covers the tested local workflows and fixture states.

### SI1. Security and data protection, 2026-12-12

Local application acceptance covers all 33 Section I controls. The isolated PostgreSQL database identified itself as test_gabayaral_dev before fixture access. All 133 selected tests passed with synthetic accounts and the in-memory mailer. Django's system check passed. The six roles were School Admin, Teacher, Student, Parent, Platform Admin and Platform Developer.

- Authentication and isolation. Role and workspace tests exercised anonymous and wrong-role denial, active assignments, inactive accounts, deactivated memberships, cross-school and cross-teacher access, student ownership, guardian links and object-specific download authorization. An A/B/A school switch in one session returned only that school's receipts. Requests carrying the previous selection received 409. API responses now specify no-store even when the optional school header is absent.
- Request and browser protections. The suite checked CSRF rejection, cross-origin login, session rotation and logout. All 86 guarded pages returned no-store, nosniff, DENY and a self-only script policy. Their 23 loaded JavaScript files passed a review for direct HTML-string insertion and evaluation. Public HTML now also has a CSP, with the landing page's pinned Bootstrap script allowed. Database access review found ORM queries, parameterized or constant SQL, and a restoration lock using quoted model metadata.
- Passwords, sessions and HTTPS. All six synthetic accounts verified with PBKDF2-SHA256. Under staging settings, session cookies were Secure, HttpOnly, SameSite=Lax and browser-close. Expiring their server-side sessions denied further authenticated access. Staging HTTP redirected to HTTPS, ignored untrusted forwarded-protocol headers, and sent HSTS on HTTPS.
- Attempt limits. PostgreSQL-backed 15-minute budgets cover login, registration, verification, resend, forgot-password and reset-password. The checks exercised HTTP 429, Retry-After, normalized account scope across clients and expiry. Stored keys are keyed digests. Source limits use the connection peer address. The migration accounts.0005_authattemptwindow was validated and applied to the isolated database only.
- Files, secrets and audit. Upload and download regressions cover type, size, private storage, ownership and school scope. Role, profile and privileged-action regressions cover audit history. A scan of 473 source, configuration and documentation files reported no matches for the tested credential patterns or the three configured local credential values. The Django access-log filter removed the query from a synthetic request line. Missing SMTP configuration now reports unavailable delivery without printing message contents. No live email was sent.
- Deployment follow-through. Apply the new migration before serving the updated authentication endpoints on any other database. Check production TLS termination, client-address handling and upstream access-log redaction at the actual ingress. Trust forwarded HTTPS only if ingress overwrites that header and blocks direct access. Django staging deployment checks reported W005 and W021 for HSTS subdomains and preload. Domain-wide HSTS and preload require a decision by the domain operator.

Section I is 33/33 (100%) for local application acceptance. Overall verified checklist coverage is 449/634 (70.8%), or 449/633 applicable (70.9%).

### Hosting acceptance, 2026-12-12

All 65 items were assessed. A verified item records either an identified provider capability, a completed preparation step, or the explicitly described local test. Partial items need host-specific values or a live repeat. Blocked items require provisioned services or an authorized delivery. See backend/docs/HOSTING.md for commands, configuration and provider sources.

- HJ1. Render Free supports Django, environment configuration, managed HTTPS and PostgreSQL. Its documented sleep, expiration, disk, bandwidth, build and outbound SMTP limits are recorded in the runbook. Persistent private uploads and the current STARTTLS mailer require a compatible deployment plan.
- HJ2. The opt-in hosted mode serves allowlisted public files and guarded live pages. The development workspace entry remains closed. On the isolated database under production settings, 86 guarded pages required authentication and accepted the authorized role, all 30 other-role dashboard requests were denied, 46 public registrations loaded and collected Django admin CSS was served. Six users logged in and out with CSRF enforcement. Waitress also served a real loopback HTTP request to readiness and public login, and denied an anonymous protected request. A database failure returned a generic 503. Hosted private upload integrity and sanitized error output passed. Live hostnames, secrets, durable mounts and alert receivers remain operator configuration.
- HJ3. The isolated PostgreSQL schema matched the migration graph; 91 model tables, 174 foreign keys and 75 named indexes/constraints were checked. All migrations replayed on a new scratch PostgreSQL database. A schema-only dump from the isolated DB was restored into a separate temporary cluster, augmented with a synthetic marker, dumped, restored into another empty database and the marker was read back. The recovered database had 93 tables including the marker. Production database provisioning, off-host backup scheduling and separation of production credentials need hosting access.
- HJ4. Verification and recovery messages use the configured canonical HTTPS origin and carry the single-use code separately. Local in-memory mail and destination-page checks passed. Previous invitation tests supply local notification email evidence. Sender authorization, DNS authentication, hosted delivery and inbox placement remain open. No live mail was sent during this audit.
- HJ5. UTF-8 dependencies, hosted dependencies, build/start commands, collectstatic, frontend configuration, a reviewed migration procedure and a separate-account administrator bootstrap are documented. The startup path ran locally; the senior-admin command succeeded on synthetic accounts in the disposable migrated database. The final regression run passed all 154 selected tests and Django system checks. Hosted Linux build, external HTTPS/API smoke checks, six-role login/logout, mailbox and post-redeploy record/file persistence need live confirmation.

J1 12/12, J2 13/20, J3 7/11, J4 0/7, J5 9/15. Section J has 41/65 verified (63.1%), 12 partial and 12 blocked. Overall coverage is 490/634 (77.3%), or 490/633 applicable (77.4%).

### Section K and four-role presentation release, 2026-12-12

The four-role release uses School Administrator, Teacher, Student and Parent/Guardian. All six roles continue to receive regression coverage. Public HTTPS deployment is blocked on an operator-controlled repository, Render service, Neon demonstration database and verified Resend sender. No public URL has been verified, no hosted credentials were used, and no paid resources were provisioned.

- KR1 (19/19). The complete Django suite ran against a freshly initialized, private loopback PostgreSQL cluster. Django created its own isolated test database. All 474 tests passed, with clean system checks. Tests exercised accounts, onboarding, academic records, notifications, private files and school boundaries.
- KR2 (19/19). Chrome submitted signup, activated the synthetic account using its local mailbox message, and logged in, selected/opened the authorized workspace and logged out as all six roles. Each logged-out session received 401. The final responsive sweep covered all 86 guarded pages at 360, 768 and 1366 pixels. Earlier role acceptance records supply interaction evidence for roster filters, submission, quiz, grading and the guardian-link request. A two-pixel mobile breadcrumb overflow was fixed and rechecked.
- KR3 (11/12). PostgreSQL persistence, appropriate audiences, wrong-role denial and post-logout denial passed locally. A previous SMTP verification reached Gmail Primary. The new HTTPS provider passed mocked acceptance and failure tests. Actual receipt from the hosted Resend configuration remains partial pending an authorized send.
- KR4 (18/18). A single four-role test created the academic structure, assigned the teacher and enrolled the student. The same activity went from hidden draft to publication, student link submission, grading and release. The linked guardian received the released score and notification, with unreleased feedback kept private.
- KR5 (11/12). All 269 API patterns resolved to their registered views. All 27 JavaScript files passed syntax checks. All 258 final browser loads had stylesheets and resolvable local links, without horizontal overflow or recorded JavaScript exceptions. The Developer migration-status panel appropriately required an access grant. The local hosted profile passed readiness, public login, role denial, canonical origin and link-only submission checks. Production configuration remains partial until exercised on the assigned public service. Backup and restoration instructions and the prior synthetic restore exercise are in backend/docs/HOSTING.md.

The release package includes render.yaml, build.sh, server-side HTTPS mail, hosted DATABASE_URL support, private-upload eligibility and an operator-only fictional-school provisioner. The provisioner was tested on a disposable database, including repeat refusal and four logins. See docs/DEPLOYMENT_GUIDE.md and docs/ACCEPTANCE_TESTS.md. Section K is 78/80 (97.5%). Overall coverage is 557/634 (87.9%), or 557/633 applicable (88.0%).
