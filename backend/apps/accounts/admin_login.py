"""Django admin login with a lockout: 5 wrong passwords for a username or an IP → 15 minutes blocked."""

from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm

from . import lockout


class LockoutAdminLoginForm(AdminAuthenticationForm):
    def clean(self):
        username = self.cleaned_data.get("username") or ""
        ip = lockout.client_ip(self.request) if self.request is not None else None
        if lockout.is_locked("admin", username=username, ip=ip):
            raise forms.ValidationError(lockout.LOCKED_MESSAGE, code=lockout.LOCKED_CODE)
        try:
            cleaned = super().clean()
        except forms.ValidationError:
            lockout.record_failure("admin", username=username, ip=ip)
            raise
        lockout.reset("admin", username=username)
        return cleaned
