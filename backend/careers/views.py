import json,re
from datetime import timedelta
from functools import wraps
from django.contrib.auth import authenticate,login,logout,get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import JsonResponse,HttpResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from django.utils import timezone
from django.db import IntegrityError,DatabaseError,transaction
from django.db.models import Q
import logging
logger=logging.getLogger(__name__)
from django.shortcuts import get_object_or_404
from .models import Profile,Job,SavedJob,Resume,SearchRun,AIUsage
from .services.matching import match
from .services.lifecycle import active_filter
from .services.cv_import import import_cv

from .services.aggregation import refresh
from .services.integrations import configs, is_configured, AI_PROVIDERS
from .services.limits import allow
from .services.providers import description_text, safe_url
from .services.resumes import base_resume,draft,pdf,reference,sanitized_resume,validate_photo,TEMPLATES
def error(message,status=400): return JsonResponse({"error":message},status=status)
def read(request):
    obj=json.loads(request.body or b"{}")
    if not isinstance(obj,dict): raise ValueError("Expected a JSON object.")
    return obj
def authenticated(fn):
    @wraps(fn)
    def wrapped(request,*args,**kwargs):
        if not request.user.is_authenticated:return error("Sign in to continue.",401)
        try:return fn(request,*args,**kwargs)
        except (ValueError,ValidationError,TypeError,AttributeError) as e: return error(str(e)[:300])
    return wrapped
def reserve_ai(user):
    import os
    limit=max(1,int(os.getenv("AI_DAILY_LIMIT", "10")))
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=user.pk)
        count=AIUsage.objects.filter(user=user,created_at__gte=timezone.now()-timedelta(days=1)).count()
        if count>=limit: raise ValueError("Daily AI request limit reached. You can still edit and download manually.")
        AIUsage.objects.create(user=user)
def get_profile(user): return Profile.objects.get_or_create(user=user)[0]
def job_data(j): return {**{k:v for k,v in j.metadata.items() if k not in ("providerJobId","providerCountry","provider")}, "expires":j.expires_at or j.metadata.get("expires",""),"id":j.pk,"title":j.title,"company":j.company,"location":j.location,"url":j.url,"description":description_text(j.description),"source":j.source,"sources":j.sources,"mode":j.mode,"employment":j.employment,"posted":j.posted,"last_seen":j.last_seen,"discovery":j.discovery}
def resume_data(r): return {**r.data,"id":r.pk,"job_id":r.job_id,"updated_at":r.updated_at}
@ensure_csrf_cookie
@require_http_methods(["GET"])
def session(request): return JsonResponse({"user":{"name":request.user.first_name,"email":request.user.email,"admin":request.user.is_staff} if request.user.is_authenticated else None})
@require_http_methods(["POST"])
def sign_in(request):
    try:
        d=read(request); email=str(d.get("email","")).strip().lower()[:150]; password=d.get("password","")
        if not isinstance(password,str) or len(password)>1024:return error("Invalid credentials.")
        if not allow("login",email,8,300):return error("Too many attempts. Wait five minutes and try again.",429)
        user=authenticate(request,username=email,password=password)
        if not user:return error("Invalid email or password.",401)
        login(request,user);return JsonResponse({"ok":True})
    except (ValueError,TypeError):return error("Invalid credentials.")
@require_http_methods(["POST"])
def register(request):
    try:
        d=read(request);email=str(d.get("email","")).strip().lower();name=str(d.get("name","")).strip()[:150];pw=str(d.get("password",""))
        from django.core.validators import validate_email
        validate_email(email)
        if not name or len(pw)>1024:return error("Enter your name and a valid password.")
        if not allow("register",email,3,600):return error("Too many registration attempts. Try again later.",429)
        validate_password(pw,user=get_user_model()(username=email,email=email,first_name=name))
        if len(email)>150:return error("Email is too long.")
        with transaction.atomic():
            user=get_user_model().objects.create_user(username=email,email=email,password=pw,first_name=name)
            Profile.objects.create(user=user,data={"name":name,"email":email})
        login(request,user);return JsonResponse({"ok":True},status=201)
    except IntegrityError:return error("This email already has an account.",409)
    except (ValueError,ValidationError) as e:return error("; ".join(e.messages) if isinstance(e,ValidationError) else str(e))
@require_http_methods(["POST"])
def sign_out(request):logout(request);return JsonResponse({"ok":True})
@authenticated
@require_http_methods(["GET","PUT"])
def profile(request):
    p=get_profile(request.user)
    if request.method=="PUT":
        d=read(request);
        if not all(isinstance(d.get(k),str) and d[k].strip() for k in ('name','role','skills')):return error('Full name, target role and skills are required.')
        fields=("name","email","phone","location","role","skills","summary","experience","education","projects","certifications","languages","links","interests","years","seniority","work_mode","employment","preferred_location")
        p.data={k:d.get(k,"")[:12000] if isinstance(d.get(k),str) else "" for k in fields};p.data["photo"]=validate_photo(d.get("photo"));p.data["consent"]=d.get("consent") is True;p.save()
    return JsonResponse(p.data)
