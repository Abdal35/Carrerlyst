"""Approved API adapters. No HTML scraping or fabricated jobs."""
import json,re,html
from html.parser import HTMLParser
from urllib.request import Request,urlopen
from urllib.parse import urlencode,quote,urlsplit
from urllib.error import HTTPError
from .matching import clean,skills,fingerprint
def http(url,params=None,data=None,key=None,timeout=9,headers_extra=None):
    if params: url+="?"+urlencode(params)
    headers={"Accept":"application/json","User-Agent":"Carrerlyst/2.0 (job search application)"}
    if data is not None: headers["Content-Type"]="application/json"
    if key: headers["Authorization"]="Bearer "+key
    if headers_extra: headers.update(headers_extra)
    with urlopen(Request(url,data=json.dumps(data).encode() if data is not None else None,headers=headers),timeout=timeout) as resp:
        b=resp.read(12*1024*1024+1)
        if len(b)>12*1024*1024: raise ValueError("Response too large")
        return json.loads(b)
class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","noscript","svg","template"):self.hidden+=1
        if not self.hidden and tag in ("li","br"):self.parts.append("\n• " if tag=="li" else "\n")
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript","svg","template"):self.hidden=max(0,self.hidden-1)
        if not self.hidden and tag in ("p","div","section","ul","ol","h1","h2","h3","h4","h5","h6","blockquote","tr"):self.parts.append("\n\n")
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)

def description_text(value):
    text=str(value or "")[:100000]
    for _ in range(3):
        decoded=html.unescape(text)
        if decoded==text:break
        text=decoded
    # Broken/redacted anchor markup occasionally arrives without a closing >.
    text=re.sub(r"<a\b[^<>\n]{0,500}?(?:-{3,})(?:\s+(?:target|rel|class|href)\s*=\s*['\"][^'\"]*['\"]|\s*-{3,})*", "", text,flags=re.I)
    parser=_Text()
    try:parser.feed(text);parser.close();text="".join(parser.parts)
    except (ValueError,AssertionError):text=re.sub(r"</?[a-z][^<>]*>","",text,flags=re.I)
    text=re.sub(r"</?[a-z]\b(?:[^<>\n]{0,160})?(?=\n|$)", "", text, flags=re.I) if text.rstrip().endswith("<a") else text
    text=re.sub(r"[^\S\n]+"," ",text)
    return re.sub(r"\n{3,}","\n\n",re.sub(r" *\n *","\n",text)).strip()
def safe_url(value):
    try:
        url=str(value or "").strip()[:1000]; u=urlsplit(url)
        return url if u.scheme=="https" and u.hostname and not u.username and not u.password else ""
    except ValueError: return ""
def metadata(raw):
    # Only provider-supplied fields; no inferred salary or category.
    salary=raw.get("salary") or raw.get("salary_text") or raw.get("salaryText") or ""
    if isinstance(salary,dict):
        salary=" ".join(str(x) for x in [salary.get("currency",""),salary.get("min",""),salary.get("max",""),salary.get("period","")] if x)
    if not salary:
        lo=raw.get("annualSalaryMin") or raw.get("salary_min"); hi=raw.get("annualSalaryMax") or raw.get("salary_max")
        if lo or hi:
            salary=" ".join(str(x) for x in [raw.get("annualSalaryCurrency") or raw.get("salary_currency") or "", " – ".join(str(x) for x in [lo,hi] if x), "per year" if raw.get("annualSalaryMin") or raw.get("annualSalaryMax") else ""] if x)
    return {"salary":clean(salary)[:300],"level":clean(raw.get("jobLevel") or raw.get("seniority") or "")[:100],"industry":clean(raw.get("jobIndustry") or raw.get("industry") or (raw.get("category") or {}).get("label","") if isinstance(raw.get("category"),dict) else raw.get("jobIndustry") or raw.get("industry") or raw.get("category") or "")[:180],"expires":clean(raw.get("expiryDate") or raw.get("deadline") or raw.get("expires") or "")[:80],"tags":[clean(x)[:100] for x in raw.get("tags",[])[:30]] if isinstance(raw.get("tags"),list) else [],"applyUrl":safe_url(raw.get("applyUrl") or raw.get("apply_url") or raw.get("application_url") or raw.get("applicationUrl"))}
def row(source,title,company,location,url,description="",mode="",employment="",posted=None,discovery=False,raw=None):
    title=clean(title)[:220]; company=clean(company)[:220] or "Unconfirmed"; location=clean(location)[:220]; url=safe_url(url)
    if not title or not url: return None
    if not mode:
        txt=(title+" "+location).lower()
        mode="Remote" if "remote" in txt or "worldwide" in txt else "Hybrid" if "hybrid" in txt else ""
    desc=description_text(description)
    meta=metadata(raw or {});meta["descriptionTruncated"]=len(desc)>16000
    return dict(fingerprint=fingerprint(title,company,location,url),title=title,company=company,location=location,url=url,description=desc[:16000],source=source,sources=[source],mode=mode,employment=clean(employment)[:80],posted=str(posted or ""),discovery=discovery,metadata=meta)
def query_for(profile):
    role=clean(profile.get("role"))[:100]
    terms=[role,*skills(profile.get("skills"))[:3]]
    return ",".join(x for x in terms if len(x)>=2)[:140],role,clean(profile.get("preferred_location"))[:100] or ("Remote" if profile.get("work_mode")=="Remote" else "")
