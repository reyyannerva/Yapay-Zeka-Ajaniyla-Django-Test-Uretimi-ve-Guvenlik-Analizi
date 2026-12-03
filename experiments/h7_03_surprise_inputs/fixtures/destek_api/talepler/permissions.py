from rest_framework.permissions import SAFE_METHODS, BasePermission


class TalepErisimi(BasePermission):
    """Talebi sahibi ve destek personeli görür; değişiklikler sahibine aittir."""

    def has_object_permission(self, request, view, obj):
        sahip_veya_personel = obj.sahip_id == request.user.id or request.user.is_staff
        if request.method in SAFE_METHODS:
            return sahip_veya_personel
        if request.method in ("PUT", "DELETE"):
            return sahip_veya_personel
        return True
