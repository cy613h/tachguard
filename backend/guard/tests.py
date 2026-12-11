from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client, TestCase
from django.utils import timezone

from .models import Download, Scan

PASSWORD = "correct-horse-battery-9"


def make_scan(client, url="https://example.com"):
    """Run a URL scan as this client (analysis is stubbed so no network is needed)."""
    rules = {"score": 10, "signals": [], "host": "example.com"}
    with patch("guard.views.analyze_url", return_value=rules), \
         patch("guard.views.analyze_with_llm", return_value=None):
        res = client.post("/api/v1/scan/url/", {"url": url}, content_type="application/json")
    assert res.status_code == 200, res.content
    return res.json()["scan_id"]


def signup(client, email="a@example.com", password=PASSWORD):
    return client.post("/api/v1/auth/signup/", {"email": email, "password": password},
                       content_type="application/json")


def login(client, email="a@example.com", password=PASSWORD):
    return client.post("/api/v1/auth/login/", {"email": email, "password": password},
                       content_type="application/json")


class ScanPrivacyTests(TestCase):
    def setUp(self):
        cache.clear()
        self.alice, self.bob = Client(), Client()

    def test_anonymous_scan_is_visible_to_its_owner(self):
        sid = make_scan(self.alice)
        self.assertEqual(self.alice.get(f"/api/v1/scan/{sid}/").status_code, 200)
        self.assertEqual(self.alice.get("/api/v1/history/").json()["count"], 1)

    def test_other_visitor_cannot_see_a_scan(self):
        sid = make_scan(self.alice)
        self.assertEqual(self.bob.get(f"/api/v1/scan/{sid}/").status_code, 404)
        self.assertEqual(self.bob.get("/api/v1/history/").json()["count"], 0)
        self.assertEqual(self.bob.get("/api/v1/stats/").json()["total_scans"], 0)

    def test_other_visitor_cannot_delete_a_scan(self):
        sid = make_scan(self.alice)
        self.assertEqual(self.bob.delete(f"/api/v1/scan/{sid}/").status_code, 404)
        self.assertTrue(Scan.objects.filter(pk=sid).exists())

    def test_clear_history_only_clears_your_own_scans(self):
        make_scan(self.alice)
        make_scan(self.bob)
        self.alice.delete("/api/v1/history/clear/")
        self.assertEqual(Scan.objects.count(), 1)
        self.assertEqual(self.bob.get("/api/v1/history/").json()["count"], 1)

    def test_visitor_with_no_session_sees_nothing_even_if_account_scans_exist(self):
        # Guards against filtering on anon_id=None, which would match account-owned scans.
        user = User.objects.create_user("u@example.com", "u@example.com", PASSWORD)
        Scan.objects.create(scan_type="url", input_ref="x", verdict="safe", risk_score=1,
                            confidence=1, user=user)
        self.assertEqual(Client().get("/api/v1/history/").json()["count"], 0)

    def test_signed_in_users_cannot_see_each_others_scans(self):
        signup(self.alice, "a@example.com")
        signup(self.bob, "b@example.com")
        sid = make_scan(self.alice)
        self.assertEqual(self.bob.get(f"/api/v1/scan/{sid}/").status_code, 404)
        self.assertEqual(self.bob.get("/api/v1/history/").json()["count"], 0)


class DownloadAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()

    def test_download_requires_sign_in(self):
        sid = make_scan(self.client)
        for fmt in ("pdf", "json"):
            res = self.client.get(f"/api/v1/scan/{sid}/export/?format={fmt}")
            self.assertEqual(res.status_code, 401)
            self.assertTrue(res.json()["auth_required"])
        self.assertEqual(Download.objects.count(), 0)

    def test_scanning_never_requires_sign_in(self):
        make_scan(self.client)   # asserts 200

    def test_signup_attaches_earlier_scans_so_they_can_be_downloaded(self):
        sid = make_scan(self.client)
        res = signup(self.client)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["claimed_scans"], 1)

        pdf = self.client.get(f"/api/v1/scan/{sid}/export/?format=pdf")
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertEqual(self.client.get("/api/v1/downloads/").json()["count"], 1)

    def test_login_on_a_fresh_browser_attaches_that_browsers_scans(self):
        signup(Client(), "a@example.com")
        sid = make_scan(self.client)
        self.assertEqual(login(self.client, "a@example.com").json()["claimed_scans"], 1)
        self.assertEqual(self.client.get(f"/api/v1/scan/{sid}/export/?format=json").status_code, 200)

    def test_cannot_download_someone_elses_scan(self):
        alice, bob = Client(), Client()
        sid = make_scan(alice)
        signup(bob, "b@example.com")
        self.assertEqual(bob.get(f"/api/v1/scan/{sid}/export/?format=pdf").status_code, 404)

    def test_download_history_is_private(self):
        alice, bob = Client(), Client()
        sid = make_scan(alice)
        signup(alice, "a@example.com")
        alice.get(f"/api/v1/scan/{sid}/export/?format=json")
        signup(bob, "b@example.com")
        self.assertEqual(alice.get("/api/v1/downloads/").json()["count"], 1)
        self.assertEqual(bob.get("/api/v1/downloads/").json()["count"], 0)
        # and bob cannot delete alice's entry
        entry = Download.objects.get()
        self.assertEqual(bob.delete(f"/api/v1/downloads/{entry.pk}/").status_code, 404)
        bob.delete("/api/v1/downloads/clear/")
        self.assertEqual(Download.objects.count(), 1)

    def test_download_history_needs_sign_in(self):
        self.assertEqual(self.client.get("/api/v1/downloads/").status_code, 401)

    def test_logout_hides_the_account_scans(self):
        signup(self.client)
        make_scan(self.client)
        self.client.post("/api/v1/auth/logout/")
        self.assertEqual(self.client.get("/api/v1/history/").json()["count"], 0)
        self.assertEqual(self.client.get("/api/v1/auth/me/").json()["user"], None)
        login(self.client)
        self.assertEqual(self.client.get("/api/v1/history/").json()["count"], 1)


class DownloadLogTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(HTTP_USER_AGENT="TestBrowser/1.0", REMOTE_ADDR="203.0.113.7")
        self.sid = make_scan(self.client)
        signup(self.client)

    def download(self, fmt="pdf"):
        return self.client.get(f"/api/v1/scan/{self.sid}/export/?format={fmt}")

    def test_every_download_is_logged_with_who_what_and_when(self):
        self.download("pdf")
        self.download("json")
        self.download("pdf")
        self.assertEqual(Download.objects.count(), 3)
        d = Download.objects.first()
        self.assertEqual(d.user_email, "a@example.com")
        self.assertEqual(d.user, User.objects.get())
        self.assertEqual(str(d.scan_id), self.sid)
        self.assertIsNotNone(d.downloaded_at)
        self.assertFalse(hasattr(d, "ip_address") or hasattr(d, "user_agent"))   # deliberately not collected

    def test_removing_an_entry_hides_it_but_keeps_the_log_row(self):
        self.download()
        entry = Download.objects.get()
        self.assertEqual(self.client.delete(f"/api/v1/downloads/{entry.pk}/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/downloads/").json()["count"], 0)
        self.assertEqual(Download.objects.count(), 1)
        self.assertTrue(Download.objects.get().hidden_by_user)

    def test_clear_hides_everything_but_keeps_the_log(self):
        self.download(); self.download("json")
        self.client.delete("/api/v1/downloads/clear/")
        self.assertEqual(self.client.get("/api/v1/downloads/").json()["count"], 0)
        self.assertEqual(Download.objects.count(), 2)
        self.download()   # new downloads show up again
        self.assertEqual(self.client.get("/api/v1/downloads/").json()["count"], 1)

    def test_deleting_the_account_keeps_the_log_row_but_blanks_the_email(self):
        self.download()
        self.client.delete(f"/api/v1/scan/{self.sid}/")
        User.objects.get().delete()
        d = Download.objects.get()
        self.assertIsNone(d.user)
        self.assertIsNone(d.scan)
        self.assertEqual(d.user_email, "")
        self.assertEqual(d.format, "pdf")

    def test_email_is_blanked_for_bulk_account_deletes_too(self):
        self.download()
        User.objects.all().delete()          # what the admin's bulk delete does
        self.assertEqual(Download.objects.get().user_email, "")


class AuthTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_signup_validation(self):
        c = Client()
        self.assertEqual(signup(c, "not-an-email").status_code, 400)
        self.assertEqual(signup(c, "a@example.com", "short").status_code, 400)
        self.assertEqual(signup(c, "a@example.com", "password").status_code, 400)   # too common
        self.assertEqual(User.objects.count(), 0)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        self.assertEqual(signup(Client(), "a@example.com").status_code, 200)
        self.assertEqual(signup(Client(), "A@Example.com").status_code, 409)

    def test_login_is_case_insensitive_and_me_reports_the_user(self):
        signup(Client(), "a@example.com")
        c = Client()
        self.assertEqual(login(c, "A@EXAMPLE.COM").status_code, 200)
        self.assertEqual(c.get("/api/v1/auth/me/").json()["user"]["email"], "a@example.com")

    def test_wrong_password_then_lockout(self):
        signup(Client(), "a@example.com")
        c = Client()
        for _ in range(5):
            self.assertEqual(login(c, password="wrong-password-1").status_code, 401)
        self.assertEqual(login(c).status_code, 429)   # even the right password is paused

    def test_signup_and_login_enforce_csrf(self):
        c = Client(enforce_csrf_checks=True)
        res = c.post("/api/v1/auth/login/", {"email": "a@example.com", "password": PASSWORD},
                     content_type="application/json")
        self.assertEqual(res.status_code, 403)


class RetentionTests(TestCase):
    def age(self, obj, days, field):
        type(obj).objects.filter(pk=obj.pk).update(**{field: timezone.now() - timedelta(days=days)})

    def make(self, **kw):
        return Scan.objects.create(scan_type="url", input_ref="x", verdict="safe",
                                   risk_score=1, confidence=1, **kw)

    def test_purge_removes_only_expired_data(self):
        user = User.objects.create_user("u@example.com", "u@example.com", PASSWORD)
        old_anon = self.make(anon_id="00000000-0000-0000-0000-000000000001")
        new_anon = self.make(anon_id="00000000-0000-0000-0000-000000000002")
        old_legacy = self.make()                      # pre-accounts scan with no owner
        old_account = self.make(user=user)            # an account's own scans are kept
        for s in (old_anon, old_legacy, old_account):
            self.age(s, 31, "scanned_at")

        def log(days):
            d = Download.objects.create(user=user, scan=old_account, format="pdf", filename="f.pdf",
                                        scan_type="url", input_ref="x", verdict="safe", risk_score=1)
            self.age(d, days, "downloaded_at")
            return d
        old_log, new_log = log(366), log(364)

        call_command("purge_old_data", stdout=StringIO())

        self.assertFalse(Scan.objects.filter(pk__in=[old_anon.pk, old_legacy.pk]).exists())
        self.assertTrue(Scan.objects.filter(pk__in=[new_anon.pk, old_account.pk]).count() == 2)
        self.assertFalse(Download.objects.filter(pk=old_log.pk).exists())
        self.assertTrue(Download.objects.filter(pk=new_log.pk).exists())
