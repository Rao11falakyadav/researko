import re

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .models import (
    ParticipationPreference,
    RegistrationActivity,
    ResearchInterest,
    WaitlistRegistration,
)

ORCID_PATTERN = re.compile(r'^(\d{4}-){3}\d{3}[\dX]$')


class ResearchInterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResearchInterest
        fields = ['id', 'name', 'slug', 'category']


class ParticipationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = ParticipationPreference
        fields = ['id', 'name', 'slug', 'description']


class WaitlistRegistrationCreateSerializer(serializers.ModelSerializer):
    research_domains = serializers.SlugRelatedField(
        many=True,
        slug_field='slug',
        queryset=ResearchInterest.objects.all(),
    )
    participation_preferences = serializers.SlugRelatedField(
        many=True,
        slug_field='slug',
        queryset=ParticipationPreference.objects.all(),
    )
    referral_code_used = serializers.CharField(
        required=False,
        allow_blank=True,
        write_only=True,
    )

    class Meta:
        model = WaitlistRegistration
        fields = [
            # Step 1
            'full_name',
            'email',
            'country',
            'city',
            'university_institution',
            'current_role',
            # Step 2
            'education_level',
            'degree',
            'department',
            'academic_institution',
            'graduation_year',
            'academic_status',
            # Step 3
            'research_domains',
            'other_research_domain',
            'specific_topics',
            'keywords',
            'current_project',
            # Step 4
            'participation_preferences',
            'biggest_challenge',
            # Step 5
            'linkedin_url',
            'google_scholar_url',
            'orcid_id',
            'personal_website',
            'github_url',
            'discovery_source',
            'most_excited_feature',
            'receive_updates',
            'privacy_consent',
            # Metadata
            'referral_code_used',
            'source_utm',
        ]

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if WaitlistRegistration.objects.filter(email__iexact=normalized).exists():
            raise serializers.ValidationError(
                'This email address is already registered on the Researko waitlist.'
            )
        return normalized

    def validate_full_name(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise serializers.ValidationError('Please enter your full name.')
        return cleaned

    def validate_graduation_year(self, value):
        if value is None:
            return None
        current_year = timezone.now().year
        if value < 1950 or value > current_year + 15:
            raise serializers.ValidationError(
                f'Graduation year must be between 1950 and {current_year + 15}.'
            )
        return value

    def validate_research_domains(self, value):
        if not value:
            raise serializers.ValidationError('Select at least one research domain.')
        return value

    def validate_participation_preferences(self, value):
        if not value:
            raise serializers.ValidationError('Select at least one participation preference.')
        return value

    def validate_biggest_challenge(self, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise serializers.ValidationError(
                'Please share at least a brief sentence (10+ characters) about your challenge.'
            )
        return cleaned

    def validate_orcid_id(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            return ''
        # Allow passing either bare ORCID (0000-0002-1825-0097) or https://orcid.org/0000-...
        if cleaned.startswith('https://orcid.org/') or cleaned.startswith('http://orcid.org/'):
            cleaned = cleaned.rstrip('/').split('/')[-1]
        if not ORCID_PATTERN.match(cleaned):
            raise serializers.ValidationError(
                'Enter a valid ORCID iD (e.g., 0000-0002-1825-0097).'
            )
        return cleaned

    def validate_privacy_consent(self, value: bool) -> bool:
        if not value:
            raise serializers.ValidationError(
                'You must agree to the Privacy Policy to join the waitlist.'
            )
        return value

    def create(self, validated_data):
        domains = validated_data.pop('research_domains')
        preferences = validated_data.pop('participation_preferences')
        referral_code_used = validated_data.pop('referral_code_used', '').strip().upper()

        referrer = None
        if referral_code_used:
            referrer = WaitlistRegistration.objects.filter(
                referral_code=referral_code_used
            ).first()

        with transaction.atomic():
            registration = WaitlistRegistration.objects.create(
                referred_by=referrer,
                **validated_data,
            )
            registration.research_domains.set(domains)
            registration.participation_preferences.set(preferences)

            RegistrationActivity.objects.create(
                registration=registration,
                action='registered',
                actor=registration.email,
                details=(
                    f'Joined waitlist at position #{registration.waitlist_position}.'
                    + (f' Referred by {referrer.registration_id}.' if referrer else '')
                ),
            )
            if referrer:
                RegistrationActivity.objects.create(
                    registration=referrer,
                    action='referral_credited',
                    actor=registration.email,
                    details=f'New registration {registration.registration_id} joined via referral link.',
                )

        return registration


class WaitlistConfirmationSerializer(serializers.ModelSerializer):
    """Safe confirmation payload returned ONLY to the registering user or token holder."""

    research_domains = ResearchInterestSerializer(many=True, read_only=True)
    participation_preferences = ParticipationPreferenceSerializer(many=True, read_only=True)
    referral_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = WaitlistRegistration
        fields = [
            'registration_id',
            'access_token',
            'full_name',
            'email',
            'current_role',
            'university_institution',
            'waitlist_position',
            'referral_code',
            'referral_count',
            'status',
            'research_domains',
            'participation_preferences',
            'created_at',
        ]


class RegistrationActivitySerializer(serializers.ModelSerializer):
    class Meta:
        model = RegistrationActivity
        fields = ['id', 'action', 'actor', 'details', 'created_at']


class AdminRegistrationListSerializer(serializers.ModelSerializer):
    research_domains = serializers.SlugRelatedField(
        many=True,
        read_only=True,
        slug_field='name',
    )
    participation_preferences = serializers.SlugRelatedField(
        many=True,
        read_only=True,
        slug_field='name',
    )
    referral_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = WaitlistRegistration
        fields = [
            'registration_id',
            'full_name',
            'email',
            'country',
            'city',
            'university_institution',
            'current_role',
            'education_level',
            'degree',
            'department',
            'academic_institution',
            'graduation_year',
            'academic_status',
            'research_domains',
            'other_research_domain',
            'specific_topics',
            'keywords',
            'current_project',
            'participation_preferences',
            'biggest_challenge',
            'linkedin_url',
            'google_scholar_url',
            'orcid_id',
            'personal_website',
            'github_url',
            'discovery_source',
            'most_excited_feature',
            'receive_updates',
            'privacy_consent',
            'status',
            'admin_notes',
            'waitlist_position',
            'referral_code',
            'referral_count',
            'source_utm',
            'email_confirmation_sent',
            'created_at',
            'updated_at',
        ]


class AdminRegistrationDetailSerializer(AdminRegistrationListSerializer):
    activities = RegistrationActivitySerializer(many=True, read_only=True)
    referred_by_id = serializers.CharField(
        source='referred_by.registration_id',
        read_only=True,
        default=None,
    )

    class Meta(AdminRegistrationListSerializer.Meta):
        fields = AdminRegistrationListSerializer.Meta.fields + [
            'referred_by_id',
            'activities',
        ]


class AdminRegistrationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = WaitlistRegistration
        fields = ['status', 'admin_notes']
