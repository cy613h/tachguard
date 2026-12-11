"""Sends the sign-in code by text message (used by django-two-factor-auth).

Choose the provider with SMS_PROVIDER in .env:
  console        development only. The message is printed in the terminal running the server.
  africastalking sends a real text message through Africa's Talking (https://africastalking.com).
"""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)


class SmsError(Exception):
    """The text message could not be sent."""


def _send_africastalking(number, message):
    username = settings.AFRICASTALKING_USERNAME
    api_key = settings.AFRICASTALKING_API_KEY
    if not username or not api_key:
        raise SmsError("AFRICASTALKING_USERNAME and AFRICASTALKING_API_KEY are not set.")

    host = "api.sandbox.africastalking.com" if settings.AFRICASTALKING_SANDBOX else "api.africastalking.com"
    fields = {"username": username, "to": number, "message": message}
    if settings.AFRICASTALKING_SENDER_ID:
        fields["from"] = settings.AFRICASTALKING_SENDER_ID

    request = urllib.request.Request(
        f"https://{host}/version1/messaging",
        data=urllib.parse.urlencode(fields).encode(),
        headers={"apiKey": api_key, "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            body = json.load(response)
    except (OSError, ValueError) as exc:     # no network, timeout, refused, or a reply that is not JSON
        raise SmsError(f"Could not reach Africa's Talking: {exc}") from exc

    recipients = body.get("SMSMessageData", {}).get("Recipients", [])
    # 100 = processed, 101 = sent, 102 = queued
    if not recipients or recipients[0].get("statusCode") not in (100, 101, 102):
        status = recipients[0].get("status") if recipients else body.get("SMSMessageData", {}).get("Message")
        raise SmsError(f"Africa's Talking did not send the message ({status}).")


class SmsGateway:
    def send_sms(self, device, token):
        number = device.number.as_e164
        message = f"Your TachGuard admin sign-in code is {token}. It works for 3 minutes. Do not share it."
        provider = getattr(settings, "SMS_PROVIDER", "console")

        if provider == "africastalking":
            _send_africastalking(number, message)
        elif provider == "console":
            if not settings.DEBUG:
                raise SmsError("SMS_PROVIDER is 'console' but DEBUG is off. Set a real provider in .env.")
            logger.warning("DEVELOPMENT ONLY. Text message to %s: %s", number, message)
        else:
            raise SmsError(f"Unknown SMS_PROVIDER '{provider}'.")

    def make_call(self, device, token):   # phone calls are not offered
        raise NotImplementedError("Phone calls are not supported.")
