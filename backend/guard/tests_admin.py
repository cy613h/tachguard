"""Admin sign-in: password + a second step (authenticator app, text message or backup code)."""
import re
from base64 import b32decode
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django_otp.oath import totp
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from django_otp.plugins.otp_totp.models import TOTPDevice
from two_factor.plugins.phonenumber.models import PhoneDevice

from . import sms
from .models import Download, Scan

PASSWORD = "correct-horse-battery-9"


def code_for(device):
    return f"{totp(device.bin_key, step=device.step, t0=device.t0, digits=device.digits):06d}"


def password_step(client, username="tachvyn", password=PASSWORD):
    return client.post("/admin/account/login/", {
        "login_view-current_step": "auth", "auth-username": username, "auth-password": password,
    })


def token_step(client, token, step="token"):
    return client.post("/admin/account/login/", {
        "login_view-current_step": step, f"{step}-otp_token": token,
    })


def reaches_admin(client):
    """True only if the admin home page opens right now (anything else is a redirect to sign in / set up).
    Redirects are not followed, because loading the sign-in page restarts the sign-in steps."""
    return client.get("/admin/").status_code == 200


@override_settings(DEBUG=True)      # the 'console' SMS provider only runs in development
class AdminTwoFactorTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser("tachvyn", "a@example.com", PASSWORD)
        self.client = Client()

    def totp_device(self):
        return TOTPDevice.objects.create(user=self.admin, name="default", confirmed=True)

    # ---- the second step is really required ----
    def test_password_alone_does_not_open_the_admin_once_2fa_is_set_up(self):
        device = self.totp_device()
        response = password_step(self.client)
        self.assertEqual(response.status_code, 200)               # asks for the code, not logged in yet
        self.assertFalse(reaches_admin(self.client))
        token_step(self.client, "000000")                          # wrong code
        self.assertFalse(reaches_admin(self.client))
        device.refresh_from_db(); device.throttle_reset()          # (the real throttle makes you wait a second)
        self.assertEqual(token_step(self.client, code_for(device)).status_code, 302)
        self.assertTrue(reaches_admin(self.client))

    def test_the_api_login_cannot_be_used_to_skip_the_second_step(self):
        User.objects.create_superuser("boss@example.com", "boss@example.com", PASSWORD)
        user = User.objects.get(username="boss@example.com")
        TOTPDevice.objects.create(user=user, name="default", confirmed=True)
        api = self.client.post("/api/v1/auth/login/", {"email": "boss@example.com", "password": PASSWORD},
                               content_type="application/json")
        self.assertEqual(api.status_code, 200)                     # the website login works...
        self.assertFalse(reaches_admin(self.client))               # ...but it does not open the admin

    def test_normal_accounts_never_reach_the_admin(self):
        User.objects.create_user("visitor@example.com", "visitor@example.com", PASSWORD)
        self.client.post("/api/v1/auth/login/", {"email": "visitor@example.com", "password": PASSWORD},
                         content_type="application/json")
        self.assertFalse(reaches_admin(self.client))

    def test_wrong_password_is_rejected(self):
        self.totp_device()
        response = password_step(self.client, password="nope-nope-nope")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(reaches_admin(self.client))

    # ---- first-time setup cannot lock you out ----
    def test_admin_without_a_device_is_sent_to_set_one_up(self):
        password_step(self.client)
        response = self.client.get("/admin/", follow=True)
        self.assertEqual(response.redirect_chain[-1][0].split("?")[0], "/admin/account/two_factor/setup/")

    def test_full_setup_with_an_authenticator_app_then_admin_opens(self):
        password_step(self.client)
        setup = "/admin/account/two_factor/setup/"
        self.client.get(setup)
        self.client.post(setup, {"setup_view-current_step": "welcome"})
        page = self.client.post(setup, {"setup_view-current_step": "method", "method-method": "generator"})
        secret = page.context["secret_key"]
        key = b32decode(secret)
        token = f"{totp(key):06d}"
        done = self.client.post(setup, {"setup_view-current_step": "generator", "generator-token": token})
        self.assertEqual(done.status_code, 302)
        self.assertTrue(TOTPDevice.objects.filter(user=self.admin, confirmed=True).exists())
        self.assertTrue(reaches_admin(self.client))

        # and signing in again now needs the code
        fresh = Client()
        password_step(fresh)
        self.assertFalse(reaches_admin(fresh))

    def test_full_setup_with_text_message(self):
        password_step(self.client)
        setup = "/admin/account/two_factor/setup/"
        self.client.get(setup)
        self.client.post(setup, {"setup_view-current_step": "welcome"})
        self.client.post(setup, {"setup_view-current_step": "method", "method-method": "sms"})
        with self.assertLogs("guard.sms", level="WARNING") as logs:
            self.client.post(setup, {"setup_view-current_step": "sms", "sms-number": "0712 345 678"})
        sent = re.search(r"code is (\d+)", logs.output[0]).group(1)
        done = self.client.post(setup, {"setup_view-current_step": "validation", "validation-token": sent})
        self.assertEqual(done.status_code, 302)
        device = PhoneDevice.objects.get(user=self.admin)
        self.assertEqual(device.number.as_e164, "+254712345678")      # Kenyan format understood
        self.assertTrue(reaches_admin(self.client))

    # ---- text message and backup codes at sign-in ----
    def test_sign_in_with_a_text_message_code(self):
        PhoneDevice.objects.create(user=self.admin, name="default", number="+254712345678", method="sms")
        with self.assertLogs("guard.sms", level="WARNING") as logs:
            password_step(self.client)                                 # the code is sent here
        self.assertIn("+254712345678", logs.output[0])
        sent = re.search(r"code is (\d+)", logs.output[0]).group(1)
        self.assertEqual(token_step(self.client, sent).status_code, 302)
        self.assertTrue(reaches_admin(self.client))

    def test_a_backup_code_works_once(self):
        self.totp_device()
        backup = StaticDevice.objects.create(user=self.admin, name="backup")
        StaticToken.objects.create(device=backup, token="abcd1234")
        password_step(self.client)
        self.client.post("/admin/account/login/", {"login_view-current_step": "token", "wizard_goto_step": "backup"})
        self.assertEqual(token_step(self.client, "abcd1234", step="backup").status_code, 302)
        self.assertTrue(reaches_admin(self.client))

        again = Client()
        password_step(again)
        again.post("/admin/account/login/", {"login_view-current_step": "token", "wizard_goto_step": "backup"})
        token_step(again, "abcd1234", step="backup")
        self.assertFalse(reaches_admin(again))                         # already used

    def test_too_many_wrong_codes_lock_the_device_for_a_while(self):
        device = self.totp_device()
        password_step(self.client)
        for _ in range(6):
            token_step(self.client, "000000")
        self.assertEqual(token_step(self.client, code_for(device)).status_code, 200)   # even the right one is paused
        self.assertFalse(reaches_admin(self.client))


