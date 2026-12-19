from django.db import migrations, models
class Migration(migrations.Migration):
    dependencies=[("careers","0005_job_lifecycle_jsearch")]
    operations=[
        migrations.CreateModel(name="RequestWindow",fields=[("key",models.CharField(max_length=64,primary_key=True,serialize=False)),("expires_at",models.DateTimeField(db_index=True)),("count",models.PositiveIntegerField(default=0))]),
        migrations.AlterField(model_name="integration",name="provider",field=models.CharField(max_length=30,choices=[(x,x.title()) for x in ("openai","groq","gemini","tavily","jooble","adzuna","greenhouse","lever","jobicy","arbeitnow","jsearch","remotive")])),
    ]
