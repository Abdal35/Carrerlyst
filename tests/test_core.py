import unittest,io,json
from unittest.mock import patch
from careers.services.matching import match,fingerprint
from careers.services.providers import fetch,query_for,row
from careers.services.resumes import base_resume,pdf,draft,reference
import fitz
from PIL import Image
P={"name":"Sample Candidate","role":"Frontend Developer","skills":"React, TypeScript, Python","education":"Bachelor of Computer Science","experience":"Frontend Developer | Example Studio | 2024\nBuilt responsive interfaces with React.","projects":"Website built with React","preferred_location":"Pakistan","work_mode":"Remote"}
J={"title":"Frontend Developer","company":"Employer","description":"React, TypeScript, responsive interfaces, computer science","location":"Worldwide","mode":"Remote"}
class Tests(unittest.TestCase):
    def test_match_and_unrelated(self):
        s=match(J,P);self.assertGreater(s["score"],70);self.assertTrue(s["compatible"]);self.assertEqual(s["matched"],["react","typescript"])
        n=match({"title":"Accountant","description":"Tax accounting","mode":"On-site","location":"Germany"},P)
        self.assertFalse(n["compatible"]);self.assertFalse(n["related"]);self.assertLess(n["score"],s["score"])
    def test_provider_query_no_pii(self):
        tag,role,loc=query_for({**P,"email":"secret@example.com","phone":"+1234567"});self.assertIn("Frontend",tag);self.assertNotIn("secret",tag);self.assertEqual(loc,"Pakistan")
    def test_jobicy_normalization(self):
        with patch("careers.services.providers.http",return_value={"jobs":[{"jobTitle":"React Developer","companyName":"Acme","jobGeo":"Worldwide","url":"https://example.com/jobs/1","jobDescription":"React","jobType":["Full-time"]}]}):
            rows=fetch({"provider":"jobicy","label":"Jobicy","options":{}},P)
            self.assertEqual(rows[0]["mode"],"Remote");self.assertEqual(rows[0]["source"],"Jobicy")
        self.assertIsNone(row("Source","Test","Company","Remote","javascript:invalid"))
    def test_role_alias_and_location(self):
        j={"title":"Front-end Engineer","description":"React", "location":"Worldwide","mode":"Remote"}
        self.assertTrue(match(j,P)["related"])
        self.assertTrue(match(j,P)["compatible"])
        self.assertFalse(match({**j,"location":"United States"},P)["compatible"])
    def test_jobicy_bounded_search(self):
        with patch("careers.services.providers.http",return_value={"jobs":[]}) as call:
            fetch({"provider":"jobicy","label":"Jobicy","options":{}},{**P,"role":"Frontend Developer "*8})
            self.assertEqual(call.call_count,2)
            self.assertLessEqual(len(call.call_args.args[1]["tag"]),50)
    def test_dedupe(self):
        self.assertEqual(fingerprint("Developer","Acme","Remote","https://a.com/1"),fingerprint("developer","ACME","remote","https://b.com/2"))
    def test_pdf_templates_and_pagination(self):
        for t in ("executive","editorial","classic"):
            r=base_resume(P,J,t);self.assertEqual(r["template"],t)
            with fitz.open(stream=pdf(r),filetype="pdf") as doc:
                self.assertEqual(len(doc),1);self.assertIn("Sample Candidate",doc[0].get_text());self.assertIn("React".lower(),doc[0].get_text().lower())
        r["sections"]["experience"]="\n".join(f"Approved experience statement {i}" for i in range(120))
        with fitz.open(stream=pdf(r),filetype="pdf") as doc:
            self.assertGreater(len(doc),1);self.assertIn("119","".join(page.get_text() for page in doc))
    def test_reference_image_and_pdf(self):
        class Upload(io.BytesIO):
            @property
            def size(self):return len(self.getvalue())
        b=io.BytesIO();Image.new("RGB",(200,200),"teal").save(b,"PNG")
        self.assertTrue(reference(Upload(b.getvalue()))[1][0].startswith("data:image/jpeg"))
        text,images=reference(Upload(pdf(base_resume(P,J))))
        self.assertIn("Sample Candidate",text);self.assertEqual(len(images),1)
    def test_ai_rewrite_safety_and_fallback(self):
        r=base_resume(P,J)
        reply={"choices":[{"message":{"content":json.dumps({"template":"editorial","accent":"#8C4451","sections":{"skills":"React, invented tool","experience":"Improved sales by 99%","summary":"Frontend developer focused on React."}})}}]}
        with patch("careers.services.resumes.http",return_value=reply) as call:
            output=draft(P,J,r,"Change style","",[],[{"provider":"openai","key":"fake-key","model":"mock","vision":True,"label":"Mock"}])
            self.assertEqual(output["template"],"editorial")
            self.assertNotIn("invented",output["sections"]["skills"])
            self.assertEqual(output["sections"]["experience"],r["sections"]["experience"])
            self.assertNotIn(P["name"],str(call.call_args))
