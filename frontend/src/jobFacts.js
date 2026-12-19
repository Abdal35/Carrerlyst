export function jobDescription(value){
 const entities={amp:'&',lt:'<',gt:'>',quot:'"',apos:"'",nbsp:' ',ndash:'–',mdash:'—',lsquo:'‘',rsquo:'’',ldquo:'“',rdquo:'”',bull:'•',hellip:'…',copy:'©',reg:'®'};
 let text=String(value??'').slice(0,100000);
 for(let i=0;i<3;i++){const decoded=text.replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi,(whole,key)=>{if(key[0]==='#'){const hex=key[1].toLowerCase()==='x',n=parseInt(key.slice(hex?2:1),hex?16:10);return n>0&&n<=0x10ffff&&!(n>=0xd800&&n<=0xdfff)?String.fromCodePoint(n):whole}return entities[key.toLowerCase()]??whole});if(decoded===text)break;text=decoded}
 return text.replace(/<a\b[^<>\n]{0,500}?(?:-{3,})(?:\s+(?:target|rel|class|href)\s*=\s*['"][^'"]*['"]|\s*-{3,})*/gi,'').replace(/<!--[\s\S]*?-->/g,'').replace(/<(script|style|noscript|template|svg)\b[^>]*>[\s\S]*?<\/\1\s*>/gi,' ').replace(/<li\b[^>]*>/gi,'\n• ').replace(/<br\b[^>]*>/gi,'\n').replace(/<\/(?:p|div|h[1-6]|ul|ol|section|blockquote|tr|article)\s*>/gi,'\n\n').replace(/<\/li\s*>/gi,'').replace(/<\/?[a-z][a-z0-9:-]*(?:\s+[^<>]*?)?\s*\/?>/gi,'').replace(/\r\n?/g,'\n').replace(/[\t\f\v\u00a0 ]+/g,' ').replace(/ *\n */g,'\n').replace(/\n{3,}/g,'\n\n').trim()
}

// Only extract facts actually stated in the listing; never guess from the company name.
export function jobFacts(job){
 const d=jobDescription(job.description), known=v=>v!=null&&String(v).trim()&&!/^(unspecified|unconfirmed|unknown|not supplied|n\/a|none|null|-)$/i.test(String(v).trim());
 const lines=d.split(/\n+/).map(x=>x.trim().replace(/^•\s*/,'')), get=(labels)=>{const rx=new RegExp('^(?:'+labels+')\\s*[:–—]\\s*(.{2,220})$','i');for(let i=0;i<lines.length;i++){const m=lines[i].match(rx);if(m&&known(m[1]))return m[1];if(new RegExp('^(?:'+labels+')\\s*:?$','i').test(lines[i])&&known(lines[i+1])&&lines[i+1].length<=160&&!/[:]/.test(lines[i+1]))return lines[i+1]}return ''};
 const mode=get('work arrangement|work model|workplace type|work mode|workplace|working model');
 const explicitMode=lines.find(x=>/^(?:this (?:role|position|job) is|this is a|we offer a)\s+(?:fully |100% )?(?:remote|hybrid|on[- ]site)\b/i.test(x))||'';
 const employment=get('employment type|job type|contract type|employment|schedule');
 const explicitEmployment=lines.find(x=>/^(?:this (?:role|position|job) is|this is a)\s+(?:a )?(?:full[- ]time|part[- ]time|fixed[- ]term|permanent|contract|internship)\b/i.test(x))||'';
 const salary=get('salary(?: range)?|compensation(?: range)?|base pay|base salary|pay range');
 const facts=[
 ['Location',job.location,get('location|job location|office location|based in')],
 ['Work arrangement',job.mode,mode||explicitMode],
 ['Employment type',job.type||job.employment,employment||explicitEmployment],
 ['Experience level',job.level,get('seniority|experience level|career level')],
 ['Experience required','',get('experience required|required experience|years of experience|experience')||((d.match(/\b(?:at least |minimum (?:of )?)?\d{1,2}(?:\s*[-–]\s*\d{1,2}|\s*\+)?\s+years? of (?:professional |relevant |hands-on |work |industry )?experience\b/i)||[])[0]||'')],
 ['Education','',get('education(?: requirements?)?|degree(?: required)?|academic qualifications')||((d.match(/\b(?:bachelor(?:[’']s)?|master(?:[’']s)?|doctoral) degree in [^.;\n]{3,100}/i)||[])[0]||'')],
 ['Salary / compensation',job.salary,salary],
 ['Posted date',job.posted,''],
 ['Application deadline',job.expires,get('application deadline|closing date|apply by')],
 ['Industry / category',job.industry,get('industry|category|department')],
 ['Job source',job.source,'']
 ];
 return facts.filter(([,v,e])=>known(v)||known(e)).map(([label,v,e])=>({label,value:String(known(v)?v:e),fromDescription:!known(v)}));
}
