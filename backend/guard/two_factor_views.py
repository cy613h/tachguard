import logging

from two_factor.views import LoginView as LibraryLoginView

logger = logging.getLogger(__name__)


class LoginView(LibraryLoginView):
    """The library's sign-in, except that a problem sending the text message does not crash the page.

    Without this, an SMS provider outage (no credit, bad key, no network) would give an error page
    to every admin whose main method is "text message", locking them out even though they have a
    backup code. With it, the page still opens and says the code could not be sent.
    """

    def render(self, form=None, **kwargs):
        if self.steps.current == self.TOKEN_STEP:
            form_with_errors = form and form.is_bound and not form.is_valid()
            if not form_with_errors:
                try:
                    self.get_device().generate_challenge()
                except Exception:
                    logger.exception("Could not send the sign-in code")
                    kwargs["challenge_failed"] = True
        # skip the library's own render(), which would send the code a second time, unprotected
        return super(LibraryLoginView, self).render(form, **kwargs)
