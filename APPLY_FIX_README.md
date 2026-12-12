# GabayAral S6.2 Fix 01 — PostgreSQL test connection

## What this patch changes

Replaces only `backend/config/frontend_views.py`. It removes two unnecessary calls to `authorization.close()` in `guarded_dashboard()` and `guarded_school_page()`. `workspace_entry()` returns a normal in-memory `HttpResponse`, not an open file stream. Closing this internal response can emit Django's `request_finished` signal and close a database connection while a `TestCase` transaction is active. The authorization checks and response content are otherwise unchanged.

## Apply safely on Windows

1. Keep the original project and current S6.2 folder as backups; do not delete either.
2. Extract this patch ZIP into the root of `GabayAral_S62_Local_Integration` (the folder that contains `backend` and `frontend`).
3. Allow Windows to replace `backend/config/frontend_views.py` only.
4. Open PowerShell in `GabayAral_S62_Local_Integration/backend`.
5. Re-run `python -B manage.py check`, then the same 110-test command.

The patch ZIP contains only this README and the one replacement source file. It contains no `.env`, credentials, database, or other project files.
