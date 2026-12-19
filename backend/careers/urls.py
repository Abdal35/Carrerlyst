from django.urls import path
from . import views
urlpatterns=[path("session/",views.session),path("login/",views.sign_in),path("register/",views.register),path("logout/",views.sign_out),path("profile/",views.profile),path("sources/",views.source_status),path("jobs/",views.jobs),path("jobs/refresh/",views.sync),path("jobs/<int:pk>/save/",views.save_job),path("resumes/",views.resumes),path("resumes/<int:pk>/",views.resume_detail),path("resumes/<int:pk>/revise/",views.revise),path("resumes/<int:pk>/pdf/",views.export_pdf),path("resumes/<int:pk>/image/",views.export_image)]
