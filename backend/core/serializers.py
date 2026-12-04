"""ReferenceRequirement için asgari doğrulama sözleşmesi — H4-01 / Issue #33.

API uç noktaları H4-04 (#36) kapsamındadır; burada yalnızca izinli HTTP yöntemlerini ve
``specification`` yapısını (veri sözlüğü 10.2) doğrulayan serializer'lar tanımlanır. Aynı kural
veritabanında ``ck_reference_requirements_access_rule_method`` kısıtıyla da zorlanır.
"""
import json
import re

from drf_spectacular.utils import PolymorphicProxySerializer, extend_schema_field
from rest_framework import serializers

from .choices import HTTP_METHODS
from .models import ReferenceRequirement


_ROLE_RE = re.compile(r"^[\w\-]{1,50}$")


class AccessRuleSpecificationSerializer(serializers.Serializer):
    schema_version = serializers.IntegerField(min_value=1, max_value=1)
    endpoint = serializers.CharField(max_length=500, allow_blank=False)
    method = serializers.ChoiceField(choices=list(HTTP_METHODS))
    expected_status_by_role = serializers.DictField(
        child=serializers.IntegerField(min_value=100, max_value=599), allow_empty=False
    )
    # Faz C (girdi doğrulama): isteğe bağlı JSON istek gövdesi. Yalnızca VERİDİR; hiçbir zaman çalıştırılmaz veya
    # değerlendirilmez. Boyut ve derinlik sınırlıdır.
    request_body = serializers.JSONField(required=False)

    def validate_request_body(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("İstek gövdesi bir JSON nesnesi olmalıdır.", code="invalid_body")

        def depth(v, d=0):
            if isinstance(v, dict):
                return max([depth(x, d + 1) for x in v.values()] + [d + 1])
            if isinstance(v, list):
                return max([depth(x, d + 1) for x in v] + [d + 1])
            return d
        if len(json.dumps(value, ensure_ascii=False)) > 4096 or depth(value) > 4:
            raise serializers.ValidationError("İstek gövdesi en fazla 4096 karakter ve 4 düzey derinlikte olabilir.",
                                              code="body_too_large")
        return value

    # H6-02 / #46: uç nokta yolu ve rol adları da doğrulanır (önceden yalnızca tür/aralık kontrolü vardı).
    # Bu ek kurallar yalnızca specification bu istekte gönderildiğinde (context["strict"]) uygulanır;
    # H6-02 öncesi kaydedilmiş kayıtlar örneğin yalnızca is_active değiştirilerek güncellenebilir.
    def validate_endpoint(self, value: str) -> str:
        if not self.context.get("strict", True):
            return value
        if not value.startswith("/") or any(ch.isspace() for ch in value) or "://" in value:
            raise serializers.ValidationError("Uç nokta '/' ile başlayan, boşluk içermeyen bir yol olmalıdır.",
                                              code="invalid_endpoint")
        return value

    def validate_expected_status_by_role(self, value: dict) -> dict:
        if not self.context.get("strict", True):
            return value
        bad = [k for k in value if not isinstance(k, str) or not _ROLE_RE.match(k)]
        if bad:
            raise serializers.ValidationError(
                "Rol adları 1-50 karakterlik harf, rakam, '_' veya '-' olmalıdır.", code="invalid_role")
        return value


class RoleSpecificationSerializer(serializers.Serializer):
    schema_version = serializers.IntegerField(min_value=1, max_value=1)
    role = serializers.CharField(max_length=50)


class DeployExpectationSpecificationSerializer(serializers.Serializer):
    schema_version = serializers.IntegerField(min_value=1, max_value=1)
    setting = serializers.CharField(max_length=100)
    expected_value = serializers.JSONField()
    check_id = serializers.CharField(max_length=50, required=False)


@extend_schema_field(PolymorphicProxySerializer(
    component_name="ReferenceSpecification",
    serializers=[RoleSpecificationSerializer, AccessRuleSpecificationSerializer, DeployExpectationSpecificationSerializer],
    resource_type_field_name=None,
))
class SpecificationField(serializers.JSONField):
    """``specification`` JSON'u; davranış ``JSONField`` ile aynıdır, yalnızca OpenAPI şeması kategoriye göre
    yapıyı (oneOf) ve ``ACCESS_RULE.method`` enum'unu gösterir (H4-05 / Issue #37). Doğrulama ``validate``'tedir."""


@extend_schema_field({"type": "string", "enum": list(HTTP_METHODS), "nullable": True, "readOnly": True,
                      "description": "ACCESS_RULE satırının HTTP metodu; diğer kategorilerde null."})
class HttpMethodReadField(serializers.CharField):
    pass


SPECIFICATION_SERIALIZERS = {
    ReferenceRequirement.Category.ROLE: RoleSpecificationSerializer,
    ReferenceRequirement.Category.ACCESS_RULE: AccessRuleSpecificationSerializer,
    ReferenceRequirement.Category.DEPLOY_EXPECTATION: DeployExpectationSpecificationSerializer,
}


class ReferenceRequirementSerializer(serializers.ModelSerializer):
    http_method = HttpMethodReadField(read_only=True)
    specification = SpecificationField(required=False)

    class Meta:
        model = ReferenceRequirement
        fields = [
            "id", "project", "requirement_code", "category", "source", "title", "description",
            "expected_result", "specification", "is_active", "revision", "http_method", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "revision", "created_at", "updated_at"]

    def validate(self, attrs):
        category = attrs.get("category", getattr(self.instance, "category", None))
        spec = attrs.get("specification", getattr(self.instance, "specification", {}))
        if not isinstance(spec, dict):
            raise serializers.ValidationError({"specification": "JSON nesnesi olmalıdır."})
        strict = self.instance is None or "specification" in attrs
        spec_serializer = SPECIFICATION_SERIALIZERS[category](data=spec, context={"strict": strict})
        if not spec_serializer.is_valid():
            raise serializers.ValidationError({"specification": spec_serializer.errors})
        # H6-02 / #46: tanımsız specification anahtarları sessizce saklanmaz (bağımsız referans sözleşmesi).
        unknown = sorted(set(spec) - set(spec_serializer.fields)) if strict else []
        if unknown:
            raise serializers.ValidationError(
                {"specification": {k: ["Bu kategori için tanımlı bir alan değil."] for k in unknown}},
                code="unknown_field")
        if category != ReferenceRequirement.Category.ROLE and not attrs.get(
            "expected_result", getattr(self.instance, "expected_result", "")
        ):
            raise serializers.ValidationError({"expected_result": "ROLE dışındaki kategorilerde zorunludur."})
        return attrs
