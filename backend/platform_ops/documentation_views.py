"""Versioned technical records. No audit mutation or file execution."""
from django.db import transaction, IntegrityError
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from accounts.views import read_json
from .permissions import require_platform_admin, require_platform_developer
from .admin_revocation_service import lock_admin_lifecycle
from .governance_service import valid_text
from .models import TechnicalDocument, TechnicalDocumentRevision, TechnicalDocumentHistory, CodeChange, ReleaseCandidate, PlatformRoleHistory

CATEGORIES = ('API','TEST_REPORT','RELEASE','DEPLOYMENT','RECOVERY','TECHNICAL_RECORD','AUDIT_REFERENCE')

def error(message, status=400):
    return JsonResponse({'error':message},status=status)

def serialize(r):
    return {'id':r.document_id,'revision_id':r.pk,'reference':r.document.reference,'version':r.version,'title':r.title,'category':r.category,'technical_summary':r.technical_summary,'related_record_type':r.related_record_type,'related_record_id':r.related_record_id,'status':r.status,'owner_id':r.document.owner_id,'reviewed_by_id':r.reviewed_by_id,'record_date':r.created_at.isoformat()}

def payload(data,user):
    if not all(valid_text(data.get(k),n) for k,n in [('title',200),('technical_summary',10000)]): return None
    category=data.get('category')
    if category not in CATEGORIES: return None
    kind=data.get('related_record_type',''); pk=data.get('related_record_id')
    if kind=='CODE_CHANGE': qs=CodeChange.objects.filter(owner=user)
    elif kind=='RELEASE': qs=ReleaseCandidate.objects.filter(owner=user)
    elif kind=='' and pk is None: qs=None
    else: return None
    if qs is not None:
        last=PlatformRoleHistory.objects.filter(assignment__user=user,assignment__role='PLATFORM_DEVELOPER',action='REACTIVATE').order_by('-created_at','-pk').first()
        if last: qs=qs.filter(created_at__gt=last.created_at)
    if qs is not None and (type(pk) is not int or not qs.filter(pk=pk).exists()): return None
    return dict(title=data['title'].strip(),technical_summary=data['technical_summary'].strip(),category=category,related_record_type=kind,related_record_id=pk)

@never_cache
@csrf_protect
@require_http_methods(['GET','POST'])
@transaction.atomic
def documentation(request, document_id=None, action=None, admin=False):
    lock_admin_lifecycle()
    _,denied=(require_platform_admin if admin else require_platform_developer)(request)
    if denied is not None: return denied
    qs=TechnicalDocument.objects.all()
    if not admin:
        qs=qs.filter(owner=request.user)
        latest=PlatformRoleHistory.objects.filter(assignment__user=request.user,assignment__role='PLATFORM_DEVELOPER',action='REACTIVATE').order_by('-created_at','-pk').first()
        if latest: qs=qs.filter(created_at__gt=latest.created_at)
    if request.method=='GET':
        if action: return error('Method not allowed.',405)
        if document_id is not None:
            doc=qs.filter(pk=document_id).first()
            if not doc: return error('Not found.',404)
            return JsonResponse({'document':serialize(doc.revisions.order_by('-version').first()),'revisions':[serialize(r) for r in doc.revisions.order_by('-version')], 'history':[{'version':h.revision.version,'action':h.action,'created_at':h.created_at.isoformat(),**({'reason':h.reason,'actor_id':h.actor_id} if admin else {})} for h in TechnicalDocumentHistory.objects.filter(revision__document=doc).order_by('-pk')[:100]]})
        from django.db.models import OuterRef, Subquery, Q
        latest=TechnicalDocumentRevision.objects.filter(document_id=OuterRef('document_id')).order_by('-version').values('pk')[:1]
        rows=TechnicalDocumentRevision.objects.filter(document__in=qs,pk=Subquery(latest)).select_related('document')
        category=request.GET.get('category','ALL'); status=request.GET.get('status','ALL')
        if category!='ALL':
            if category not in CATEGORIES: return error('Invalid category.')
            rows=rows.filter(category=category)
        if status!='ALL':
            if status not in ('DRAFT','SUBMITTED','PUBLISHED','RETURNED'): return error('Invalid status.')
            rows=rows.filter(status=status)
        search=request.GET.get('search','')[:200]
        if search: rows=rows.filter(Q(title__icontains=search)|Q(document__reference__icontains=search))
        try: page=int(request.GET.get('page','1'))
        except ValueError: return error('Invalid page.')
        if not 1<=page<=100000: return error('Invalid page.')
        return JsonResponse({'total':rows.count(),'page':page,'page_size':50,'documents':[serialize(r) for r in rows.order_by('-pk')[(page-1)*50:page*50]]})
    data=read_json(request)
    if not isinstance(data,dict): return error('JSON object required.')
    if document_id is None:
        if admin or action: return error('Method not allowed.',405)
        fields=payload(data,request.user)
        if fields is None or not valid_text(data.get('reference'),100): return error('Invalid documentation fields.')
        try:
            with transaction.atomic():
                doc=TechnicalDocument.objects.create(reference=data['reference'].strip(),owner=request.user)
                r=TechnicalDocumentRevision.objects.create(document=doc,version=1,**fields)
        except IntegrityError: return error('Reference already exists.',409)
        TechnicalDocumentHistory.objects.create(revision=r,actor=request.user,action='CREATE')
        return JsonResponse({'document':serialize(r)},status=201)
    doc=qs.select_for_update().filter(pk=document_id).first()
    if not doc: return error('Not found.',404)
    r=doc.revisions.order_by('-version').first()
    if type(data.get('version')) is not int or data['version']!=r.version: return error('Current version required.',409)
    if action=='review' and admin:
        if doc.owner_id==request.user.pk: return error('Independent review required.',403)
        if r.status!='SUBMITTED': return error('Not submitted.',409)
        if data.get('decision') not in ('PUBLISH','RETURN') or not valid_text(data.get('reason'),2000): return error('Decision and reason required.')
        r.status='PUBLISHED' if data['decision']=='PUBLISH' else 'RETURNED'; r.reviewed_by=request.user
        r.save(update_fields=['status','reviewed_by'])
        event=data['decision']; reason=data['reason'].strip()
    elif action=='submit' and not admin:
        if r.status!='DRAFT': return error('Draft required.',409)
        r.status='SUBMITTED'; r.save(update_fields=['status']); event='SUBMIT'; reason=''
    elif action=='revise' and not admin:
        if r.status not in ('DRAFT','RETURNED','PUBLISHED'): return error('Review pending.',409)
        fields=payload(data,request.user)
        if fields is None: return error('Invalid documentation fields.')
        r=TechnicalDocumentRevision.objects.create(document=doc,version=r.version+1,**fields); event='REVISE'; reason=''
    else: return error('Method not allowed.',405)
    TechnicalDocumentHistory.objects.create(revision=r,actor=request.user,action=event,reason=reason)
    return JsonResponse({'document':serialize(r)})
