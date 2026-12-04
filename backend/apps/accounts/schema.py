"""OpenAPI (Swagger) description of the StockPulse JWT login."""

from drf_spectacular.contrib.rest_framework_simplejwt import SimpleJWTScheme


class StockPulseJWTScheme(SimpleJWTScheme):
    target_class = "apps.accounts.authentication.StockPulseJWTAuthentication"
    name = "jwtAuth"
