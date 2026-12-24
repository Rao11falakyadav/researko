from django.db import migrations
from django.utils.text import slugify


RESEARCH_DOMAINS = [
    ('Artificial Intelligence', 'AI & Computing'),
    ('Machine Learning', 'AI & Computing'),
    ('Computer Science', 'AI & Computing'),
    ('Robotics', 'Engineering & Robotics'),
    ('Data Science', 'AI & Computing'),
    ('Biotechnology', 'Life Sciences'),
    ('Medicine and Healthcare', 'Life Sciences'),
    ('Physics', 'Physical Sciences'),
    ('Chemistry', 'Physical Sciences'),
    ('Mathematics', 'Formal Sciences'),
    ('Environmental Science', 'Earth & Climate'),
    ('Social Sciences', 'Social & Economic'),
    ('Economics', 'Social & Economic'),
    ('Engineering', 'Engineering & Robotics'),
    ('Humanities', 'Arts & Humanities'),
    ('Other', 'Interdisciplinary'),
]

PARTICIPATION_PREFERENCES = [
    ('Discover research papers', 'Find curated literature, preprints, and breakthrough publications.'),
    ('Find research collaborators', 'Match with co-authors, labs, and interdisciplinary peers.'),
    ('Publish research opportunities', 'Post open projects, fellowships, and assistantships.'),
    ('Join research discussions', 'Debate methodologies, hypotheses, and emerging findings.'),
    ('Share research projects', 'Showcase active experiments, datasets, and pre-prints.'),
    ('Find research mentors', 'Connect with experienced scholars and principal investigators.'),
    ('Mentor other researchers', 'Guide emerging undergraduate, postgraduate, and PhD talent.'),
    ('Build interdisciplinary connections', 'Bridge methods across fields and institutions globally.'),
]


def seed_taxonomy(apps, schema_editor):
    ResearchInterest = apps.get_model('waitlist', 'ResearchInterest')
    ParticipationPreference = apps.get_model('waitlist', 'ParticipationPreference')

    for order, (name, category) in enumerate(RESEARCH_DOMAINS, start=1):
        ResearchInterest.objects.update_or_create(
            slug=slugify(name),
            defaults={
                'name': name,
                'category': category,
                'display_order': order,
            },
        )

    for order, (name, description) in enumerate(PARTICIPATION_PREFERENCES, start=1):
        ParticipationPreference.objects.update_or_create(
            slug=slugify(name),
            defaults={
                'name': name,
                'description': description,
                'display_order': order,
            },
        )


def unseed_taxonomy(apps, schema_editor):
    ResearchInterest = apps.get_model('waitlist', 'ResearchInterest')
    ParticipationPreference = apps.get_model('waitlist', 'ParticipationPreference')
    ResearchInterest.objects.filter(slug__in=[slugify(n) for n, _ in RESEARCH_DOMAINS]).delete()
    ParticipationPreference.objects.filter(
        slug__in=[slugify(n) for n, _ in PARTICIPATION_PREFERENCES]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('waitlist', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed_taxonomy, reverse_code=unseed_taxonomy),
    ]