@require_http_methods(["GET"])
def source_status(request):
    run=SearchRun.objects.filter(user=request.user).order_by("-created_at").first() if request.user.is_authenticated else None
    cs=configs(include_disabled=True)
    def status(c):
        return {"name":c["label"],"provider":c["provider"],"configured":is_configured(c),"enabled":c["enabled"]}
    payload={"sources":[status(c) for c in cs if c["provider"] not in AI_PROVIDERS],
             "active_count":sum(c["enabled"] and is_configured(c) for c in cs if c["provider"] not in AI_PROVIDERS)}
    if request.user.is_authenticated:
        payload.update({"models":[{**status(c),"model":c["model"],"vision":c["vision"]} for c in cs if c["provider"] in AI_PROVIDERS],"last_run":run.statuses if run else [],"last_updated":run.created_at if run else None})
    return JsonResponse(payload)
@require_http_methods(["POST"])
def public_sync(request):
    if not allow("public-feed","all",seconds=1800):
        return JsonResponse({"statuses":[],"message":"Shared feed recently checked; showing stored current listings."})
    try:return JsonResponse({"statuses":refresh(None,{},public=True)})
    except DatabaseError:return error("Job refresh temporarily unavailable.",503)
@authenticated
@require_http_methods(["POST"])
def cv_import(request):
    file=request.FILES.get("cv"); ai=request.POST.get("ai_consent")=="1"
    if not file:return error("Upload a CV first.")
    if not allow("cv-import",request.user.pk,5,300):return error("Too many uploads. Try again shortly.",429)
    if ai:reserve_ai(request.user)
    values,method=import_cv(file,ai,configs() if ai else ())
    if not values:return error("No profile fields found. Try a different CV or fill your profile manually.")
    return JsonResponse({"fields":values,"method":method})
@authenticated
@require_http_methods(["POST"])
def sync(request):
    prof=get_profile(request.user); p=prof.data
    if not p.get("role") or not p.get("skills"): p={}
    last=SearchRun.objects.filter(user=request.user).order_by("-created_at").first()
    if last and last.created_at>=prof.updated_at and timezone.now()-last.created_at<timedelta(seconds=30):return JsonResponse({"statuses":last.statuses,"message":"Recent refresh reused."})
    if not allow("job-refresh",request.user.pk,5,300):return error("Refresh limit reached. Stored jobs are still available.",429)
    try: return JsonResponse({"statuses":refresh(request.user,p)})
    except DatabaseError:
        logger.exception("Job refresh database operation failed")
        return error("Job refresh temporarily busy. Existing matches remain available; retry shortly.",503)
def profile_match(request):
    p=get_profile(request.user).data if request.user.is_authenticated else {}
    return p if p.get("role") and p.get("skills") else {}
def scored(j,p,saved):
    d=job_data(j)
    score=match(d,p) if p else {"score":None,"matched":[],"gaps":[],"reasons":[],"related":False,"compatible":False}
    return {**d,**score,"saved":j.pk in saved}
