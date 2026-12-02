from rest_framework import serializers

from .models import AIJob


class AIJobSerializer(serializers.ModelSerializer):
    # The UUID, never the sequential id (which reveals platform activity).
    id = serializers.UUIDField(source="public_id", read_only=True)
    sheet_id = serializers.SerializerMethodField()

    class Meta:
        model = AIJob
        fields = [
            "id",
            "kind",
            "status",
            "error",
            "sheet_id",
            "created_at",
            "finished_at",
        ]
        read_only_fields = fields

    def get_sheet_id(self, job: AIJob) -> int | None:
        return job.result.get("sheet_id")


class QuotaSerializer(serializers.Serializer):
    limit = serializers.IntegerField()
    used = serializers.IntegerField()
    remaining = serializers.IntegerField()
    external_processing = serializers.BooleanField()
