from django.urls import path

from .dashboard_views import (
    platform_admin_dashboard,
    platform_service_health,
    platform_developer_dashboard,
    platform_school_directory,
    platform_account_directory,
    current_platform_roles,
)

from .governance_views import (
    workspace_requests,
    developer_requests,
    admin_governance_requests,
    review_governance_request,
    execute_workspace_deactivation,
    record_deployment_result,
    governance_history,
)

from .issue_views import (
    technical_issues,
    update_technical_issue,
)

urlpatterns = [
    path("admin/service-health/", platform_service_health, name="platform_service_health"),

    path(
        "admin/dashboard/",
        platform_admin_dashboard,
        name="platform_admin_dashboard",
    ),

    path(
        "developer/dashboard/",
        platform_developer_dashboard,
        name="platform_developer_dashboard",
    ),

    path(
        "admin/schools/",
        platform_school_directory,
        name="platform_school_directory",
    ),

    path(
        "admin/accounts/",
        platform_account_directory,
        name="platform_account_directory",
    ),

    path(
        "me/",
        current_platform_roles,
        name="current_platform_roles",
    ),

     path(
        "school/workspace-requests/",
        workspace_requests,
        name="workspace_requests",
    ),

    path(
        "developer/requests/",
        developer_requests,
        name="developer_requests",
    ),

    path(
        "admin/requests/",
        admin_governance_requests,
        name="admin_governance_requests",
    ),

    path(
        "admin/requests/<int:request_id>/review/",
        review_governance_request,
        name="review_governance_request",
    ),

    path(
        "admin/requests/<int:request_id>/deactivate/",
        execute_workspace_deactivation,
        name="execute_workspace_deactivation",
    ),

    path(
        "developer/requests/<int:request_id>/result/",
        record_deployment_result,
        name="record_deployment_result",
    ),

    path(
        "admin/requests/<int:request_id>/history/",
        governance_history,
        name="governance_history",
    ),

    path(
        "issues/",
        technical_issues,
        name="technical_issues",
    ),

    path(
        "issues/<int:issue_id>/update/",
        update_technical_issue,
        name="update_technical_issue",
    ),

]

from .role_authorization_views import role_authorizations

urlpatterns += [
    path("admin/role-authorizations/", role_authorizations, name="platform_role_authorizations"),
]

from .workspace_restoration_views import workspace_detail, restoration_requests

urlpatterns += [
    path("admin/schools/<int:school_id>/", workspace_detail, name="platform_workspace_detail"),
    path("admin/restoration-requests/", restoration_requests, name="platform_restoration_requests"),
]

from .access_views import admin_access_grants, developer_access_grants, revoke_access_grant
urlpatterns += [
    path("admin/access-grants/", admin_access_grants, name="admin_access_grants"),
    path("developer/access-grants/", developer_access_grants, name="developer_access_grants"),
    path("admin/access-grants/<int:grant_id>/revoke/", revoke_access_grant, name="revoke_access_grant"),
]

from .audit_views import audit_events, audit_event_detail, audit_export
urlpatterns += [
    path('admin/audit-events/', audit_events, name='platform_audit_events'),
    path('admin/audit-events/export/', audit_export, name='platform_audit_export'),
    path('admin/audit-events/<str:event_id>/', audit_event_detail, name='platform_audit_event_detail'),
]

from .incident_views import admin_incidents, admin_incident_detail, developer_vulnerabilities, admin_incident_action, developer_incident_action, developer_vulnerability_detail, admin_incident_history
urlpatterns += [
    path('admin/incidents/', admin_incidents),
    path('admin/incidents/<int:incident_id>/', admin_incident_detail),
    path('admin/incidents/<int:incident_id>/history/', admin_incident_history),
    path('admin/incidents/<int:incident_id>/<str:action>/', admin_incident_action),
    path('developer/vulnerabilities/', developer_vulnerabilities),
    path('developer/vulnerabilities/<int:incident_id>/', developer_vulnerability_detail),
    path('developer/vulnerabilities/<int:incident_id>/<str:action>/', developer_incident_action),
]

