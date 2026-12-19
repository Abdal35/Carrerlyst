from django.core.management.base import BaseCommand
from careers.models import Integration
from careers.services.integrations import DEFAULTS, FREE_FEEDS, environment_options
class Command(BaseCommand):
    help="Create editable template entries in Django Admin for all supported providers."
    def handle(self,*args,**kwargs):
        import os
        for i,(provider,(model,vision)) in enumerate(DEFAULTS.items()):
            options={"app_id":"","market":"gb"} if provider=="adzuna" else {"country":"pk","pages":2,"publisher_search":True} if provider=="jsearch" else {"boards":""} if provider in ("greenhouse","lever") else {}
            enabled=provider in FREE_FEEDS or bool(os.getenv(provider.upper()+"_API_KEY")) or bool(environment_options(provider).get("boards"))
            Integration.objects.get_or_create(provider=provider,label=provider.title(),defaults={"model_name":model,"vision":vision,"priority":10+i,"enabled":enabled,"options":options})
        self.stdout.write("Integration templates created. Configure keys, models, options and enabled status in Admin.")
