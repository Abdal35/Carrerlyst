import os
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
class Command(BaseCommand):
    help="Create an initial admin from Render environment variables, never overwrite existing users."
    def handle(self,*args,**kwargs):
        email=os.getenv('RENDER_ADMIN_EMAIL','').strip().lower()
        password=os.getenv('RENDER_ADMIN_PASSWORD','')
        if not email and not password: return
        if not email or not password: raise CommandError('Set both admin bootstrap variables.')
        users=get_user_model()
        if users.objects.filter(username=email).exists():
            self.stdout.write('Admin bootstrap skipped: account already exists.');return
        validate_password(password)
        users.objects.create_superuser(username=email,email=email,password=password)
        self.stdout.write('Initial admin created.')
