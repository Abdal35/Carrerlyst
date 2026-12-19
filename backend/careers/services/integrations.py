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
"jsearch":("",False),"jobicy":("",False),"arbeitnow":("",False),"tavily":("",False),"jooble":("",False),"adzuna":("",False),"greenhouse":("",False),"lever":("",False)}
def configs():
    records=list(Integration.objects.all()); configured={x.provider for x in records}; result=[]
    for x in records:
        if not x.enabled: continue
        try: key=decrypt(x.encrypted_key) or os.getenv(x.provider.upper()+"_API_KEY","")
        except Exception: key=""
        result.append({"provider":x.provider,"label":x.label,"model":x.model_name,"key":key,"vision":x.vision,"priority":x.priority,"options":x.options})
    for i,(provider,(default_model,vision)) in enumerate(DEFAULTS.items()):
        if provider in configured: continue
        key=os.getenv(provider.upper()+"_API_KEY","")
        opts={}
        if provider=="adzuna": opts={"app_id":os.getenv("ADZUNA_APP_ID",""),"market":os.getenv("ADZUNA_MARKET","gb")}
        if provider in ("greenhouse","lever"): opts={"boards":os.getenv(provider.upper()+"_BOARDS","")}
        if provider in ("jobicy","arbeitnow") or key or opts.get("boards"):
            result.append({"provider":provider,"key":key,"model":os.getenv(provider.upper()+"_MODEL",default_model),"vision":vision,"priority":100+i,"label":provider.title(),"options":opts})
    return sorted(result,key=lambda x:x["priority"])