def fetch(c,p):
    provider=c["provider"]; source=c["label"]; opts=c.get("options") or {}; key=c.get("key",""); tag,role,loc=query_for(p); out=[]
    if provider=="jobicy":
        # A single supported keyword, not a combined comma-separated query.
        raw_jobs=[]; fetched=False
        try:
            data=http("https://jobicy.com/api/jobs",{"count":100})
            raw_jobs.extend(data.get("jobs",[])); fetched=True
        except Exception: pass
        if role and len(role)>=3:
            try:
                more=http("https://jobicy.com/api/jobs",{"count":100,"tag":role[:50]},timeout=7)
                raw_jobs.extend(more.get("jobs",[])); fetched=True
            except Exception: pass
        if not fetched: raise ValueError("Jobicy feed unavailable")
        unique={x.get("url"):x for x in raw_jobs if x.get("url")}
        out=[row(source,x.get("jobTitle"),x.get("companyName"),x.get("jobGeo"),x.get("url"),x.get("jobDescription") or x.get("jobExcerpt"),"Remote",", ".join(x.get("jobType",[]) if isinstance(x.get("jobType"),list) else [str(x.get("jobType",""))]),x.get("pubDate"),raw=x) for x in unique.values()]
    elif provider=="arbeitnow":
        data=http("https://www.arbeitnow.com/api/job-board-api")
        records=list(data.get("data",[]))
        if (data.get("links") or {}).get("next"):
            try:
                more=http("https://www.arbeitnow.com/api/job-board-api",{"page":2},timeout=7)
                records.extend(more.get("data",[]))
            except Exception: pass
        out=[row(source,x.get("title"),x.get("company_name"),x.get("location"),x.get("url"),x.get("description"),"Remote" if x.get("remote") else "",", ".join(x.get("job_types",[])),x.get("created_at"),raw=x) for x in records]
    elif provider=="remotive":
        data=http("https://remotive.com/api/remote-jobs",timeout=12)
        records=data.get("jobs")
        if not isinstance(records,list): raise ValueError("Unexpected Remotive response")
        out=[row("Remotive",x.get("title"),x.get("company_name"),x.get("candidate_required_location"),x.get("url"),x.get("description"),"Remote",str(x.get("job_type") or "").replace("_","-").title(),x.get("publication_date"),raw=x) for x in records if isinstance(x,dict) and safe_url(x.get("url")) and urlsplit(x["url"]).hostname=="remotive.com"]
    elif provider=="jsearch":
        from .jsearch import fetch_jsearch
        out=fetch_jsearch(c,p,http,row,safe_url,clean,skills)
    elif provider=="jooble":
        if not key: raise ValueError("API key not configured")
        data=http("https://jooble.org/api/"+quote(key,safe=""),data={"keywords":role or tag,"location":loc or "Remote","page":"1","ResultOnPage":70})
        out=[row(source,x.get("title"),x.get("company"),x.get("location"),x.get("link"),x.get("snippet"),employment=x.get("type"),posted=x.get("updated"),raw=x) for x in data.get("jobs",[])]
    elif provider=="adzuna":
        if not key or not opts.get("app_id"): raise ValueError("App ID and API key required")
        market=str(opts.get("market","gb")).lower()
        if not re.fullmatch("[a-z]{2}",market): raise ValueError("Invalid market")
        data=http(f"https://api.adzuna.com/v1/api/jobs/{market}/search/1",{"app_id":opts["app_id"],"app_key":key,"results_per_page":50,"what":role,"where":loc,"content-type":"application/json"})
        out=[row(source,x.get("title"),(x.get("company") or {}).get("display_name"),(x.get("location") or {}).get("display_name"),x.get("redirect_url"),x.get("description"),employment=x.get("contract_time"),posted=x.get("created"),raw=x) for x in data.get("results",[])]
    elif provider in ("greenhouse","lever"):
        boards=opts.get("boards",""); boards=boards.split(",") if isinstance(boards,str) else boards
        for board in list(boards or [])[:8]:
            board=str(board).strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",board): continue
            try:
                if provider=="greenhouse":
                    data=http("https://boards-api.greenhouse.io/v1/boards/"+board+"/jobs",{"content":"true"},timeout=6)
                    out.extend(row(source,x.get("title"),board,(x.get("location") or {}).get("name"),x.get("absolute_url"),x.get("content"),posted=x.get("updated_at"),raw=x) for x in data.get("jobs",[]))
                else:
                    data=http("https://api.lever.co/v0/postings/"+board,{"mode":"json"},timeout=6)
                    out.extend(row(source,x.get("text"),board,(x.get("categories") or {}).get("location"),x.get("hostedUrl"),x.get("descriptionPlain") or x.get("description"),x.get("workplaceType","").title(),(x.get("categories") or {}).get("commitment"),x.get("createdAt"),raw=x) for x in data)
            except Exception: continue
        if not out: raise ValueError("No board results; verify employer slugs")
    elif provider=="tavily":
        if not key: raise ValueError("API key not configured")
        data=http("https://api.tavily.com/search",key=key,data={"query":f"{role or tag} {loc} open job vacancy careers apply","search_depth":"basic","max_results":20,"time_range":"month","include_domains":["job-boards.greenhouse.io","boards.greenhouse.io","jobs.lever.co","jobs.ashbyhq.com","myworkdayjobs.com"]})
        for x in data.get("results",[]):
            url=x.get("url",""); u=urlsplit(url)
            if not re.search(r"/(?:jobs?|postings|job|careers?)/|jobs\.lever\.co/[^/]+/[^/]+|jobs\.ashbyhq\.com/[^/]+/[^/]+",u.netloc+u.path,re.I): continue
            out.append(row(source,x.get("title"),"Unconfirmed","",url,x.get("content"),discovery=True))
    return [x for x in out if x][:600]