if __name__=="__main__":unittest.main()

class UpgradeTests(unittest.TestCase):
    def test_cv_import_local(self):
        from careers.services.cv_import import parse_text
        p=parse_text("Aisha Khan\nFrontend Developer\naisha@example.com\nSkills\nReact, JavaScript\nEducation\nBS Computer Science")
        self.assertEqual(p["name"],"Aisha Khan");self.assertEqual(p["role"],"Frontend Developer")
        self.assertEqual(p["skills"],"React, JavaScript");self.assertEqual(p["education"],"BS Computer Science")
    def test_deadline_date_only_end_of_day(self):
        from careers.services.lifecycle import deadline
        self.assertEqual(deadline("2026-12-31").hour,23)
        self.assertIsNone(deadline("unknown"))
    def test_jsearch_real_links_only(self):
        from careers.services.jsearch import publisher
        self.assertEqual(publisher("https://www.linkedin.com/jobs/view/123"),"LinkedIn")
        self.assertEqual(publisher("https://pk.indeed.com/viewjob?jk=abc"),"Indeed")
        self.assertEqual(publisher("https://linkedin.com.evil.example/jobs/view/123"),"")
        data={"status":"OK","data":{"jobs":[{"job_id":"1","job_title":"Frontend Developer","employer_name":"Test Employer","job_location":"Pakistan","job_description":"React","job_apply_link":"https://example.com/jobs/123","apply_options":[{"publisher":"LinkedIn","apply_link":"https://www.linkedin.com/jobs/view/123"},{"publisher":"Indeed","apply_link":"https://pk.indeed.com/viewjob?jk=abc"},{"publisher":"Employer","apply_link":"https://example.com/jobs/123","is_direct":True}]}]}}
        with patch("careers.services.providers.http",return_value=data) as m:
            rows=fetch({"provider":"jsearch","label":"JSearch","key":"mock","options":{"country":"pk","pages":2}},P)
            self.assertEqual(len(rows),1);self.assertIn("LinkedIn",rows[0]["sources"]);self.assertIn("Indeed",rows[0]["sources"])
            self.assertEqual(rows[0]["metadata"]["applyUrl"],"https://example.com/jobs/123");self.assertEqual(m.call_count,3)

class HardeningTests(unittest.TestCase):
    def test_description_redacted_anchor(self):
        from careers.services.providers import description_text
        text=description_text('Apply <a class="link" ----- target="_blank" ----- ----- via our website. <script>alert(1)</script><p>Next section</p>')
        self.assertNotIn('<a',text);self.assertNotIn('target=',text);self.assertNotIn('alert(1)',text)
        self.assertIn('via our website',text);self.assertIn('Next section',text)
    def test_remotive_attribution(self):
        data={"jobs":[{"title":"Python Developer","company_name":"Real Company","candidate_required_location":"Worldwide","url":"https://remotive.com/remote-jobs/software-dev/python-1","description":"<p>Python</p>","job_type":"full_time","publication_date":"2026-12-18T10:00:00","salary":"$50k","category":"Software Development"},{"title":"Invalid","url":"https://example.com/fake"}]}
        with patch("careers.services.providers.http",return_value=data) as m:
            rows=fetch({"provider":"remotive","label":"Remotive","options":{}},P)
            self.assertEqual(len(rows),1);self.assertEqual(rows[0]["source"],"Remotive");self.assertEqual(rows[0]["employment"],"Full-Time")
            self.assertEqual(m.call_count,1)
    def test_false_string_does_not_approve(self):
        from careers.services.resumes import sanitized_resume
        self.assertFalse(sanitized_resume({"approved":"false"},base_resume(P))["approved"])
