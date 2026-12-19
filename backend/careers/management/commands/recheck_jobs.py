"""Revalidate stored JSearch IDs within a configurable API-credit budget."""
from django.core.management.base import BaseCommand
from django.utils import timezone
from careers.models import Job
from careers.services.integrations import configs
from careers.services.providers import http
from careers.services.lifecycle import active_filter,deadline
from datetime import timedelta
from collections import defaultdict
class Command(BaseCommand):
    help="Recheck JSearch listings. Each ID may consume a provider credit."
    def add_arguments(self,parser):parser.add_argument("--limit",type=int,default=20)
    def handle(self,*args,**opts):
        c=next((x for x in configs() if x["provider"]=="jsearch" and x.get("key")),None)
        if not c:return
        now=timezone.now(); batches=defaultdict(list); limit=max(0,min(100,int(opts["limit"])))
        if not limit:return
        for j in Job.objects.filter(active_filter(now),last_seen__lte=now-timedelta(hours=24)).order_by("last_seen").iterator():
            ident=j.metadata.get("providerJobId")
            if ident and j.metadata.get("provider")=="jsearch":
                batches[j.metadata.get("providerCountry","pk")].append(j);limit-=1
                if not limit:break
        for country,rows in batches.items():
            for offset in range(0,len(rows),20):
                batch=rows[offset:offset+20]
                try:
                    b=http("https://api.openwebninja.com/jsearch/job-details",{"job_id":",".join(j.metadata["providerJobId"] for j in batch),"country":country},headers_extra={"x-api-key":c["key"]},timeout=15)
                    data=b.get("data")
                    if b.get("status")!="OK" or not isinstance(data,list):continue
                    found={x.get("job_id"):x for x in data if isinstance(x,dict)}
                    for j in batch:
                        x=found.get(j.metadata["providerJobId"])
                        # Omission on a successful details response is provider's closure signal.
                        if not x:
                            if set(j.sources)<= {"JSearch","LinkedIn","Indeed"}:Job.objects.filter(pk=j.pk,last_seen=j.last_seen).update(is_active=False)
                        else:
                            end=deadline(x.get("job_expiration_datetime_utc") or x.get("job_expiration_timestamp")) or j.expires_at
                            Job.objects.filter(pk=j.pk,last_seen=j.last_seen).update(last_seen=now,expires_at=end,is_active=not end or end>now)
                except Exception:self.stderr.write("JSearch recheck unavailable; no listings marked closed.")
