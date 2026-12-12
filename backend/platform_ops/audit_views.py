"""Read-only projection of existing platform history; not a complete audit ledger."""
import csv
from datetime import date
from django.db.models import F, Value, CharField, Case, When
from django.http import HttpResponse
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.views.decorators.cache import never_cache
from .models import GovernanceHistory, TechnicalIssueHistory, IncidentHistory, MaintenanceHistory, RecoveryHistory, PlatformRoleHistory, BackupRecord, ConfigurationHistory
from .models import (CodeChangeHistory, ReleaseHistory, RollbackHistory,
                     TechnicalMaintenanceHistory, TechnicalDocumentHistory)
from .permissions import require_platform_admin

FIELDS = ('created_at', 'source', 'event_pk', 'actor_id', 'target_id', 'role_at_event', 'event_action', 'previous_status', 'new_status')
SOURCES = ('GOVERNANCE', 'TECHNICAL_ISSUE', 'SECURITY_INCIDENT', 'MAINTENANCE', 'RECOVERY', 'ROLE_AUTHORIZATION', 'BACKUP_OBSERVATION', 'CONFIGURATION')

# Historical events only: no current-state or current-role inference.
TECHNICAL_SOURCES = {
    'CODE_CHANGE': (CodeChangeHistory, 'change_id'),
    'RELEASE': (ReleaseHistory, 'release_id'),
    'ROLLBACK': (RollbackHistory, 'rollback_id'),
    'TECHNICAL_MAINTENANCE': (TechnicalMaintenanceHistory, 'maintenance_id'),
    'TECHNICAL_DOCUMENT': (TechnicalDocumentHistory, 'revision__document_id'),
}
SOURCES += tuple(TECHNICAL_SOURCES)


def history_rows(source):
    if source in TECHNICAL_SOURCES:
        model, target = TECHNICAL_SOURCES[source]
        return model.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F(target), role_at_event=Value(None, output_field=CharField()),
            event_action=F('action'),
            previous_status=Value(None, output_field=CharField()),
            new_status=Value(None, output_field=CharField())).values(*FIELDS)
    if source == 'CONFIGURATION':
        return ConfigurationHistory.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F('proposal_id'), role_at_event=F('actor_role'),
            event_action=F('action')).values(*FIELDS)
    if source == 'ROLE_AUTHORIZATION':
        return PlatformRoleHistory.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F('assignment_id'), role_at_event=F('actor_role'),
            event_action=F('action'),
            previous_status=Case(When(previous_active=True, then=Value('ACTIVE')), default=Value('INACTIVE'), output_field=CharField()),
            new_status=Case(When(new_active=True, then=Value('ACTIVE')), default=Value('INACTIVE'), output_field=CharField())).values(*FIELDS)
    if source == 'BACKUP_OBSERVATION':
        return BackupRecord.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F('pk'), actor_id=F('recorded_by_id'),
            role_at_event=Value(None, output_field=CharField()),
            event_action=Value('RECORD_OBSERVATION', output_field=CharField()),
            previous_status=Value('', output_field=CharField()), new_status=F('outcome')).values(*FIELDS)
    if source == 'GOVERNANCE':
        return GovernanceHistory.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F('governance_request_id'), role_at_event=F('actor_role'),
            event_action=F('action')).values(*FIELDS)
    if source == 'RECOVERY':
        return RecoveryHistory.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F('recovery_id'), role_at_event=F('actor_role'),
            event_action=F('action')).values(*FIELDS)
    if source == 'MAINTENANCE':
        return MaintenanceHistory.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F('announcement_id'), role_at_event=F('actor_role'),
            event_action=F('action')).values(*FIELDS)
    if source == 'SECURITY_INCIDENT':
        return IncidentHistory.objects.order_by().annotate(
            source=Value(source, output_field=CharField()), event_pk=F('pk'),
            target_id=F('incident_id'), role_at_event=F('actor_role'),
            event_action=F('action')).values(*FIELDS)
    return TechnicalIssueHistory.objects.order_by().annotate(
        source=Value(source, output_field=CharField()), event_pk=F('pk'),
        target_id=F('issue_id'), role_at_event=Value(None, output_field=CharField()),
        event_action=Value('STATUS_HISTORY', output_field=CharField())).values(*FIELDS)


