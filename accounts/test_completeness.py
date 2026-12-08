from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import Profile, Skill
from .views import _completeness, _detail_context


class CompletenessTests(TestCase):
    def make_profile(self, **kw):
        user = get_user_model().objects.create_user(f"user{Profile.objects.count()}", password="x")
        data = {"user": user, "nama_lengkap": "Wira", "jurusan": "Information Systems", "angkatan": 2026}
        data.update(kw)
        return Profile.objects.create(**data)

    def test_checklist_has_nine_items(self):
        self.assertEqual(len(_completeness(self.make_profile())), 9)

    def test_minimal_profile_lists_what_is_missing(self):
        ctx = _detail_context(self.make_profile())
        self.assertEqual(ctx["pct"], 33)
        for label in ("Photo", "Social media", "Bio", "Links", "Skills", "Looking for"):
            self.assertIn(label, ctx["missing"])
        self.assertNotIn("Display name", ctx["missing"])

    def test_complete_profile_has_nothing_missing(self):
        profile = self.make_profile(
            handle="wira", bio="hello", github="https://github.com/wira",
            foto="profiles/wira.png", looking_for=["Hackathon"],
        )
        profile.skills.add(Skill.objects.create(name="Python"))
        ctx = _detail_context(profile)
        self.assertEqual(ctx["missing"], [])
        self.assertEqual(ctx["pct"], 100)
