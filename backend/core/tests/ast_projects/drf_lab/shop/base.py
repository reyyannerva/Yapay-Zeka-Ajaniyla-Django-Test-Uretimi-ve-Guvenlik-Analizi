from rest_framework import generics
from rest_framework.permissions import IsAdminUser


class AdminOnlyBase(generics.GenericAPIView):
    permission_classes = [IsAdminUser]
