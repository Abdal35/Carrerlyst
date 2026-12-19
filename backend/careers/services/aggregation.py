import concurrent.futures,hashlib,json,threading
PERSIST_LOCK=threading.Lock()
from datetime import datetime,timedelta,timezone as tz
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.db import transaction
from .providers import fetch,query_for
from .integrations import configs
from careers.models import FeedCache,Job,SearchRun
def parse_date(value):
    try:
        if str(value).isdigit():
            v=int(value); return datetime.fromtimestamp(v/1000 if v>1e11 else v,tz=tz.utc)
        d=parse_datetime(value)
        return timezone.make_aware(d,tz.utc) if d and timezone.is_naive(d) else d
    except (TypeError,ValueError,OverflowError): return None
def refresh(user,profile):
    now=timezone.now(); sources=[c for c in configs() if c["provider"] not in ("openai","groq","gemini")]; jobs=[]; statuses=[]; pending={}
    pool=concurrent.futures.ThreadPoolExecutor(max_workers=8)
    try:
        for c in sources[:15]:
            query=query_for(profile) if c["provider"] not in ("arbeitnow","greenhouse","lever") else ()
            k=hashlib.sha256(json.dumps(["metadata-v3",c["provider"],c["label"],query,c["options"]],sort_keys=True).encode()).hexdigest()
            cache=FeedCache.objects.filter(key=k).first()
            if cache and now-cache.fetched_at<timedelta(hours=1):
                jobs.extend((r,cache.fetched_at) for r in cache.rows); statuses.append({"source":c["label"],"status":"cached","count":len(cache.rows),"time":cache.fetched_at.isoformat()})
            else: pending[pool.submit(fetch,c,profile)]=(c,k,cache)
        done,unfinished=concurrent.futures.wait(pending,timeout=22)
        for f,(c,k,cache) in pending.items():
            try:
                if f not in done: raise TimeoutError()
                rows=f.result(); fetched=timezone.now()
                with PERSIST_LOCK:
                    FeedCache.objects.update_or_create(key=k,defaults={"source":c["label"],"rows":rows,"fetched_at":fetched})
                jobs.extend((r,fetched) for r in rows); statuses.append({"source":c["label"],"status":"live","count":len(rows),"time":fetched.isoformat()})
            except Exception:
                if cache: jobs.extend((r,cache.fetched_at) for r in cache.rows)
                statuses.append({"source":c["label"],"status":"unavailable","count":len(cache.rows) if cache else 0,"time":cache.fetched_at.isoformat() if cache else None})
    finally: pool.shutdown(wait=False,cancel_futures=True)
    for r,seen in jobs:
        r=dict(r); pk=r.pop("fingerprint"); r["posted"]=parse_date(r["posted"]); r["last_seen"]=seen
        with PERSIST_LOCK, transaction.atomic():
            obj=Job.objects.filter(url=r["url"]).first()
            if obj: created=False
            else: obj,created=Job.objects.get_or_create(fingerprint=pk,defaults=r)
            if not created:
                # Keep structured listings ahead of unverified discoveries and don't freshen stale cache.
                obj.sources=list(dict.fromkeys(obj.sources+r["sources"]))
                if seen>=obj.last_seen and (not r["discovery"] or obj.discovery):
                    for k,v in r.items():
                        if k!="sources": setattr(obj,k,v)
                obj.save()
    SearchRun.objects.create(user=user,statuses=statuses)
    return statuses
