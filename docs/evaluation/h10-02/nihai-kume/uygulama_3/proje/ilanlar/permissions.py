from rest_framework.permissions import SAFE_METHODS, BasePermission


class IlanSahibiVeyaYonetici(BasePermission):
    message = "Bu ilan üzerinde işlem yetkiniz yok."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_staff or obj.ilan_veren_id == request.user.id
