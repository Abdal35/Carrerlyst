"""Django integration tests; run after installing requirements."""
from django.test import TestCase,Client,override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from .models import Profile,Job,SearchRun
from unittest.mock import patch
@override_settings(SECURE_SSL_REDIRECT=False)
class WorkspaceTests(TestCase):
    def setUp(self):
        self.c=Client();self.user=get_user_model().objects.create_user(username="one@example.com",email="one@example.com",password="LongTestPassword42!")
        self.c.force_login(self.user)
        Profile.objects.create(user=self.user,data={"name":"One","role":"Developer","skills":"React"})
    def test_profile_and_resume(self):
        self.assertEqual(self.c.get("/api/profile/").status_code,200)
        response=self.c.post("/api/resumes/",{"template":"editorial","ai":False},content_type="application/json")
        self.assertEqual(response.status_code,201); r=response.json()
        self.assertEqual(r["name"],"One")
        self.assertEqual(self.c.get(f"/api/resumes/{r['id']}/pdf/").status_code,400)
        self.c.put(f"/api/resumes/{r['id']}/", {**r,"approved":True},content_type="application/json")
        self.assertEqual(self.c.get(f"/api/resumes/{r['id']}/pdf/").status_code,200)
        other=get_user_model().objects.create_user(username="other",password="AnotherPassword42!")
        self.c.force_login(other);self.assertEqual(self.c.get(f"/api/resumes/{r['id']}/").status_code,404)
    def test_refresh_after_profile_edit(self):
        SearchRun.objects.create(user=self.user,statuses=[])
        p=Profile.objects.get(user=self.user);p.data["role"]="Frontend Developer";p.save()
        with patch("careers.views.refresh",return_value=[]) as refresh:
            self.assertEqual(self.c.post("/api/jobs/refresh/").status_code,200)
            refresh.assert_called_once()
    def test_jobs_exclude_discovery(self):
        Job.objects.create(fingerprint="a",title="React Developer",company="Acme",description="React",location="Remote",mode="Remote",url="https://example.com/jobs/1",source="test",last_seen=timezone.now())
        Job.objects.create(fingerprint="b",title="React Developer",company="Unconfirmed",description="React",url="https://example.com/jobs/2",source="Tavily",last_seen=timezone.now(),discovery=True)
        self.assertEqual(self.c.get("/api/jobs/").json()["total"],1)

    def test_public_jobs_and_expiry(self):
        from datetime import timedelta
        for pk,expires,active in (("active",timezone.now()+timedelta(days=10),True),("expired",timezone.now()-timedelta(days=1),True),("closed",None,False)):
            Job.objects.create(fingerprint=pk,title="React Developer",company="Acme",description="React",url="https://example.com/"+pk,source="LinkedIn",sources=["LinkedIn"],last_seen=timezone.now(),expires_at=expires,is_active=active)
        self.c.logout()
        result=self.c.get("/api/jobs/?source=LinkedIn").json()
        self.assertEqual(result["total"],1);self.assertIsNone(result["items"][0]["score"])
        self.assertEqual(self.c.get(f"/api/jobs/{result['items'][0]['id']}/").status_code,200)
        self.assertEqual(self.c.get("/api/jobs/%s/"%Job.objects.get(fingerprint="expired").pk).status_code,404)
    def test_cv_upload_not_saved_without_review(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        f=SimpleUploadedFile("resume.txt",b"Test Candidate\nFrontend Developer\nSkills\nReact, JavaScript")
        r=self.c.post("/api/profile/import/",{"cv":f})
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()["fields"]["role"],"Frontend Developer")
        self.assertEqual(Profile.objects.get(user=self.user).data["name"],"One")
