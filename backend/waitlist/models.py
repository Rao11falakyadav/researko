import secrets
import uuid

from django.db import IntegrityError, models, transaction
from django.utils.text import slugify


def generate_registration_id() -> str:
    """Generate a unique, readable Researko waitlist reference ID."""
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    suffix = ''.join(secrets.choice(alphabet) for _ in range(6))
    return f'RSK-{suffix}'


def generate_referral_code() -> str:
    """Generate a short, unambiguous referral code."""
    alphabet = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    return ''.join(secrets.choice(alphabet) for _ in range(8))


class ResearchInterest(models.Model):
    """Canonical research domain selectable during Step 3."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    category = models.CharField(max_length=80, blank=True, default='General')
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name = 'Research Interest'
        verbose_name_plural = 'Research Interests'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class ParticipationPreference(models.Model):
    """Platform participation goals selectable during Step 4."""

    name = models.CharField(max_length=140, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.CharField(max_length=255, blank=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['display_order', 'name']
        verbose_name = 'Participation Preference'
        verbose_name_plural = 'Participation Preferences'

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class WaitlistRegistration(models.Model):
    """Complete five-step early-access waitlist registration record."""

    ROLE_CHOICES = [
        ('Student', 'Student'),
        ('Professor', 'Professor'),
        ('Researcher', 'Researcher'),
        ('PhD Scholar', 'PhD Scholar'),
        ('Industry Professional', 'Industry Professional'),
        ('Independent Researcher', 'Independent Researcher'),
        ('Other', 'Other'),
    ]

    EDUCATION_LEVEL_CHOICES = [
        ('Undergraduate', 'Undergraduate'),
        ('Postgraduate', 'Postgraduate'),
        ('PhD', 'PhD'),
        ('Postdoctoral', 'Postdoctoral'),
        ('Faculty', 'Faculty'),
        ('Professional', 'Professional'),
        ('Other', 'Other'),
    ]

    ACADEMIC_STATUS_CHOICES = [
        ('Undergraduate', 'Undergraduate'),
        ('Postgraduate', 'Postgraduate'),
        ('PhD', 'PhD'),
        ('Postdoctoral', 'Postdoctoral'),
        ('Faculty', 'Faculty'),
        ('Professional', 'Professional'),
        ('Other', 'Other'),
    ]

    STATUS_CHOICES = [
        ('new', 'New'),
        ('reviewed', 'Reviewed'),
        ('invited', 'Invited'),
    ]

    # Identifiers & referral tracking
    registration_id = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        editable=False,
    )
    access_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )
    referral_code = models.CharField(
        max_length=16,
        unique=True,
        db_index=True,
        editable=False,
    )
    referred_by = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='referrals',
    )
    waitlist_position = models.PositiveIntegerField(
        editable=False,
        default=0,
        db_index=True,
    )

    # Step 1 – Personal information
    full_name = models.CharField(max_length=150)
    email = models.EmailField(unique=True, db_index=True)
    country = models.CharField(max_length=100, db_index=True)
    city = models.CharField(max_length=100)
    university_institution = models.CharField(max_length=200, db_index=True)
    current_role = models.CharField(max_length=40, choices=ROLE_CHOICES, db_index=True)

    # Step 2 – Academic background
    education_level = models.CharField(max_length=40, choices=EDUCATION_LEVEL_CHOICES)
    degree = models.CharField(max_length=150)
    department = models.CharField(max_length=150)
    academic_institution = models.CharField(max_length=200, blank=True)
    graduation_year = models.PositiveIntegerField(null=True, blank=True)
    academic_status = models.CharField(max_length=40, choices=ACADEMIC_STATUS_CHOICES)

    # Step 3 – Research interests
    research_domains = models.ManyToManyField(
        ResearchInterest,
        related_name='registrations',
        blank=False,
    )
    other_research_domain = models.CharField(max_length=150, blank=True)
    specific_topics = models.TextField(blank=True)
    keywords = models.CharField(max_length=500, blank=True)
    current_project = models.TextField(blank=True)

    # Step 4 – Platform participation
    participation_preferences = models.ManyToManyField(
        ParticipationPreference,
        related_name='registrations',
        blank=False,
    )
    biggest_challenge = models.TextField()

    # Step 5 – Professional links and final details
    linkedin_url = models.URLField(max_length=300, blank=True)
    google_scholar_url = models.URLField(max_length=300, blank=True)
    orcid_id = models.CharField(max_length=64, blank=True)
    personal_website = models.URLField(max_length=300, blank=True)
    github_url = models.URLField(max_length=300, blank=True)
    discovery_source = models.CharField(max_length=120)
    most_excited_feature = models.CharField(max_length=120)
    receive_updates = models.BooleanField(default=True)
    privacy_consent = models.BooleanField(default=False)

    # Administration & lifecycle
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='new',
        db_index=True,
    )
    admin_notes = models.TextField(blank=True)
    source_utm = models.CharField(max_length=120, blank=True)
    email_confirmation_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Waitlist Registration'
        verbose_name_plural = 'Waitlist Registrations'

    def save(self, *args, **kwargs):
        self.email = (self.email or '').strip().lower()
        if not self.academic_institution:
            self.academic_institution = self.university_institution

        if not self.registration_id:
            self.registration_id = generate_registration_id()
        if not self.referral_code:
            self.referral_code = generate_referral_code()

        if self._state.adding and not self.waitlist_position:
            for attempt in range(3):
                try:
                    with transaction.atomic():
                        super().save(*args, **kwargs)
                        if not self.waitlist_position:
                            WaitlistRegistration.objects.filter(pk=self.pk).update(
                                waitlist_position=self.pk
                            )
                            self.waitlist_position = self.pk
                    return
                except IntegrityError:
                    if attempt == 2:
                        raise
                    self.registration_id = generate_registration_id()
                    self.referral_code = generate_referral_code()
            return

        super().save(*args, **kwargs)

    @property
    def referral_count(self) -> int:
        return self.referrals.count()

    def __str__(self) -> str:
        return f'{self.registration_id} — {self.full_name} ({self.email})'


class RegistrationActivity(models.Model):
    """Audit trail for registration creation, emails, referrals, and admin status changes."""

    registration = models.ForeignKey(
        WaitlistRegistration,
        on_delete=models.CASCADE,
        related_name='activities',
    )
    action = models.CharField(max_length=80)
    actor = models.CharField(max_length=150, blank=True, default='system')
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Registration Activity'
        verbose_name_plural = 'Registration Activities'

    def __str__(self) -> str:
        return f'{self.registration.registration_id}: {self.action}'
