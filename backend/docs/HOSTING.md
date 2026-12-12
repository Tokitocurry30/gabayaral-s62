# GabayAral S6.2 presentation deployment

## Service and capacity

Render Free is a candidate for a time-limited presentation. Its Python web service supports environment secrets and managed HTTPS. It sleeps after 15 idle minutes and a cold start can take about a minute. Free PostgreSQL is separate from the web process, holds 1 GB and expires after 30 days. Schedule the demonstration and export before expiry. The free service has ephemeral disk, no persistent volume, no shell or one-off jobs, and blocks outbound SMTP on ports 25, 465 and 587. The four-role presentation uses Neon PostgreSQL, Resend over HTTPS, and link submissions. See the [presentation deployment guide](../../docs/DEPLOYMENT_GUIDE.md). [Render free plan](https://render.com/docs/free)

The Hobby build pipeline includes 500 minutes per month. Builds time out after 120 minutes and have a 16 GB disk limit. Check remaining bandwidth, instance hours and build allowance in the actual workspace before scheduling. [Build limits](https://render.com/docs/build-pipeline) · [Outbound bandwidth](https://render.com/docs/outbound-bandwidth)

## Release configuration

Deploy from the repository root with both `frontend/` and `backend/` in the artifact. The local verification used Python 3.15.2 and PostgreSQL 18. Check the selected Linux runtime and dependency wheels during the first remote build. Set secrets in the host dashboard. [Environment variables](https://render.com/docs/configure-environment-variables)

| Variable | Value or purpose |
|---|---|
| GABAYARAL_ENVIRONMENT, GABAYARAL_HOSTED_FRONTEND, DJANGO_DEBUG | PRODUCTION, true, False |
| DJANGO_SECRET_KEY | Generate a unique deployment secret in the host secret manager and keep it stable across redeploys. |
| DJANGO_ALLOWED_HOSTS | Comma-separated exact public hostnames. |
| DJANGO_CSRF_TRUSTED_ORIGINS, GABAYARAL_PUBLIC_ORIGIN | The actual HTTPS origin, including scheme. The latter supplies verification and reset page links. The single-use code travels separately in the email body. |
| DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT | Managed PostgreSQL connection fields. Use a dedicated production database and a separately credentialed test database. |
| DB_SSLMODE | Use the provider's required PostgreSQL TLS mode and CA configuration. Prefer verify-full where supported. |
| GABAYARAL_PRIVATE_SUBMISSION_ROOT | Existing private, writable persistent directory outside the static and frontend roots. Verify the actual mount survives restart. With no configured storage, hosted upload requests report unavailable. |
| GABAYARAL_SMTP_HOST, GABAYARAL_SMTP_PORT, GABAYARAL_SMTP_USER, GABAYARAL_SMTP_PASSWORD, GABAYARAL_FROM_EMAIL | Verified sender and STARTTLS credentials on a host permitting the connection. Configure the sending domain with the provider and check SPF, DKIM and DMARC alignment in received headers. |
| GABAYARAL_FRONTEND_ROOT | Optional absolute path to the packaged S6.2 frontend. The default resolves relative to the repository. |
| PORT | Assigned by the web-service host. |

Build from repository root:

```sh
python -m pip install -r backend/requirements-hosting.txt && python backend/manage.py collectstatic --noinput && python backend/manage.py check
```

For a managed, HTTPS-only public ingress that redirects HTTP and prevents direct public access to the listener, start the WSGI service with:

```sh
cd backend && python -m waitress --listen=0.0.0.0:$PORT --url-scheme=https config.wsgi:application
```

Waitress receives plain HTTP on the private hop. Verify the provider's public HTTP redirect, certificate, secure cookies and CSRF origin on the final hostname. A different ingress needs its own verified TLS/proxy settings. WhiteNoise serves collected Django static files under /static/. App assets use the explicit Django allowlist. All workspace HTML goes through the role and school guard. Keep the source frontend directory private to the application.

Use /api/health/ready/ for the host readiness check. It returns 503 if a database query fails. /api/health/ is the process liveness endpoint. Route the production log event “GabayAral HTTP failure” to the host alert destination, then verify alert receipt. Review ingress log redaction separately.

## Migrations, bootstrap and recovery

1. Confirm the release commit, database name, endpoint, permissions and backup destination. Run `python backend/manage.py showmigrations --plan` and review `python backend/manage.py migrate --plan` on the intended database.
2. Before updating an existing deployment, take a custom-format PostgreSQL dump with a compatible client and private credentials. Back up the private upload volume at a coordinated point in time. Encrypt both off-host, restrict access and record retention and restore-test dates.
3. Run `python backend/manage.py migrate --noinput` once from a trusted release runner, followed by `python backend/manage.py migrate --check`. Keep resets and data seeding outside the deployment path. Render Free needs a trusted external runner with authorized database connectivity for these operator commands.
4. On first deployment, an operator runs `python backend/manage.py createsuperuser` interactively. A separate target account completes registration and verifies its email. Use `python backend/manage.py authorize_senior_admin --actor-email OPERATOR_EMAIL --target-email TARGET_EMAIL --reason "Initial platform administration" --confirm` from the trusted runner. Confirm the role history and test the target's platform login.
5. For a recovery rehearsal, run `pg_dump --format=custom --file=backup.dump --dbname=SOURCE_DATABASE` with credentials supplied by a protected connection profile. Restore into a separate empty scratch database with `pg_restore --exit-on-error --single-transaction --no-owner --no-acl --dbname=SCRATCH_DATABASE backup.dump`. Check migration history, row counts, constraints and a known record. Restore the matching private files into an isolated directory and verify one authorized download. Preserve the original service during the rehearsal.

## Live acceptance

From the public URL, check the landing page, login, static assets and readiness, then log in and out with six authorized synthetic role accounts. Check each role's dashboard and wrong-role denial. Verify one synthetic database record and private attachment after a service restart or redeploy. With a designated test inbox and send approval, exercise verification, recovery and an opted-in Teacher invitation. Record message arrival, folder, sender authentication and the final HTTPS link destination. Remove synthetic fixtures according to the operator's retention policy.
