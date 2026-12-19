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
