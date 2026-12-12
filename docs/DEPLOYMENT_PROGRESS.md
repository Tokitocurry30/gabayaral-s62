# Deployment progress

| Phase | Status | Result |
|---|---|---|
| Existing role features | DONE locally | Preserved all six workspaces. Four school roles are the presentation scope. |
| Local acceptance | DONE | 474 backend tests; 258 browser page/viewport checks; six-role login, workspace selection and logout. |
| Hosting preparation | DONE locally | Render Free Blueprint, Neon URL parsing, HTTPS Resend adapter, link-only hosting mode and fictional-school provisioning. The pinned hosting dependencies resolved for Linux x86-64. |
| Hosted database and sender | BLOCKED | Supply the dedicated Neon project, verified sending domain and server-side secrets in the provider dashboards. |
| Public release | BLOCKED | Supply a private Git repository and connect it to Render. No public URL has been verified. |
| Live acceptance | NOT STARTED | Verify HTTPS, actual inbox receipt, four role workflows and synthetic-record persistence after redeploy. |

Section K is 78/80 (97.5%). The two open items are hosted verification email receipt and live production configuration. Overall checklist coverage is 557/634 (87.9%), or 557/633 applicable (88.0%). See the [release guide](DEPLOYMENT_GUIDE.md) for the exact operator steps and the [MVP plan](MVP_RELEASE_PLAN.md) for post-launch scope.
