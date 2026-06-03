"""Sérialiseurs DRF de l'app `accounts`."""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Profile

User = get_user_model()


class ProfileSerializer(serializers.ModelSerializer):
    """Profil public d'un utilisateur."""

    class Meta:
        model = Profile
        fields = [
            "bio",
            "headline",
            "location",
            "hourly_rate",
            "avatar",
        ]


class UserSerializer(serializers.ModelSerializer):
    """Représentation publique d'un utilisateur (avec son profil imbriqué)."""

    profile = ProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "date_joined",
            "profile",
        ]
        read_only_fields = ["id", "date_joined"]


class RegisterSerializer(serializers.ModelSerializer):
    """Inscription : crée un utilisateur avec un mot de passe validé."""

    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "password"]
        read_only_fields = ["id"]

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Mise à jour du profil de l'utilisateur courant."""

    class Meta:
        model = Profile
        fields = ["bio", "headline", "location", "hourly_rate", "avatar"]
