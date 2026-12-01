import hmac

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from rest_framework import authentication, exceptions, permissions


class ConnectorUser(AnonymousUser):
    """Identidade do conector local: só pode enviar lotes."""

    @property
    def is_authenticated(self):
        return True

    is_connector = True


class ConnectorTokenAuthentication(authentication.BaseAuthentication):
    keyword = "Connector"

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header.startswith(self.keyword + " "):
            return None
        expected = settings.SISPRINTER["CONNECTOR_TOKEN"]
        if not expected:
            raise exceptions.AuthenticationFailed("Conector desabilitado.")
        if not hmac.compare_digest(header[len(self.keyword) + 1:].strip(), expected):
            raise exceptions.AuthenticationFailed("Credencial inválida.")
        return ConnectorUser(), None

    def authenticate_header(self, request):
        return self.keyword


class IsConnector(permissions.BasePermission):
    def has_permission(self, request, view):
        return getattr(request.user, "is_connector", False)


class IsStaffNotConnector(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)
