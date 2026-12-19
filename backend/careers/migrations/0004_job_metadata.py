from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[("careers","0003_aiusage")]
    operations=[migrations.AddField(model_name="job",name="metadata",field=models.JSONField(default=dict,blank=True))]
