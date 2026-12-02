from rest_framework import serializers

from .models import Coupon, Product


class ProductSerializer(serializers.ModelSerializer):
    seller = serializers.ReadOnlyField(source="seller.username")

    class Meta:
        model = Product
        fields = ["id", "seller", "name", "slug", "stock", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = "__all__"
