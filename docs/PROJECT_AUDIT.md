# Four-role MVP inventory

The release target is a fictional presentation school on a public HTTPS service. The [master audit](../MASTER_PLATFORM_AUDIT.md) remains the item-level record across all six roles. This inventory distinguishes local acceptance from live operation.

| Status | Area | Evidence or remaining work |
|---|---|---|
| DONE locally | School Administrator | School setup, teacher assignment and student enrollment created through the academic APIs. Scoped dashboard and management access passed. |
| DONE locally | Teacher | Assigned roster, activity draft, publication, submission review, grading and release exercised using the same academic record. |
| DONE locally | Student | Draft hidden, published activity visible, HTTPS link submitted and released score visible. Tests also cover duplicate submission and student isolation. |
| DONE locally | Parent/Guardian | Earlier browser acceptance covers connection request and pending access. The linked guardian received the released score and notification while withheld feedback stayed private. |
| DONE locally | Shared services | Six-role browser login, workspace selection and logout. Registration and verification through an isolated mailbox. Static delivery, notifications and protected routes verified. |
| DONE locally | Platform roles | Platform Admin and Developer preserved and included in the six-role regression and responsive sweeps. |
| PARTIAL | Email | Server-side Resend transport accepts a provider message ID and reports transport failure. Live acceptance from the deployment is pending. |
| PARTIAL | Attachments | Durable private filesystem integration exists. The free-host profile offers link submission and disables new file uploads without private storage. |
| BLOCKED | Public deployment | No Git repository/remote in the supplied workspace and no connected hosting project, database or authenticated sender. |

No S6.1 source files were changed. Secondary AI functions, optional SMS, object storage and advanced platform work remain outside the initial presentation gate.
