from accounts.services.account_audit import record_change
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST

from accounts.views import read_json
from academics.enrollment_views import get_role_membership, active_student_enrollments
from schools.models import SchoolRoleAssignment


def error(message, status=400):
    return JsonResponse({'error': message}, status=status)


def serialize_profile(user, membership):
    enrollments = active_student_enrollments(membership.school_id).filter(
        section_enrollment__membership_id=membership.pk
    ).select_related('subject_offering__subject', 'subject_offering__section__grade_level').order_by('pk')
    return {'user': {'id': user.pk, 'email': user.email,
                     'first_name': user.first_name, 'last_name': user.last_name,
                     'full_name': user.get_full_name()},
            'school': {'id': membership.school_id, 'name': membership.school.name,
                       'code': membership.school.code},
            'membership_id': membership.pk, 'role': 'STUDENT',
            'offerings': [{'enrollment_id': e.pk, 'subject_offering_id': e.subject_offering_id,
                           'subject': e.subject_offering.subject.name,
                           'section': e.subject_offering.section.name,
                           'grade_level': e.subject_offering.section.grade_level.name}
                          for e in enrollments]}


@never_cache
@require_http_methods(['GET', 'PATCH'])
@csrf_protect
def student_profile(request):
    membership, denied = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if denied is not None:
        return denied
    if request.method == 'GET':
        return JsonResponse(serialize_profile(request.user, membership))
    data = read_json(request)
    if not data or set(data) - {'first_name', 'last_name'}:
        return error('Only first_name and last_name may be updated.')
    values = {}
    for key, value in data.items():
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 150 or any(ord(c) < 32 for c in value):
            return error(f'Invalid {key}.')
        values[key] = value.strip()
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.is_active or user.get_session_auth_hash() != request.user.get_session_auth_hash():
            return error('Please sign in again.', 403)
        membership, denied = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
        if denied is not None:
            return denied
        for key, value in values.items():
            setattr(user, key, value)
        user.save(update_fields=list(values))
        record_change(user,"Profile name changed")
    return JsonResponse(serialize_profile(user, membership))


@never_cache
@require_POST
@csrf_protect
def student_change_password(request):
    membership, denied = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
    if denied is not None:
        return denied
    data = read_json(request)
    keys = {'current_password', 'new_password', 'confirm_password'}
    if not data or set(data) != keys or any(not isinstance(data[k], str) or not data[k] or len(data[k]) > 1024 for k in keys):
        return error('All three password fields are required.')
    if data['new_password'] != data['confirm_password']:
        return error('New passwords do not match.')
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().get(pk=request.user.pk)
        if not user.is_active or user.get_session_auth_hash() != request.user.get_session_auth_hash():
            return error('Please sign in again.', 403)
        membership, denied = get_role_membership(request, SchoolRoleAssignment.Role.STUDENT)
        if denied is not None:
            return denied
        if not user.check_password(data['current_password']):
            return error('Current password is incorrect.')
        if data['current_password'] == data['new_password']:
            return error('Choose a different password.')
        try:
            validate_password(data['new_password'], user=user)
        except ValidationError as exc:
            return JsonResponse({'error': 'Password validation failed.', 'details': exc.messages}, status=400)
        user.set_password(data['new_password'])
        user.save(update_fields=['password'])
        record_change(user,"Password changed")
    update_session_auth_hash(request, user)
    return JsonResponse({'message': 'Password changed successfully.'})
