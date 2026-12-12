# MVP release plan

1. **DONE locally** — Preserve and verify School Administrator, Teacher, Student and Parent/Guardian. Use the existing Django/PostgreSQL application, server-side guards and S6.2 layouts.
2. **DONE locally** — Exercise the four-role academic workflow, six-role authentication and 360, 768 and 1366 pixel layouts. Keep all six role regressions in future releases.
3. **DONE locally** — Prepare a Free Render Blueprint with Waitress, WhiteNoise, a Neon connection URL and server-side Resend mail. Use link submissions for the free-host presentation.
4. **BLOCKED on external access** — Connect a private source repository, create the dedicated Neon Free database, and configure a verified sender with the service operator. See the [deployment guide](DEPLOYMENT_GUIDE.md).
5. **NOT STARTED on host** — Register and verify four operator-controlled fictional identities, provision the presentation school, and repeat the acceptance script against the assigned HTTPS hostname. Release the URL only after it passes.

Post-launch backlog includes external private object storage, optional AI/SMS, and secondary platform modules. Continue preserving their existing implementations.