from .maintenance_views import platform_settings, maintenance_list, maintenance_detail, maintenance_action, maintenance_history
urlpatterns += [
    path('admin/settings/', platform_settings),
    path('admin/maintenance/', maintenance_list),
    path('admin/maintenance/<int:notice_id>/', maintenance_detail),
    path('admin/maintenance/<int:notice_id>/history/', maintenance_history),
    path('admin/maintenance/<int:notice_id>/<str:action>/', maintenance_action),
]

from .recovery_views import admin_backups, developer_backups, admin_recovery, developer_recovery, recovery_plan, recovery_review, recovery_execution
urlpatterns += [
    path('admin/backups/', admin_backups),
    path('developer/backups/', developer_backups),
    path('admin/recovery/', admin_recovery),
    path('developer/recovery/', developer_recovery),
    path('developer/recovery/<int:recovery_id>/plan/', recovery_plan),
    path('admin/recovery/<int:recovery_id>/review/', recovery_review),
    path('developer/recovery/<int:recovery_id>/execute/', recovery_execution),
]

from . import account_views
for prefix, role in [('admin', 'PLATFORM_ADMIN'), ('developer', 'PLATFORM_DEVELOPER')]:
    urlpatterns += [
        path(f'{prefix}/notifications/', account_views.notifications, {'role': role}),
        path(f'{prefix}/notifications/unread-count/', account_views.notification_count, {'role': role}),
        path(f'{prefix}/notifications/read-all/', account_views.mark_all_read, {'role': role}),
        path(f'{prefix}/notifications/events/<int:notification_id>/read/', account_views.mark_event_read, {'role': role}),
        path(f'{prefix}/notifications/<int:notification_id>/read/', account_views.mark_read, {'role': role}),
        path(f'{prefix}/profile/', account_views.profile, {'role': role}),
        path(f'{prefix}/change-password/', account_views.change_password, {'role': role}),
    ]

from .role_authorization_views import appoint_developer, revoke_developer_role, role_authorization_history
urlpatterns += [
    path('admin/role-authorizations/appoint-developer/', appoint_developer, name='appoint_developer'),
    path('admin/role-authorizations/<int:assignment_id>/revoke/', revoke_developer_role, name='revoke_developer_role'),
    path('admin/role-authorizations/<int:assignment_id>/history/', role_authorization_history, name='role_authorization_history'),
]

from .role_authorization_views import reactivate_developer
urlpatterns += [path('admin/role-authorizations/<int:assignment_id>/reactivate/', reactivate_developer, name='reactivate_developer')]

from .workspace_restoration_views import restoration_detail, restoration_review, restoration_execute, restoration_cancel
urlpatterns += [
    path("admin/restoration-requests/<int:request_id>/", restoration_detail),
    path("admin/restoration-requests/<int:request_id>/review/", restoration_review),
    path("admin/restoration-requests/<int:request_id>/execute/", restoration_execute),
    path("admin/restoration-requests/<int:request_id>/cancel/", restoration_cancel),
]

from .protected_views import protected_audit_summary
urlpatterns += [path('developer/protected/audit-summary/', protected_audit_summary)]

from .configuration_views import proposals, review_proposal, school_maintenance
urlpatterns += [
    path('admin/settings/proposals/', proposals),
    path('admin/settings/proposals/<int:proposal_id>/review/', review_proposal),
    path('school/maintenance/', school_maintenance),
]

from .issue_views import issue_detail, assign_issue, issue_history
urlpatterns += [
    path("issues/<int:issue_id>/", issue_detail, name="technical_issue_detail"),
    path("issues/<int:issue_id>/assign/", assign_issue, name="assign_technical_issue"),
    path("issues/<int:issue_id>/history/", issue_history, name="technical_issue_history"),
]

