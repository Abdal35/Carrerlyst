from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from careers.models import Profile,SearchRun,RequestWindow,FeedCache
from careers.services.aggregation import refresh
class Command(BaseCommand):
    help="Refresh completed profiles daily; optional limit for testing."
    def add_arguments(self,parser):parser.add_argument("--limit",type=int,default=0)
    def handle(self,*args,**opts):
        now=timezone.now()
        RequestWindow.objects.filter(expires_at__lt=now-timedelta(days=2)).delete()
        FeedCache.objects.filter(fetched_at__lt=now-timedelta(days=7)).delete()
        refresh(None,{},public=True)
        n=0
        for p in Profile.objects.select_related("user").order_by("id").iterator(chunk_size=100):
            if not p.data.get("role") or not p.data.get("skills"):continue
            if SearchRun.objects.filter(user=p.user,created_at__gte=timezone.now()-timedelta(hours=20)).exists():continue
            refresh(p.user,p.data);n+=1
            if opts["limit"] and n>=opts["limit"]:break
        self.stdout.write(f"Refresh cycle completed for {n} profiles.")
