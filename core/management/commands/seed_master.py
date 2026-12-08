"""Isi data master (skill & lomba). AMAN untuk production, tanpa user palsu.

Jalankan: python manage.py seed_master
Aman dijalankan berulang (pakai get_or_create).
"""
from django.core.management.base import BaseCommand

from accounts.models import Skill
from competitions.models import Competition

SKILLS = [
    "Python", "UI/UX", "Data Science", "Business Case", "Flutter", "Web Dev",
    "Figma", "React", "Pitching", "Machine Learning", "Node.js", "Docker",
]

# (nama, slug, kategori). Ganti/tambah sesuai lomba asli.
COMPETITIONS = [
    ("Gemastik", "gemastik", "Hackathon"),
    ("FindIT", "findit", "Business Case"),
    ("UI/UX Competition", "uiux-comp", "UI/UX"),
    ("Data Science Fair", "data-science-fair", "Data Science"),
]


class Command(BaseCommand):
    help = "Isi skill dan lomba (aman buat production)."

    def handle(self, *args, **options):
        for name in SKILLS:
            Skill.objects.get_or_create(name=name)

        for name, slug, category in COMPETITIONS:
            obj, _ = Competition.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "category": category,
                    "organizer": "Fasilkom UI",
                    "min_team_size": 2,
                    "max_team_size": 4,
                    "is_approved": True,
                },
            )
            if not obj.is_approved:
                obj.is_approved = True
                obj.save(update_fields=["is_approved"])

        self.stdout.write(self.style.SUCCESS(
            f"Selesai: {len(SKILLS)} skill, {len(COMPETITIONS)} lomba."
        ))