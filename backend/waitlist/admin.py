import csv

from django.contrib import admin
from django.db import transaction
from django.http import HttpResponse

from .models import (
    ParticipationPreference,
    RegistrationActivity,
    ResearchInterest,
    WaitlistRegistration,
)
from .utils import sanitize_csv_cell


@admin.register(ResearchInterest)
class ResearchInterestAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'category', 'display_order')
    list_editable = ('display_order',)
    search_fields = ('name', 'category')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(ParticipationPreference)
class ParticipationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'display_order')
    list_editable = ('display_order',)
    search_fields = ('name',)
    prepopulated_fields = {'slug': ('name',)}


class RegistrationActivityInline(admin.TabularInline):
    model = RegistrationActivity
    extra = 0
    readonly_fields = ('action', 'actor', 'details', 'created_at')
    can_delete = False


@admin.register(WaitlistRegistration)
class WaitlistRegistrationAdmin(admin.ModelAdmin):
    list_display = (
        'registration_id',
        'full_name',
        'email',
        'current_role',
        'university_institution',
        'country',
        'status',
        'waitlist_position',
        'created_at',
    )
    list_filter = (
        'status',
        'current_role',
        'education_level',
        'country',
        'research_domains',
        'created_at',
    )
    search_fields = (
        'registration_id',
        'full_name',
        'email',
        'university_institution',
        'country',
        'city',
        'specific_topics',
        'keywords',
    )
    readonly_fields = (
        'registration_id',
        'access_token',
        'referral_code',
        'referred_by',
        'waitlist_position',
        'email_confirmation_sent',
        'created_at',
        'updated_at',
    )
    filter_horizontal = ('research_domains', 'participation_preferences')
    inlines = [RegistrationActivityInline]
    actions = ['mark_reviewed', 'mark_invited', 'export_selected_csv']

    def _bulk_status_update(self, request, queryset, new_status, label):
        updated = 0
        with transaction.atomic():
            for registration in queryset.select_for_update():
                old_status = registration.status
                if old_status == new_status:
                    continue
                registration.status = new_status
                registration.save(update_fields=['status', 'updated_at'])
                RegistrationActivity.objects.create(
                    registration=registration,
                    action='status_changed',
                    actor=request.user.get_username(),
                    details=(
                        f'Status updated from "{old_status}" '
                        f'to "{new_status}" via Django Admin.'
                    ),
                )
                updated += 1
        self.message_user(request, f'{updated} registration(s) marked as {label}.')

    @admin.action(description='Mark selected registrations as Reviewed')
    def mark_reviewed(self, request, queryset):
        self._bulk_status_update(request, queryset, 'reviewed', 'Reviewed')

    @admin.action(description='Mark selected registrations as Invited')
    def mark_invited(self, request, queryset):
        self._bulk_status_update(request, queryset, 'invited', 'Invited')

    @admin.action(description='Export selected registrations to CSV')
    def export_selected_csv(self, request, queryset):
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="researko-waitlist-selected.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'Registration ID',
            'Waitlist Position',
            'Full Name',
            'Email',
            'Country',
            'City',
            'Institution',
            'Role',
            'Education Level',
            'Research Domains',
            'Status',
            'Created At',
        ])
        for reg in queryset.prefetch_related('research_domains'):
            writer.writerow([
                sanitize_csv_cell(reg.registration_id),
                reg.waitlist_position,
                sanitize_csv_cell(reg.full_name),
                sanitize_csv_cell(reg.email),
                sanitize_csv_cell(reg.country),
                sanitize_csv_cell(reg.city),
                sanitize_csv_cell(reg.university_institution),
                sanitize_csv_cell(reg.current_role),
                sanitize_csv_cell(reg.education_level),
                sanitize_csv_cell('; '.join(d.name for d in reg.research_domains.all())),
                sanitize_csv_cell(reg.status),
                reg.created_at.isoformat(),
            ])
        return response


@admin.register(RegistrationActivity)
class RegistrationActivityAdmin(admin.ModelAdmin):
    list_display = ('registration', 'action', 'actor', 'created_at')
    list_filter = ('action', 'created_at')
    search_fields = ('registration__registration_id', 'registration__email', 'details')
    readonly_fields = ('registration', 'action', 'actor', 'details', 'created_at')


admin.site.site_header = 'Researko Administration'
admin.site.site_title = 'Researko Admin'
admin.site.index_title = 'Early-Access Waitlist Management'