class SmsGatewayTests(TestCase):
    def device(self):
        return PhoneDevice(number="+254712345678", method="sms")

    @override_settings(SMS_PROVIDER="africastalking", AFRICASTALKING_USERNAME="tach", AFRICASTALKING_API_KEY="k",
                       AFRICASTALKING_SANDBOX=False, AFRICASTALKING_SENDER_ID="")
    def test_africastalking_request_is_built_correctly(self):
        reply = b'{"SMSMessageData":{"Message":"Sent to 1/1","Recipients":[{"statusCode":101,"status":"Success"}]}}'
        with patch("guard.sms.urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value.read.return_value = reply
            urlopen.return_value.__enter__.return_value = __import__("io").BytesIO(reply)
            sms.SmsGateway().send_sms(self.device(), "123456")
        request = urlopen.call_args[0][0]
        self.assertEqual(request.full_url, "https://api.africastalking.com/version1/messaging")
        self.assertEqual(request.get_header("Apikey"), "k")
        body = request.data.decode()
        self.assertIn("username=tach", body)
        self.assertIn("to=%2B254712345678", body)
        self.assertIn("123456", body)

    @override_settings(SMS_PROVIDER="africastalking", AFRICASTALKING_USERNAME="tach", AFRICASTALKING_API_KEY="k",
                       AFRICASTALKING_SANDBOX=True, AFRICASTALKING_SENDER_ID="")
    def test_sandbox_uses_the_sandbox_address(self):
        reply = b'{"SMSMessageData":{"Recipients":[{"statusCode":101,"status":"Success"}]}}'
        with patch("guard.sms.urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value = __import__("io").BytesIO(reply)
            sms.SmsGateway().send_sms(self.device(), "123456")
        self.assertIn("api.sandbox.africastalking.com", urlopen.call_args[0][0].full_url)

    @override_settings(SMS_PROVIDER="africastalking", AFRICASTALKING_USERNAME="tach", AFRICASTALKING_API_KEY="k")
    def test_a_rejected_message_is_an_error_not_silence(self):
        reply = b'{"SMSMessageData":{"Recipients":[{"statusCode":403,"status":"InvalidPhoneNumber"}]}}'
        with patch("guard.sms.urllib.request.urlopen") as urlopen:
            urlopen.return_value.__enter__.return_value = __import__("io").BytesIO(reply)
            with self.assertRaises(sms.SmsError):
                sms.SmsGateway().send_sms(self.device(), "123456")

    @override_settings(SMS_PROVIDER="africastalking", AFRICASTALKING_USERNAME="", AFRICASTALKING_API_KEY="")
    def test_missing_keys_are_reported(self):
        with self.assertRaises(sms.SmsError):
            sms.SmsGateway().send_sms(self.device(), "123456")

    @override_settings(SMS_PROVIDER="console", DEBUG=False)
    def test_console_provider_refuses_to_run_in_production(self):
        with self.assertRaises(sms.SmsError):
            sms.SmsGateway().send_sms(self.device(), "123456")

    @override_settings(SMS_PROVIDER="africastalking", AFRICASTALKING_USERNAME="tach", AFRICASTALKING_API_KEY="k")
    def test_sign_in_survives_a_failed_text_and_other_methods_still_work(self):
        admin = User.objects.create_superuser("tachvyn", "a@example.com", PASSWORD)
        PhoneDevice.objects.create(user=admin, name="default", number="+254712345678", method="sms")
        totp_device = TOTPDevice.objects.create(user=admin, name="backup-app", confirmed=True)
        client = Client()
        with patch("guard.sms.urllib.request.urlopen", side_effect=OSError("network down")):
            page = password_step(client)
            self.assertEqual(page.status_code, 200)                        # the page opens, no crash
            self.assertTrue(page.context["challenge_failed"])              # and it knows the text failed
        # the "use another method" button: switch to the authenticator app, then enter its code
        client.post("/admin/account/login/", {"login_view-current_step": "token",
                                              "challenge_device": totp_device.persistent_id})
        self.assertEqual(token_step(client, code_for(totp_device)).status_code, 302)
        self.assertTrue(reaches_admin(client))


@override_settings(DEBUG=True)
class AdminLookTests(TestCase):
    """The dashboard shows real numbers and every redesigned page renders."""

    def setUp(self):
        cache.clear()
        from datetime import timedelta
        from django.utils import timezone
        self.admin = User.objects.create_superuser("tachvyn", "a@example.com", PASSWORD)
        self.device = TOTPDevice.objects.create(user=self.admin, name="default", confirmed=True)
        owner = User.objects.create_user("u@example.com", "u@example.com", PASSWORD)

        def scan(verdict, days_ago=0, ref="http://x.example"):
            s = Scan.objects.create(scan_type="url", input_ref=ref, verdict=verdict, risk_score=80, confidence=70, user=owner)
            Scan.objects.filter(pk=s.pk).update(scanned_at=timezone.now() - timedelta(days=days_ago))
            return s

        bad = scan("phishing", 0, "http://paypa1-login.example/verify")
        scan("phishing", 2); scan("suspicious", 2); scan("safe", 5); scan("safe", 40)     # the 40-day-old one is outside the chart
        Download.objects.create(user=owner, user_email="u@example.com", scan=bad, format="pdf", filename="r.pdf",
                                size_bytes=10, scan_type="url", input_ref=bad.input_ref, verdict="phishing", risk_score=80)

        self.client = Client()
        password_step(self.client)
        token_step(self.client, code_for(self.device))

    def test_dashboard_shows_the_real_numbers(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)
        dash = response.context["dash"]
        self.assertEqual(dash["total"], 5)
        self.assertEqual(dash["phishing"], 2)
        self.assertEqual(dash["scans_today"], 1)
        self.assertEqual(dash["scans_14d"], 4)              # the 40-day-old scan is not in the chart
        self.assertEqual(dash["downloads_total"], 1)
        self.assertEqual(dash["accounts"], 2)
        self.assertEqual([v["n"] for v in dash["verdicts"]], [2, 1, 2])
        self.assertEqual(len(dash["chart"]), 14)
        self.assertTrue(dash["chart"][-1]["is_today"])
        self.assertEqual(max(d["h"] for d in dash["chart"]), 100)       # the busiest day fills the chart
        self.assertTrue(dash["security"]["enabled"])
        self.assertEqual(dash["security"]["label"], "Authenticator app")
        html = response.content.decode()
        self.assertIn("tgd-cards", html)
        self.assertIn("paypa1-login.example", html)
        self.assertIn("u@example.com", html)
        self.assertIn("TachGuard", html)

    def test_dashboard_works_with_an_empty_database(self):
        Scan.objects.all().delete(); Download.objects.all().delete()
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("No downloads yet", response.content.decode())

    def test_the_other_admin_pages_still_render(self):
        for url in ["/admin/guard/download/", "/admin/guard/scan/", "/admin/auth/user/", "/admin/auth/user/1/change/",
                    "/admin/account/two_factor/", "/admin/account/two_factor/backup/tokens/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_sign_in_and_setup_pages_use_our_design_and_load_nothing_from_other_sites(self):
        pages = [Client().get("/admin/account/login/")]
        User.objects.create_superuser("newadmin", "n@example.com", PASSWORD)     # a first-time admin, no device yet
        setup = Client(); password_step(setup, username="newadmin")
        pages.append(setup.get("/admin/account/two_factor/setup/"))
        pages.append(setup.post("/admin/account/two_factor/setup/", {"setup_view-current_step": "welcome"}))
        for page in pages:
            html = page.content.decode()
            self.assertEqual(page.status_code, 200)
            self.assertIn("guard/login.css", html)
            self.assertNotIn("cdnjs", html)
            self.assertNotIn("bootstrap", html.lower())
            self.assertNotIn("Provide a template named", html)       # the library's "please style me" banner
        self.assertIn("Admin sign-in", pages[0].content.decode())
        self.assertIn("Authenticator app", pages[2].content.decode())
        self.assertIn("Text message", pages[2].content.decode())

    def test_stylesheets_exist(self):
        from django.contrib.staticfiles import finders
        for name in ("guard/admin.css", "guard/login.css"):
            self.assertIsNotNone(finders.find(name), name)
