from django.db import migrations,models
from careers.services.lifecycle import deadline
def backfill(apps,schema_editor):
    Job=apps.get_model("careers","Job")
    for j in Job.objects.all().iterator(chunk_size=200):
        value=deadline(j.metadata.get("expires"))
        if value: Job.objects.filter(pk=j.pk).update(expires_at=value)
class Migration(migrations.Migration):
    dependencies=[("careers","0004_job_metadata")]
    operations=[
        migrations.AddField(model_name="job",name="expires_at",field=models.DateTimeField(blank=True,db_index=True,null=True)),
        migrations.AddField(model_name="job",name="is_active",field=models.BooleanField(db_index=True,default=True)),
        migrations.AlterField(model_name="integration",name="provider",field=models.CharField(choices=[(x,x.title()) for x in ("openai","groq","gemini","tavily","jooble","adzuna","greenhouse","lever","jobicy","arbeitnow","jsearch")],max_length=30)),
        migrations.RunPython(backfill,migrations.RunPython.noop),
    ]
