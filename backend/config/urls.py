from pathlib import Path
from django.contrib import admin
from django.urls import path,include,re_path
from django.http import HttpResponse,FileResponse,JsonResponse
from django.conf import settings
from django.views.decorators.csrf import ensure_csrf_cookie
@ensure_csrf_cookie
def spa(request):
    index=settings.ROOT/"frontend"/"dist"/"index.html"
    if index.exists(): return FileResponse(index.open("rb"),content_type="text/html")
    return HttpResponse("Build the React frontend with npm run build, or start Vite in development.",status=503)
def health(request):
    from django.db import connection, DatabaseError
    try:
        with connection.cursor() as cursor: cursor.execute("SELECT 1"); cursor.fetchone()
    except DatabaseError:return JsonResponse({"status":"unavailable"},status=503)
    return JsonResponse({"status":"ok"})
urlpatterns=[path("admin/",admin.site.urls),path("api/",include("careers.urls")),path("healthz/",health),re_path(r"^(?!api/|admin/|static/|healthz/).*$",spa)]
