"""Proposal records only: no runtime configuration mutation or secret storage."""
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST, require_GET
from academics.enrollment_views import get_role_membership
from .permissions import require_platform_admin
from .maintenance_views import fail, data_from, text, serialize
from .models import ConfigurationProposal, ConfigurationHistory, MaintenanceAnnouncement

AREAS = ('GENERAL_PLATFORM', 'SECURITY', 'PLATFORM_NOTIFICATIONS', 'MAINTENANCE')


def proposal_json(p):
    return {**{k:getattr(p,k) for k in ('id','area','reference','proposed_change','reason','status','requested_by_id','reviewed_by_id','review_reason')}, 'created_at':p.created_at.isoformat(), 'reviewed_at':p.reviewed_at.isoformat() if p.reviewed_at else None, 'applied':False}


def page_number(request):
    try:
        page = int(request.GET.get('page','1'))
        if 1 <= page <= 1000000:
            return page
    except ValueError:
        pass
    return None


@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def proposals(request):
    _, error = require_platform_admin(request)
    if error is not None: return error
    if request.method == 'GET':
        page = page_number(request)
        status = request.GET.get('status','ALL')
        if page is None or status not in ('ALL','PENDING','APPROVED','REJECTED'): return fail('Invalid filter.')
        qs = ConfigurationProposal.objects.all()
        if status != 'ALL': qs = qs.filter(status=status)
        return JsonResponse({'total':qs.count(),'page':page,'page_size':50,'proposals':[proposal_json(p) for p in qs.order_by('-pk')[(page-1)*50:page*50]]})
    data = data_from(request)
    if data is None or set(data)-{'area','reference','proposed_change','reason'}: return fail('Invalid proposal fields.')
    change, reason = text(data,'proposed_change',4000), text(data,'reason',4000)
    ref = data.get('reference','')
    if data.get('area') not in AREAS or not change or not reason or not isinstance(ref,str) or len(ref)>120: return fail('Invalid proposal.')
    p = ConfigurationProposal.objects.create(area=data['area'],reference=ref.strip(),proposed_change=change,reason=reason,requested_by=request.user)
    ConfigurationHistory.objects.create(proposal=p,actor=request.user,action='SUBMIT',new_status='PENDING')
    return JsonResponse({'proposal':proposal_json(p)},status=201)


@never_cache
@csrf_protect
@require_POST
@transaction.atomic
def review_proposal(request, proposal_id):
    _, error = require_platform_admin(request)
    if error is not None: return error
    data = data_from(request)
    if data is None or set(data)!={'decision','reason'} or data.get('decision') not in ('APPROVED','REJECTED') or not text(data,'reason',4000): return fail('Invalid review.')
    p = ConfigurationProposal.objects.select_for_update().filter(pk=proposal_id).first()
    if p is None: return fail('Proposal not found.',404)
    if p.requested_by_id == request.user.pk: return fail('Independent review required.',403)
    if p.status != 'PENDING': return fail('Already reviewed.',409)
    p.status=data['decision']; p.reviewed_by=request.user; p.review_reason=text(data,'reason',4000); p.reviewed_at=timezone.now(); p.save(update_fields=['status','reviewed_by','review_reason','reviewed_at'])
    ConfigurationHistory.objects.create(proposal=p,actor=request.user,action='REVIEW',previous_status='PENDING',new_status=p.status)
    return JsonResponse({'proposal':proposal_json(p)})


@never_cache
@require_GET
def school_maintenance(request):
    # Require an active school context and at least one existing school role.
    if not request.user.is_authenticated: return fail('Authentication required.',401)
    for role in ('SCHOOL_ADMIN','TEACHER','STUDENT','PARENT'):
        membership, error = get_role_membership(request,role)
        if membership is not None: break
    else: return fail('Active school access required.',403)
    page=page_number(request)
    if page is None: return fail('Invalid page.')
    qs=MaintenanceAnnouncement.objects.filter(status='PUBLISHED',audience='ALL_SCHOOL_WORKSPACES',published_at__lte=timezone.now())
    fields=('id','title','message','category','starts_at','ends_at','published_at')
    return JsonResponse({'school_id':membership.school_id,'total':qs.count(),'page':page,'page_size':50,'announcements':[{k:serialize(n)[k] for k in fields} for n in qs.order_by('-published_at','-pk')[(page-1)*50:page*50]]})
