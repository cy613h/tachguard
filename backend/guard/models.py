import uuid
from django.conf import settings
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
    details = models.JSONField(default=dict)             # file info, archive contents, email info

    # Who owns this scan. Exactly one of these is set:
    #   user    -> the scan belongs to a signed-in account
    #   anon_id -> the scan was made without signing in; the id lives only in that browser's session
    # When a visitor signs in or signs up, their anon scans are moved onto the account.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.CASCADE, related_name="scans")
    anon_id = models.UUIDField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-scanned_at"]


class Download(models.Model):
    """One row each time someone downloads a report. This is a permanent log:
    users can hide entries from their own list, but the rows are never deleted,
    not even when the scan or the account is deleted later."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                             on_delete=models.SET_NULL, related_name="downloads")
    user_email = models.CharField(max_length=254, blank=True)       # who; blanked if the account is deleted
    hidden_by_user = models.BooleanField(default=False)             # "Remove" in the app only hides the row
    scan = models.ForeignKey(Scan, null=True, blank=True, on_delete=models.SET_NULL, related_name="downloads")
    format = models.CharField(max_length=8)            # pdf | json
    filename = models.CharField(max_length=200)
    size_bytes = models.IntegerField(default=0)
    # A snapshot of the scan, so the record still makes sense if the scan is deleted later
    scan_type = models.CharField(max_length=10)
    input_ref = models.CharField(max_length=500)
    verdict = models.CharField(max_length=12)
    risk_score = models.IntegerField()
    downloaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-downloaded_at"]