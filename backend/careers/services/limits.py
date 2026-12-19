"""Database-backed request limits shared across WSGI workers."""
import hashlib
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from careers.models import RequestWindow

def allow(scope, identity, count=1, seconds=60):
    key=hashlib.sha256((scope+":"+str(identity)).encode()).hexdigest()
    now=timezone.now()
    with transaction.atomic():
        obj,_=RequestWindow.objects.select_for_update().get_or_create(key=key, defaults={"expires_at":now+timedelta(seconds=seconds),"count":0})
        if obj.expires_at<=now:
            obj.count=0
            obj.expires_at=now+timedelta(seconds=seconds)
        if obj.count>=count:return False
        obj.count+=1
        obj.save(update_fields=["count","expires_at"])
        return True