from .qa_views import changes, change_action
urlpatterns += [
    path('developer/code-changes/', changes),
    path('developer/code-changes/<int:change_id>/', change_action),
    path('developer/code-changes/<int:change_id>/<str:action>/', change_action),
    path('admin/code-changes/', changes, {'admin_endpoint': True}),
    path('admin/code-changes/<int:change_id>/', change_action, {'admin_endpoint': True}),
    path('admin/code-changes/<int:change_id>/<str:action>/', change_action, {'admin_endpoint': True}),
]

from .release_views import releases, release_detail
urlpatterns += [
    path('developer/releases/', releases),
    path('developer/releases/<int:release_id>/', release_detail),
    path('developer/releases/<int:release_id>/withdraw/', release_detail, {'withdraw':True}),
    path('admin/releases/', releases, {'admin':True}),
    path('admin/releases/<int:release_id>/', release_detail, {'admin':True}),
]

from .deployment_views import deployments
urlpatterns += [
    path('developer/deployments/', deployments),
    path('developer/deployments/<int:request_id>/', deployments),
    path('developer/deployments/<int:request_id>/validate/', deployments, {'action':'validate'}),
    path('developer/deployments/<int:request_id>/cancel/', deployments, {'action':'cancel'}),
    path('admin/deployments/', deployments, {'admin':True}),
    path('admin/deployments/<int:request_id>/', deployments, {'admin':True}),
    path('admin/deployments/<int:request_id>/cancel/', deployments, {'admin':True,'action':'cancel'}),
]

from .rollback_views import rollbacks
urlpatterns += [
    path('developer/rollbacks/', rollbacks),
    path('developer/rollbacks/<int:rollback_id>/', rollbacks),
    path('developer/rollbacks/<int:rollback_id>/<str:action>/', rollbacks),
    path('admin/rollbacks/', rollbacks, {'admin':True}),
    path('admin/rollbacks/<int:rollback_id>/', rollbacks, {'admin':True}),
    path('admin/rollbacks/<int:rollback_id>/<str:action>/', rollbacks, {'admin':True}),
]

from .database_maintenance_views import integrations, maintenance, migration_status
urlpatterns += [
    path('developer/integrations/', integrations),
    path('admin/integrations/', integrations, {'admin': True}),
    path('developer/migrations/', migration_status),
    path('admin/migrations/', migration_status, {'admin': True}),
    path('developer/maintenance-requests/', maintenance),
    path('developer/maintenance-requests/<int:maintenance_id>/', maintenance),
    path('developer/maintenance-requests/<int:maintenance_id>/cancel/', maintenance, {'action':'cancel'}),
    path('admin/maintenance-requests/', maintenance, {'admin':True}),
    path('admin/maintenance-requests/<int:maintenance_id>/', maintenance, {'admin':True}),
    path('admin/maintenance-requests/<int:maintenance_id>/review/', maintenance, {'admin':True,'action':'review'}),
    path('admin/maintenance-requests/<int:maintenance_id>/cancel/', maintenance, {'admin':True,'action':'cancel'}),
]

from .recovery_views import recovery_detail, recovery_validation_review
urlpatterns += [
    path('admin/recovery/<int:recovery_id>/', recovery_detail),
    path('developer/recovery/<int:recovery_id>/', recovery_detail, {'developer': True}),
    path('admin/recovery/<int:recovery_id>/validation-review/', recovery_validation_review),
]

from .documentation_views import documentation
urlpatterns += [
    path('developer/documentation/', documentation),
    path('developer/documentation/<int:document_id>/', documentation),
    path('developer/documentation/<int:document_id>/submit/', documentation, {'action':'submit'}),
    path('developer/documentation/<int:document_id>/revise/', documentation, {'action':'revise'}),
    path('admin/documentation/', documentation, {'admin':True}),
    path('admin/documentation/<int:document_id>/', documentation, {'admin':True}),
    path('admin/documentation/<int:document_id>/review/', documentation, {'admin':True,'action':'review'}),
]
