"""Kimlik doğrulama uç noktaları — H4-02 / Issue #34.

H8-04 / #61: giriş/kilit olayları sinyallerle (``core.log_signals``), şifre sıfırlama olayları burada loglanır.
E-posta adresi, bağlantı, uid/token ve parola loga yazılmaz.
"""
import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .exceptions import AccountLocked
from .refresh import revoke_session_chain
from .serializers import (
    LockoutTokenObtainPairSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    make_reset_uid_token,
)
from .throttling import LoginRateThrottle

User = get_user_model()
logger = logging.getLogger("core.events")


class LoginView(TokenObtainPairView):
    """POST kullanıcı adı+parola → access/refresh token. Kilitliyse 429, hatalıysa 401."""

    serializer_class = LockoutTokenObtainPairSerializer
    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    def post(self, request, *args, **kwargs):
        try:
            return super().post(request, *args, **kwargs)
        except AccountLocked as exc:
            # H5-03 / #41: kilit yanıtı code/locked_until/retry_after_seconds ve Retry-After ile döner.
            return exc.to_response()


class LogoutView(APIView):
    """POST {refresh} → refresh token'ı blacklist'e alır (çıkış)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        token_str = request.data.get("refresh")
        if not token_str:
            return Response({"detail": "refresh alanı zorunludur."}, status=status.HTTP_400_BAD_REQUEST)
        # Token ve grace süresi içinde rotasyonla verilmiş ardılları kapatılır (core/auth/refresh.py); istemcide
        # yanıtı kaybolmuş bir rotasyonun eski token'ı kalmış olsa da çıkıştan sonra geçerli refresh token kalmaz.
        if not revoke_session_chain(str(token_str)):
            return Response({"detail": "Geçersiz veya süresi dolmuş token."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class MeView(APIView):
    """GET → kimliği doğrulanmış kullanıcının temel bilgileri (hassas alan döndürülmez)."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        u = request.user
        return Response({"id": u.id, "username": u.username, "email": u.email})


class PasswordResetRequestView(APIView):
    """POST {email} → kayıtlı kullanıcıya sıfırlama bağlantısı gönderir. Yanıt her zaman geneldir."""

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    GENERIC = {"detail": "E-posta kayıtlıysa şifre sıfırlama bağlantısı gönderildi."}

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        sent = failed = 0
        for user in User.objects.filter(email__iexact=email, is_active=True):
            if self._send_reset_email(user):
                sent += 1
            else:
                failed += 1
        from ..observability import log_event
        from ..log_signals import username_hash
        log_event(logger, logging.WARNING if failed else logging.INFO, "auth.password_reset.requested",
                  "Şifre sıfırlama istendi.", email_hash=username_hash(email), emails_sent=sent,
                  emails_failed=failed)
        # Hesap varlığını ifşa etmemek için her durumda aynı yanıt.
        return Response(self.GENERIC, status=status.HTTP_200_OK)

    @staticmethod
    def _send_reset_email(user) -> bool:
        """Bağlantıyı gönderir; başarıyı döndürür. Hata kullanıcıya yansımaz (hesap varlığı sızdırılmaz) ama
        SMTP sorunları izlenebilsin diye yalnızca hata türü loglanır (adres, bağlantı, kimlik bilgisi yazılmaz)."""
        uid, token = make_reset_uid_token(user)
        link = f"{settings.FRONTEND_PASSWORD_RESET_URL}?uid={uid}&token={token}"
        try:
            send_mail(
                subject="Şifre sıfırlama",
                message=f"Parolanızı sıfırlamak için: {link}\nBağlantı sınırlı süre geçerlidir.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=False,
            )
        except Exception as exc:  # noqa: BLE001 — gönderim hatasında da genel yanıt döner
            from ..observability import log_event
            log_event(logger, logging.ERROR, "auth.password_reset.mail_failed",
                      "Şifre sıfırlama e-postası gönderilemedi.", user_id=user.pk,
                      exception_type=type(exc).__name__)
            return False
        return True


class PasswordResetConfirmView(APIView):
    """POST {uid, token, new_password} → parolayı günceller. Geçersiz bağlantı 400."""

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        from ..observability import log_event
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            log_event(logger, logging.WARNING, "auth.password_reset.rejected", "Şifre sıfırlama reddedildi.",
                      reason="invalid_link" if "token" in serializer.errors
                      else "password_policy" if "new_password" in serializer.errors else "invalid_input")
            serializer.is_valid(raise_exception=True)
        serializer.save()
        log_event(logger, logging.INFO, "auth.password_reset.completed", "Parola sıfırlandı.",
                  user_id=getattr(serializer.validated_data.get("user"), "pk", None))
        return Response({"detail": "Parola güncellendi."}, status=status.HTTP_200_OK)
