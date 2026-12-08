"""Isi data demo biar Discover & Tim langsung bisa dicoba.

Jalankan: python manage.py seed_demo
Aman dijalankan berulang (pakai get_or_create / update_or_create).
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Profile, Skill
from chat.services import ensure_team_chat
from competitions.models import Competition
from matching.models import PartnerSearch
from teams.models import Team, TeamMember

SKILLS = [
    "Python", "UI/UX", "Data Science", "Business Case", "Flutter", "Web Dev",
    "Figma", "React", "Pitching", "Machine Learning", "Node.js", "Docker",
]

COMPETITIONS = [
    ("Gemastik", "gemastik", "Hackathon"),
    ("FindIT", "findit", "Business Case"),
    ("UI/UX Competition", "uiux-comp", "UI/UX"),
    ("Data Science Fair", "data-science-fair", "Data Science"),
]

PEOPLE = [
    {
        "username": "raka",
        "nama": "Raka Pratama",
        "handle": "raka",
        "jurusan": "Computer Science",
        "angkatan": 2023,
        "bio": "Udah 3x ikut hackathon, suka begadang tapi tetap chill. Cari frontend & desainer.",
        "skills": ["Python", "Node.js", "Docker"],
        "competition": "gemastik",
    },
    {
        "username": "aulia",
        "nama": "Aulia Putri",
        "handle": "aulia",
        "jurusan": "Information Systems",
        "angkatan": 2022,
        "bio": "Pixel perfectionist. Pernah juara 2 UX Fest. Cari dev yang sabar sama revisi.",
        "skills": ["Figma", "UI/UX", "Web Dev"],
        "competition": "uiux-comp",
    },
    {
        "username": "bimo",
        "nama": "Bimo Santoso",
        "handle": "bimo",
        "jurusan": "Information Systems",
        "angkatan": 2023,
        "bio": "Jago ngomong di depan juri, suka bikin deck rapi. Butuh analis data.",
        "skills": ["Business Case", "Pitching"],
        "competition": "findit",
    },
    {
        "username": "citra",
        "nama": "Citra Lestari",
        "handle": "citra",
        "jurusan": "Data Science",
        "angkatan": 2022,
        "bio": "Hobi ngulik dataset aneh. Cari partner buat Data Science Contest.",
        "skills": ["Python", "Data Science", "Machine Learning"],
        "competition": "data-science-fair",
    },
    {
        "username": "dimas",
        "nama": "Dimas Aditya",
        "handle": "dimas",
        "jurusan": "Computer Science",
        "angkatan": 2024,
        "bio": "Bisa bikin UI cepat dan cakep. Lagi cari backend dan PM.",
        "skills": ["React", "Web Dev", "Figma"],
        "competition": "gemastik",
    },
    {
        "username": "evelyn",
        "nama": "Evelyn Tan",
        "handle": "evelyn",
        "jurusan": "Information Systems",
        "angkatan": 2023,
        "bio": "Suka bedah studi kasus. Mau tim yang santai tapi serius pas deadline.",
        "skills": ["Business Case", "Pitching"],
        "competition": "findit",
    },
    {
        "username": "fajar",
        "nama": "Fajar Nugroho",
        "handle": "fajar",
        "jurusan": "Computer Science",
        "angkatan": 2022,
        "bio": "Pernah deploy model ke produksi. Cari yang jago visualisasi.",
        "skills": ["Python", "Machine Learning", "Data Science"],
        "competition": "data-science-fair",
    },
    {
        "username": "gita",
        "nama": "Gita Maharani",
        "handle": "gita",
        "jurusan": "Information Systems",
        "angkatan": 2023,
        "bio": "Paham perilaku user. Butuh UI designer buat kolaborasi.",
        "skills": ["UI/UX", "Figma"],
        "competition": "uiux-comp",
    },
]

TEAMS = [
    {
        "nama": "Party Alpha",
        "competition": "gemastik",
        "leader": "raka",
        "members": ["dimas"],
        "max_members": 4,
        "deskripsi": "Target juara Hackathon kampus. Ngoding santai, deadline serius.",
        "skills_wanted": ["React", "Figma"],
    },
    {
        "nama": "Party Beta",
        "competition": "uiux-comp",
        "leader": "aulia",
        "members": ["gita"],
        "max_members": 4,
        "deskripsi": "Fokus bikin produk yang enak dipakai. Rajin riset dan prototyping.",
        "skills_wanted": ["Web Dev"],
    },
    {
        "nama": "Party Gamma",
        "competition": "findit",
        "leader": "bimo",
        "members": [],
        "max_members": 3,
        "deskripsi": "Lagi nyiapin business case. Butuh yang jago angka dan storytelling.",
        "skills_wanted": ["Data Science", "Pitching"],
    },
    {
        "nama": "Party Delta",
        "competition": "data-science-fair",
        "leader": "citra",
        "members": ["fajar"],
        "max_members": 3,
        "deskripsi": "Tim data science, suka dataset aneh dan visualisasi keren.",
        "skills_wanted": ["Python", "Data Science"],
    },
]


class Command(BaseCommand):
    help = "Seed data demo: skill, lomba, user+profil, PartnerSearch, dan tim."

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()

        skills = {}
        for name in SKILLS:
            obj, _ = Skill.objects.get_or_create(name=name)
            skills[name] = obj

        comps = {}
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
            comps[slug] = obj

        users = {}
        for person in PEOPLE:
            user, created = User.objects.get_or_create(username=person["username"])

            # FIX: isi first_name/last_name supaya get_full_name() di chat tidak kosong
            first, _, last = person["nama"].partition(" ")
            user.first_name = first
            user.last_name = last
            if created:
                # Ganti ke user.set_password("demo1234") kalau mau bisa login sebagai user demo
                user.set_unusable_password()
            user.save()

            # FIX: update_or_create, bukan get_or_create. Kalau ada signal post_save yang
            # sudah bikin Profile kosong, `defaults` di get_or_create bakal diabaikan.
            profile, _ = Profile.objects.update_or_create(
                user=user,
                defaults={
                    "nama_lengkap": person["nama"],
                    "handle": person["handle"],
                    "jurusan": person["jurusan"],
                    "angkatan": person["angkatan"],
                    "bio": person["bio"],
                },
            )
            profile.skills.set([skills[s] for s in person["skills"] if s in skills])
            PartnerSearch.objects.get_or_create(
                user=user,
                competition=comps[person["competition"]],
                defaults={"is_active": True, "note": person["bio"]},
            )
            users[person["username"]] = user

        for spec in TEAMS:
            competition = comps[spec["competition"]]
            leader = users[spec["leader"]]
            team, created = Team.objects.get_or_create(
                nama=spec["nama"],
                competition=competition,
                defaults={
                    "deskripsi": spec["deskripsi"],
                    "max_members": spec["max_members"],
                    "leader": leader,
                },
            )
            TeamMember.objects.get_or_create(team=team, user=leader, defaults={"role": "Leader"})
            team.skills_wanted.set([skills[s] for s in spec["skills_wanted"] if s in skills])
            members = [leader]
            for username in spec["members"]:
                member = users[username]
                TeamMember.objects.get_or_create(team=team, user=member)
                members.append(member)
            # chat tim + semua anggotanya selalu sinkron dengan daftar anggota (aman dijalankan ulang)
            ensure_team_chat(team.pk, team.nama, members=members, competition=competition)

        self.stdout.write(self.style.SUCCESS(
            f"Seed selesai: {len(skills)} skill, {len(comps)} lomba, "
            f"{len(users)} user demo, {len(TEAMS)} tim."
        ))