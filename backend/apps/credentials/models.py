from django.db import models
from django.db.models.functions import Now

from apps.core.fields import UTCNaiveDateTimeField


class Credential(models.Model):
    class CredentialType(models.TextChoices):
        CERTIFICATE = "Certificate", "Certificate"
        TRANSCRIPT = "Transcript", "Transcript"
        DIPLOMA = "Diploma", "Diploma"
        OTHER = "Other", "Other"

    class Status(models.TextChoices):
        ISSUED = "Issued", "Issued"
        REVOKED = "Revoked", "Revoked"

    credential_id = models.AutoField(primary_key=True)
    student_id = models.PositiveIntegerField()
    credential_type = models.CharField(
        max_length=20,
        choices=CredentialType.choices,
    )
    title = models.CharField(max_length=150)
    reference_number = models.CharField(max_length=60)
    issue_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ISSUED,
    )
    notes = models.TextField(null=True, blank=True)
    date_created = UTCNaiveDateTimeField(db_default=Now())
    last_updated = UTCNaiveDateTimeField(auto_now=True)

    class Meta:
        db_table = "credentials"
        ordering = ["-issue_date", "-credential_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["student_id", "reference_number"],
                name="uq_credential_student_reference",
            )
        ]

    def __str__(self):
        return f"{self.reference_number} - {self.title}"