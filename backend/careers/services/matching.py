"""Explainable matching; no invented qualifications or hiring probability."""
import re, hashlib, html
from urllib.parse import urlsplit, urlunsplit
STOP={"the","and","with","for","senior","junior","entry","level","of","a","an","in"}
ALIASES={"js":"javascript","nodejs":"node.js","reactjs":"react","react.js":"react","postgres":"postgresql","powerbi":"power bi","ml":"machine learning","ui/ux":"ux design"}
VOCAB=["javascript","typescript","react","next.js","node.js","python","django","flask","fastapi","java","spring","c++","c#","sql","postgresql","mysql","mongodb","redis","docker","kubernetes","aws","azure","git","html","css","tailwind","figma","adobe photoshop","illustrator","excel","power bi","tableau","pandas","numpy","machine learning","seo","digital marketing","project management","accounting","customer support","salesforce","communication","rest api","graphql","linux","terraform","testing","data analysis"]
def clean(t): return re.sub(r"\s+"," ",html.unescape(re.sub(r"<[^>]*>"," ",str(t or "")))).strip()
def normalize(t): return clean(t).lower()
def skills(text):
    if isinstance(text,list): items=text
    else: items=re.split(r"[,;\n·]+",str(text or ""))
    return list(dict.fromkeys(ALIASES.get(normalize(x),normalize(x)) for x in items if normalize(x)))
def mentions(term,text):
    return bool(re.search(r"(?<![\w+#])"+re.escape(term)+r"(?![\w+#])",text,re.I)) or any(v==term and re.search(r"(?<!\w)"+re.escape(k)+r"(?!\w)",text,re.I) for k,v in ALIASES.items())
def tokens(t): return set(re.findall(r"[a-z0-9+#]+",normalize(t)))-STOP
def role_tokens(t):
    s=normalize(t)
    s=re.sub(r"\bfront[- ]?end\b","frontend",s)
    s=re.sub(r"\bback[- ]?end\b","backend",s)
    s=re.sub(r"\bfull[- ]?stack\b","fullstack",s)
    s=re.sub(r"\b(developer|programmer|engineer)\b","developer",s)
    return tokens(s)
def fingerprint(title,company,location,url):
    return hashlib.sha256(("|".join(map(normalize,(title,company,location))) if company!="Unconfirmed" else canonical_url(url)).encode()).hexdigest()
def canonical_url(url):
    u=urlsplit(str(url)); return urlunsplit((u.scheme,u.netloc.lower(),u.path.rstrip("/"),u.query,""))
def match(job,p):
    role=role_tokens(p.get("role")); title=role_tokens(job.get("title")); desc=normalize(job.get("description")); candidate=skills(p.get("skills"))
    relevant=[s for s in candidate if mentions(s,normalize(job.get("title"))+" "+desc)]
    specific=[s for s in relevant if s not in {"communication","teamwork","leadership","problem solving","time management","microsoft office"}]
    detected=[s for s in VOCAB if mentions(s,desc)]
    gaps=[s for s in detected if s not in candidate][:12]
    role_fit=len(role & title)/max(1,len(role)); desc_fit=len(role & role_tokens(desc))/max(1,len(role))
    interests=tokens(p.get("interests")); interest_fit=bool(interests & title)
    skill_fit=min(1,len(relevant)/max(1,min(5,len(set(detected+relevant)))))
    mode=normalize(job.get("mode")); want=normalize(p.get("work_mode")); loc=normalize(job.get("location")); desired=normalize(p.get("preferred_location"))
    remote_global=mode=="remote" and any(x in loc for x in ("worldwide","anywhere","global"))
    location_ok=not desired or not loc or desired in loc or loc in desired or remote_global or loc=="remote"
    mode_ok=not want or not mode or want==mode
    employment=normalize(p.get("employment")); jt=normalize(job.get("employment")); type_ok=not employment or not jt or employment.replace("-"," ") in jt.replace("-"," ")
    title_text=normalize(job.get("title")); seniority=normalize(p.get("seniority"))
    exp_fit=.5
    if seniority:
        level="senior" if any(x in title_text for x in ("senior","staff","principal","lead")) else "entry" if any(x in title_text for x in ("junior","intern","graduate","entry")) else ""
        exp_fit=1 if (level==seniority or (level=="entry" and seniority=="junior")) else 0 if level else .5
    experience_words=tokens(p.get('experience'))-{'worked','work','using','experience','years','company','project','developed','built'}
    edu_words=tokens(p.get('education'))-{'degree','university','college','bachelor','master','school','year','science'}
    evidence=tokens(desc)|title
    history_fit=min(1,len(experience_words&evidence)/4) if experience_words else 0
    edu_fit=min(1,len(edu_words&evidence)/3) if edu_words else 0
    score=round(40*max(role_fit,.45*desc_fit,.25*interest_fit)+36*skill_fit+8*exp_fit+6*(location_ok and mode_ok and type_ok)+6*history_fit+4*edu_fit)
    related=bool(specific or (role_fit>=.5 and bool((role & title)-{"developer","manager","specialist","assistant"})) or (role==title and role) or interest_fit)
    reasons=[]
    if relevant: reasons.append(f"{len(relevant)} confirmed skills mentioned")
    if role_fit>=.5: reasons.append("Target role aligns")
    if history_fit>=.5: reasons.append("Relevant experience keywords")
    if edu_fit>=.5: reasons.append("Related education keywords")
    if not location_ok: reasons.append("Location eligibility differs")
    elif mode=="remote" and not remote_global: reasons.append("Check remote country eligibility")
    if not mode_ok: reasons.append("Different work mode")
    if not type_ok: reasons.append("Different employment type")
    return {"score":score,"matched":relevant,"gaps":gaps,"compatible":bool(location_ok and mode_ok and type_ok),"related":related,"reasons":reasons or ["Limited evidence of fit"]}