@require_http_methods(["GET"])
def jobs(request):
    p=profile_match(request); q=request.GET.get("q","").lower().strip()[:150]; mode=request.GET.get("mode",""); broad=request.GET.get("broader")=="1"; saved_only=request.GET.get("saved")=="1"; discoveries=request.GET.get("discoveries")=="1"; source=request.GET.get("source","")
    browse=request.GET.get("all")=="1" or not p
    if saved_only and not request.user.is_authenticated:return error("Sign in to see saved jobs.",401)
    saved=set(SavedJob.objects.filter(user=request.user).values_list("job_id",flat=True)) if request.user.is_authenticated else set()
    qs=Job.objects.filter(active_filter(timezone.now()))
    if saved_only:qs=qs.filter(pk__in=saved)
    if not discoveries and not saved_only:qs=qs.filter(discovery=False)
    if mode:qs=qs.filter(mode__iexact=mode)
    for word in q.split(): qs=qs.filter(Q(title__icontains=word)|Q(company__icontains=word)|Q(description__icontains=word)|Q(location__icontains=word))
    try:page=max(1,int(request.GET.get("page",1)))
    except ValueError:return error("Invalid page.")
    size=24
    if browse and not source:
        from django.db.models.functions import Coalesce
        total=qs.count()
        selected=qs.order_by(Coalesce("posted","last_seen").desc(),"-pk")[(page-1)*size:page*size]
        return JsonResponse({"items":[scored(j,p,saved) for j in selected],"total":total,"match_scope":"all","page":page,"pages":max(1,(total+size-1)//size)})
    result=[]; related=[]; scope="all" if browse else "broader" if broad else "strict"
    for j in qs.iterator(chunk_size=300):
        if source and source not in j.sources and source!=j.source:continue
        if q and not all(x in (j.title+" "+j.company+" "+j.description+" "+j.location).lower() for x in q.split()):continue
        item=match({"title":j.title,"description":j.description,"location":j.location,"mode":j.mode,"employment":j.employment},p) if p else {"score":None,"related":False,"compatible":False}
        item["job"]=j
        if not saved_only and not browse:
            if not item["related"]:continue
            if not broad and not item["compatible"]:continue
            if not broad and item["score"]<35:related.append(item);continue
        result.append(item)
    if not result and related and not saved_only and not browse:result=related;scope="related"
    result.sort(key=lambda j:((j["score"] or 0) if not browse else 0,j["job"].posted or j["job"].last_seen),reverse=True)
    try:page=max(1,int(request.GET.get("page",1)))
    except ValueError: return error("Invalid page.")
    size=24
    return JsonResponse({"items":[scored(x["job"],p,saved) for x in result[(page-1)*size:page*size]],"total":len(result),"match_scope":scope,"page":page,"pages":max(1,(len(result)+size-1)//size)})
@require_http_methods(["GET"])
def job_detail(request,pk):
    j=Job.objects.filter(active_filter(timezone.now()),pk=pk).first()
    if not j:return error("This listing is no longer available.",404)
    saved={pk} if request.user.is_authenticated and SavedJob.objects.filter(user=request.user,job_id=pk).exists() else set()
    return JsonResponse(scored(j,profile_match(request),saved))
@authenticated
@require_http_methods(["POST"])
def save_job(request,pk):
    j=get_object_or_404(Job,active_filter(timezone.now()),pk=pk);obj,created=SavedJob.objects.get_or_create(user=request.user,job=j)
    if not created:obj.delete()
    return JsonResponse({"saved":created})
@authenticated
@require_http_methods(["GET","POST"])
def resumes(request):
    if request.method=="GET":return JsonResponse({"items":[resume_data(r) for r in Resume.objects.filter(user=request.user).order_by("-updated_at")[:100]]})
    d=read(request);p=get_profile(request.user).data
    if not p.get("role") or not p.get("skills"):return error("Complete your role and skills first.")
    j=get_object_or_404(Job,active_filter(timezone.now()),pk=d["job_id"],discovery=False) if d.get("job_id") else None
    jd=job_data(j) if j else None
    r=base_resume(p,jd,d.get("template","executive")); warning=""
    if d.get("ai") is True and p.get("consent") is True:
        try:
            reserve_ai(request.user)
            r=draft(p,jd,r,"Create a polished truthful resume tailored to the job." if j else "Create a polished profile resume.","",[],configs())
        except ValueError as e: warning=str(e)
    obj=Resume.objects.create(user=request.user,job=j,data=r)
    return JsonResponse({**resume_data(obj),"warning":warning},status=201)
@authenticated
@require_http_methods(["GET","PUT","DELETE"])
def resume_detail(request,pk):
    r=get_object_or_404(Resume,pk=pk,user=request.user)
    if request.method=="DELETE":r.delete();return JsonResponse({"ok":True})
    if request.method=="PUT":r.data=sanitized_resume(read(request),r.data);r.save()
    return JsonResponse(resume_data(r))
@authenticated
@require_http_methods(["POST"])
def revise(request,pk):
    r=get_object_or_404(Resume,pk=pk,user=request.user);p=get_profile(request.user).data
    if p.get("consent") is not True:return error("Enable AI drafting consent in your profile first.",403)
    prompt=request.POST.get("prompt",""); file=request.FILES.get("reference")
    if not prompt and not file:return error("Enter a revision prompt or attach a reference.")
    if file and request.POST.get("reference_consent")!="1":return error("Confirm permission to send the reference to the configured AI provider.")
    text,images=reference(file);reserve_ai(request.user);data=draft(p,job_data(r.job) if r.job else None,r.data,prompt,text,images,configs())
    # Create a new version; original is retained.
    obj=Resume.objects.create(user=request.user,job=r.job,data=data)
    return JsonResponse(resume_data(obj),status=201)
@authenticated
@require_http_methods(["GET"])
def export_pdf(request,pk):
    r=get_object_or_404(Resume,pk=pk,user=request.user)
    if not r.data.get("approved"):return error("Review and approve your resume before exporting.")
    response=HttpResponse(pdf(r.data),content_type="application/pdf")
    response["Content-Disposition"]='attachment; filename="Carrerlyst-Resume.pdf"'
    return response

@authenticated
@require_http_methods(["GET"])
def export_image(request,pk):
    import fitz
    r=get_object_or_404(Resume,pk=pk,user=request.user)
    if not r.data.get("approved"):return error("Review and approve your resume before exporting.")
    with fitz.open(stream=pdf(r.data),filetype="pdf") as doc:
        pix=doc[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False)
        png=pix.tobytes("png")
    response=HttpResponse(png,content_type="image/png")
    response["Content-Disposition"]='attachment; filename="Carrerlyst-Resume-Page-1.png"'
    return response
