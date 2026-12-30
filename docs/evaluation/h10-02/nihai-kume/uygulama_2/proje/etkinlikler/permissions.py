from rest_framework.permissions import SAFE_METHODS, BasePermission


class OrganizatorVeyaYonetici(BasePermission):
    message = "Etkinliği yalnızca organizatörü veya yönetici değiştirebilir."

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_staff or obj.organizator_id == request.user.id