def serialize(row):
    return {'id': f"{row['source']}-{row['event_pk']}",
            'source': row['source'], 'target_id': row['target_id'],
            'actor_id': row['actor_id'], 'actor_role': row['role_at_event'],
            'action': row['event_action'], 'previous_status': row['previous_status'],
            'new_status': row['new_status'], 'created_at': row['created_at'].isoformat()}


def filtered_rows(request):
    source = request.GET.get('source', 'ALL')
    if source not in ('ALL', *SOURCES):
        raise ValueError('Invalid source.')
    filters = {}
    for param, lookup in [('start_date', 'created_at__date__gte'), ('end_date', 'created_at__date__lte')]:
        if param in request.GET:
            raw = request.GET[param]
            parsed = date.fromisoformat(raw)
            if parsed.isoformat() != raw:
                raise ValueError('Dates must use YYYY-MM-DD.')
            filters[lookup] = parsed
    if filters.get('created_at__date__gte', date.min) > filters.get('created_at__date__lte', date.max):
        raise ValueError('Invalid date range.')
    for field in ('actor_id', 'target_id'):
        if field in request.GET:
            raw = request.GET[field]
            if not raw.isascii() or not raw.isdecimal() or len(raw) > 19 or not 1 <= int(raw) <= 9223372036854775807:
                raise ValueError('Invalid identifier.')
            filters[field] = int(raw)
    if 'action' in request.GET:
        action = request.GET['action']
        if not action or len(action) > 64:
            raise ValueError('Invalid action.')
        filters['event_action'] = action
    selected = SOURCES if source == 'ALL' else (source,)
    queries = [history_rows(s).filter(**filters) for s in selected]
    rows = queries[0].union(*queries[1:], all=True) if len(queries) > 1 else queries[0]
    return rows.order_by('-created_at', 'source', '-event_pk')


@never_cache
@require_GET
def audit_events(request):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    try:
        page = int(request.GET.get('page', '1'))
        if not 1 <= page <= 1000000:
            raise ValueError('Invalid page.')
        rows = filtered_rows(request)
    except (ValueError, OverflowError):
        return JsonResponse({'error': 'Invalid audit filters or page.'}, status=400)
    return JsonResponse({'total': rows.count(), 'page': page, 'page_size': 50,
                         'coverage': 'PLATFORM_HISTORY_ONLY',
                         'events': [serialize(row) for row in rows[(page-1)*50:page*50]]})


EXPORT_LIMIT = 10000


def csv_cell(value):
    if isinstance(value, str) and (value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n'))):
        return "'" + value
    return value


@never_cache
@require_GET
def audit_export(request):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    try:
        rows = filtered_rows(request)
    except (ValueError, OverflowError):
        return JsonResponse({'error': 'Invalid audit filters.'}, status=400)
    records = list(rows[:EXPORT_LIMIT + 1])
    if len(records) > EXPORT_LIMIT:
        return JsonResponse({'error': 'Export exceeds 10000 records; narrow your filters.'}, status=400)
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="gabayaral-platform-audit.csv"'
    response['X-Content-Type-Options'] = 'nosniff'
    writer = csv.writer(response)
    fields = ('id', 'source', 'target_id', 'actor_id', 'actor_role', 'action', 'previous_status', 'new_status', 'created_at')
    writer.writerow(fields)
    for row in records:
        event = serialize(row)
        writer.writerow([csv_cell(event[f]) for f in fields])
    return response


@never_cache
@require_GET
def audit_event_detail(request, event_id):
    _, error = require_platform_admin(request)
    if error is not None:
        return error
    source, sep, raw = event_id.partition('-')
    if source not in SOURCES or not sep or not raw.isascii() or not raw.isdecimal() or len(raw) > 19:
        return JsonResponse({'error': 'Event not found.'}, status=404)
    pk = int(raw)
    if not 1 <= pk <= 9223372036854775807:
        return JsonResponse({'error': 'Event not found.'}, status=404)
    row = history_rows(source).filter(pk=pk).first()
    if row is None:
        return JsonResponse({'error': 'Event not found.'}, status=404)
    return JsonResponse({'event': serialize(row), 'coverage': 'PLATFORM_HISTORY_ONLY'})
