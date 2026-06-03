"""Sérialiseurs DRF de l'app `chat`."""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Conversation, Message

User = get_user_model()


class MessageSerializer(serializers.ModelSerializer):
    sender_email = serializers.EmailField(
        source="sender.email", read_only=True
    )

    class Meta:
        model = Message
        fields = [
            "id",
            "conversation",
            "sender",
            "sender_email",
            "content",
            "created_at",
        ]
        # `sender_email` est un champ déclaré : exclu de read_only_fields.
        read_only_fields = ["id", "sender", "created_at"]


class ConversationSerializer(serializers.ModelSerializer):
    participants_emails = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "id",
            "participants",
            "participants_emails",
            "service",
            "last_message",
            "created_at",
            "updated_at",
        ]
        # participants_emails/last_message sont des SerializerMethodField
        # (déjà read_only) : seuls les champs du modèle figurent ici.
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_participants_emails(self, obj) -> list[str]:
        return list(obj.participants.values_list("email", flat=True))

    def get_last_message(self, obj):
        last = obj.messages.last()
        return MessageSerializer(last).data if last else None


class ConversationCreateSerializer(serializers.Serializer):
    """Création/récupération d'une conversation avec un autre utilisateur."""

    recipient = serializers.IntegerField()
    service = serializers.IntegerField(required=False, allow_null=True)

    def validate_recipient(self, value: int) -> int:
        request = self.context["request"]
        if value == request.user.id:
            raise serializers.ValidationError(
                "Impossible de démarrer une conversation avec soi-même."
            )
        if not User.objects.filter(pk=value, is_active=True).exists():
            raise serializers.ValidationError("Destinataire introuvable.")
        return value
