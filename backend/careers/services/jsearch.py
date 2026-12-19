"""Opt-in Google-for-Jobs aggregator, not a LinkedIn/Indeed official API."""
import re
from urllib.parse import urlsplit
def publisher(url):
    try:
        host=urlsplit(url).hostname or ""
        path=urlsplit(url).path.lower()
        if (host=="linkedin.com" or host.endswith(".linkedin.com")) and "/jobs/view/" in path: return "LinkedIn"
        if (host=="indeed.com" or host.endswith(".indeed.com") or host=="indeed.co.uk" or host.endswith(".indeed.co.uk")) and ("viewjob" in path or "rc/clk" in path or "pagead/clk" in path): return "Indeed"
    except ValueError: pass
    return ""
def fetch_jsearch(c,p,http,row,safe_url,clean,skills):
    key=c.get("key")
    if not key: raise ValueError("JSearch API key required")
    opts=c.get("options") or {}; country=str(opts.get("country","pk")).lower()
    if not re.fullmatch(r"[a-z]{2}",country): raise ValueError("Invalid country")
    pages=max(1,min(5,int(opts.get("pages",2))))
    role=clean(p.get("role"))[:100] or clean(opts.get("default_query","jobs"))[:100] or "jobs"
    location=clean(p.get("preferred_location"))[:100] or clean(opts.get("default_location","Pakistan"))[:100]
    base=f"{role} jobs in {location}" 
    queries=[base]
    if opts.get("publisher_search",True): queries.extend([base+" via LinkedIn",base+" via Indeed"])
    from concurrent.futures import ThreadPoolExecutor
    def search(query):
        params={"query":query,"country":country,"num_pages":pages,"date_posted":"month"}
        if p.get("work_mode")=="Remote": params["work_from_home"]="true"
        body=http("https://api.openwebninja.com/jsearch/search-v2",params,headers_extra={"x-api-key":key},timeout=10)
        if body.get("status")!="OK": raise ValueError("JSearch returned an error")
        data=body.get("data")
        if not isinstance(data,dict) or not isinstance(data.get("jobs"),list): raise ValueError("Unexpected job response")
        return data["jobs"]
    raw=[]; success=0
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures=[pool.submit(search,q) for q in queries]
        for f in futures:
            try: raw.extend(f.result());success+=1
            except Exception: pass
    if not success: raise ValueError("JSearch unavailable")
    jobs={}
    for x in raw:
        if not isinstance(x,dict) or not x.get("job_id"):continue
        title=x.get("job_title"); company=x.get("employer_name")
        if not title or not company:continue
        links=[]
        for op in x.get("apply_options") or []:
            if not isinstance(op,dict):continue
            u=safe_url(op.get("apply_link")); label=publisher(u)
            if u:links.append({"publisher":label or ("Employer" if clean(op.get("publisher","")).lower() in ("linkedin","indeed") else clean(op.get("publisher","Employer"))[:80]),"url":u,"direct":op.get("is_direct") is True})
        primary=safe_url(x.get("job_apply_link"))
        if primary and primary not in [a["url"] for a in links]: links.append({"publisher":publisher(primary) or "Source", "url":primary,"direct":x.get("job_apply_is_direct") is True})
        if not links:continue
        boards=[a for a in links if publisher(a["url"])]
        source=(boards[0]["publisher"] if boards else "JSearch")
        listing=boards[0]["url"] if boards else primary or links[0]["url"]
        apply=next((a["url"] for a in links if a["direct"]),primary or listing)
        rawmeta={"applyUrl":apply,"expiryDate":x.get("job_expiration_datetime_utc") or x.get("job_expiration_timestamp"),"salary":x.get("job_salary"),"salary_min":x.get("job_min_salary"),"salary_max":x.get("job_max_salary")}
        loc=x.get("job_location") or ", ".join(str(x.get(k)) for k in ("job_city","job_state","job_country") if x.get(k))
        r=row(source,title,company,loc,listing,x.get("job_description"),"Remote" if x.get("job_is_remote") is True else "",x.get("job_employment_type"),x.get("job_posted_at_datetime_utc") or x.get("job_posted_at_timestamp"),raw=rawmeta)
        if not r:continue
        r["sources"]=list(dict.fromkeys([source,*[a["publisher"] for a in boards],"JSearch"]))
        r["metadata"].update({"applyOptions":links,"providerJobId":str(x["job_id"])[:250],"providerCountry":country,"provider":"jsearch"})
        jobs[str(x["job_id"])]=r
    return list(jobs.values())
