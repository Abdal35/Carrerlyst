import os,base64,hashlib
from cryptography.fernet import Fernet
from django.conf import settings
from careers.models import Integration
def cipher():
    secret=os.getenv("INTEGRATION_ENCRYPTION_SECRET") or settings.SECRET_KEY
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret.encode()).digest()))
def encrypt(key): return cipher().encrypt(key.encode()).decode() if key else ""
def decrypt(value): return cipher().decrypt(value.encode()).decode() if value else ""
DEFAULTS={
"openai":("gpt-4.1-mini",True),"groq":("llama-3.3-70b-versatile",False),"gemini":("gemini-2.5-flash",True),
"remotive":("",False),"jsearch":("",False),"jobicy":("",False),"arbeitnow":("",False),"tavily":("",False),"jooble":("",False),"adzuna":("",False),"greenhouse":("",False),"lever":("",False)}
FREE_FEEDS={"jobicy","arbeitnow","remotive"}
AI_PROVIDERS={"openai","groq","gemini"}

def environment_options(provider):
    if provider=="adzuna":return {"app_id":os.getenv("ADZUNA_APP_ID",""),"market":os.getenv("ADZUNA_MARKET","gb")}
    if provider in ("greenhouse","lever"):return {"boards":os.getenv(provider.upper()+"_BOARDS","")}
    return {}

def is_configured(c):
    provider=c["provider"]; opts=c.get("options") or {}
    if provider in FREE_FEEDS:return True
    if provider in ("greenhouse","lever"):return bool(opts.get("boards"))
    if provider=="adzuna":return bool(c.get("key") and opts.get("app_id"))
    if provider in AI_PROVIDERS:return bool(c.get("key") and c.get("model"))
    return bool(c.get("key"))

def configs(include_disabled=False):
    records=list(Integration.objects.all()); configured={x.provider for x in records}; result=[]
    for x in records:
        envkey=os.getenv(x.provider.upper()+"_API_KEY","")
        try: key=decrypt(x.encrypted_key) or envkey
        except Exception: key=envkey
        opts=environment_options(x.provider)
        opts.update({k:v for k,v in (x.options or {}).items() if v not in ("",None,[])})
        result.append({"provider":x.provider,"label":x.label,"model":x.model_name or os.getenv(x.provider.upper()+"_MODEL",DEFAULTS.get(x.provider,("",False))[0]),"key":key,"vision":x.vision,"priority":x.priority,"options":opts,"enabled":x.enabled})
    for i,(provider,(default_model,vision)) in enumerate(DEFAULTS.items()):
        if provider in configured: continue
        key=os.getenv(provider.upper()+"_API_KEY",""); opts=environment_options(provider)
        result.append({"provider":provider,"key":key,"model":os.getenv(provider.upper()+"_MODEL",default_model),"vision":vision,"priority":100+i,"label":provider.title(),"options":opts,"enabled":provider in FREE_FEEDS or bool(key or opts.get("boards"))})
    return sorted([c for c in result if include_disabled or (c["enabled"] and is_configured(c))],key=lambda x:x["priority"])
