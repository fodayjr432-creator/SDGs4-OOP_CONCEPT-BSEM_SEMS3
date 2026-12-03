import django.db.models.functions.datetime
from django.db import migrations, models

import apps.core.fields


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Credential",
            fields=[
                (
                    "credential_id",
                    models.AutoField(primary_key=True, serialize=False),
                ),
                ("student_id", models.PositiveIntegerField()),
                (
                    "credential_type",
                    models.CharField(
                        choices=[
                            ("Certificate", "Certificate"),
                            ("Transcript", "Transcript"),
                            ("Diploma", "Diploma"),
                            ("Other", "Other"),
                        ],
                        max_length=20,
                    ),
                ),
                ("title", models.CharField(max_length=150)),
                ("reference_number", models.CharField(max_length=60)),
                ("issue_date", models.DateField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("Issued", "Issued"),
                            ("Revoked", "Revoked"),
                        ],
                        default="Issued",
                        max_length=20,
                    ),
                ),
                ("notes", models.TextField(blank=True, null=True)),
                (
                    "date_created",
                    apps.core.fields.UTCNaiveDateTimeField(
                        db_default=django.db.models.functions.datetime.Now()
                    ),
                ),
                ("last_updated", apps.core.fields.UTCNaiveDateTimeField(auto_now=True)),
            ],
            options={
                "db_table": "credentials",
                "ordering": ["-issue_date", "-credential_id"],
            },
        ),
        migrations.AddConstraint(
            model_name="credential",
            constraint=models.UniqueConstraint(
                fields=("student_id", "reference_number"),
                name="uq_credential_student_reference",
            ),
        ),
    ]