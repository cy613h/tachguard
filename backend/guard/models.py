import uuid
from django.db import models


class Scan(models.Model):
    scan_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scan_type = models.CharField(max_length=10)          # url | file | email
    input_ref = models.CharField(max_length=500)
    verdict = models.CharField(max_length=12)            # safe | suspicious | phishing
    risk_score = models.IntegerField()
    confidence = models.IntegerField()
    explanation = models.TextField(blank=True)
    signals = models.JSONField(default=list)
    breakdown = models.JSONField(default=list)           # why this percentage
    scanned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-scanned_at"]