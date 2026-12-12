from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST
from django.views.decorators.cache import never_cache
from accounts.views import read_json
from academics.enrollment_views import get_role_membership
from .models import AccessibilityPreference
from .ai_service import LANGUAGES

DEFAULTS = {'text_size': 100, 'preferred_language': 'en',
            'read_aloud_enabled': True, 'speech_rate': Decimal('1.00')}


def validate_preferences(data):
    if not isinstance(data, dict) or not data or set(data) - set(DEFAULTS):
        raise ValueError('Provide only supported preference fields.')
    result = dict(data)
    if 'text_size' in data and (type(data['text_size']) is not int or not 100 <= data['text_size'] <= 200):
        raise ValueError('Text size must be an integer from 100 to 200.')
    if 'preferred_language' in data and (not isinstance(data['preferred_language'], str) or data['preferred_language'] not in LANGUAGES):
        raise ValueError('Unsupported language.')
    if 'read_aloud_enabled' in data and type(data['read_aloud_enabled']) is not bool:
        raise ValueError('Read-aloud setting must be boolean.')
    if 'speech_rate' in data:
        if type(data['speech_rate']) not in (int, float):
            raise ValueError('Speech rate must be a number.')
        try:
            rate = Decimal(str(data['speech_rate']))
            if not rate.is_finite() or not Decimal('0.50') <= rate <= Decimal('2.00') or rate != rate.quantize(Decimal('0.01')):
                raise ValueError('Speech rate must be 0.50 to 2.00 with at most two decimal places.')
        except InvalidOperation as exc:
            raise ValueError('Invalid speech rate.') from exc
        result['speech_rate'] = rate
    return result


def serialize_preferences(record=None):
    values = {key: getattr(record, key) if record else default for key, default in DEFAULTS.items()}
    values['speech_rate'] = float(values['speech_rate'])
    return {'preferences': values, 'updated_at': record.updated_at.isoformat() if record else None}


@transaction.atomic
def save_preferences(user, values):
    record, _ = AccessibilityPreference.objects.select_for_update().get_or_create(user=user)
    for key, value in values.items():
        setattr(record, key, value)
    record.save(update_fields=[*values, 'updated_at'])
    return record


@never_cache
@csrf_protect
@require_http_methods(['GET', 'PATCH'])
def student_preferences(request, role='STUDENT'):
    membership, error = get_role_membership(request, role)
    if error is not None:
        return error
    if request.method == 'GET':
        record = AccessibilityPreference.objects.filter(user_id=membership.user_id).first()
        return JsonResponse(serialize_preferences(record))
    try:
        values = validate_preferences(read_json(request))
    except ValueError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    return JsonResponse(serialize_preferences(save_preferences(request.user, values)))


@never_cache
@csrf_protect
@require_POST
def reset_student_preferences(request, role='STUDENT'):
    membership, error = get_role_membership(request, role)
    if error is not None:
        return error
    return JsonResponse(serialize_preferences(save_preferences(request.user, DEFAULTS)))
