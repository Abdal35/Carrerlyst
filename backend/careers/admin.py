from django.contrib import admin
from django import forms
from .models import Integration,Job,Profile,Resume,SavedJob,SearchRun,FeedCache
from .services.integrations import encrypt
class IntegrationForm(forms.ModelForm):
    api_key=forms.CharField(required=False,widget=forms.PasswordInput(render_value=False),help_text="Leave blank to retain the existing encrypted key. Never paste keys into the options field.")
    clear_key=forms.BooleanField(required=False,help_text="Remove the stored key (environment fallback still applies).")
    class Meta: model=Integration; exclude=["encrypted_key"]
    def clean_options(self):
        options=self.cleaned_data.get("options") or {}
        if not isinstance(options,dict): raise forms.ValidationError("Options must be a JSON object.")
        if any(any(v in str(k).lower() for v in ("key","secret","password","token")) for k in options): raise forms.ValidationError("Use the secret API key field.")
        return options
    def save(self,commit=True):
        obj=super().save(False)
        if self.cleaned_data["clear_key"]: obj.encrypted_key=""
        if self.cleaned_data["api_key"]: obj.encrypted_key=encrypt(self.cleaned_data["api_key"].strip())
        if commit: obj.save()
        return obj
@admin.register(Integration)
class IntegrationAdmin(admin.ModelAdmin):
    form=IntegrationForm
    list_display=("label","provider","model_name","enabled","vision","priority","key_configured")
    list_filter=("provider","enabled","vision")
    list_editable=("enabled","priority")
    readonly_fields=("key_configured",)
    @admin.display(boolean=True,description="Stored encrypted key")
    def key_configured(self,obj): return bool(obj and obj.encrypted_key)
@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display=("title","company","source","location","last_seen","expires_at","is_active","discovery")
    list_filter=("source","is_active","discovery")
    search_fields=("title","company","location")
@admin.register(SearchRun)
class RunAdmin(admin.ModelAdmin):
    list_display=("user","created_at")
    readonly_fields=("user","created_at","statuses")
    def has_add_permission(self,request): return False
admin.site.site_header="Carrerlyst · Control Center"
admin.site.site_title="Carrerlyst Admin"
admin.site.index_title="Manage models, API connections and job sources"
