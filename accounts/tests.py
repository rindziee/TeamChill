import base64
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.utils.datastructures import MultiValueDict

from .forms import DEFAULT_SKILLS, NewSkillsField, ProfileForm, cleanup_unused_skills
from .models import Skill

# PNG 1x1 piksel yang valid
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
)


class NewSkillsFieldTests(SimpleTestCase):
    def setUp(self):
        self.field = NewSkillsField(required=False)

    def test_trims_spaces_and_removes_duplicates(self):
        self.assertEqual(self.field.clean(["  Go   lang ", "go lang", "Rust"]), ["Go lang", "Rust"])

    def test_ignores_empty_values(self):
        self.assertEqual(self.field.clean(["", "   "]), [])

    def test_rejects_too_long_name(self):
        with self.assertRaises(Exception):
            self.field.clean(["x" * 31])

    def test_rejects_strange_characters(self):
        with self.assertRaises(Exception):
            self.field.clean(["<script>"])

    def test_allows_common_skill_names(self):
        self.assertEqual(self.field.clean(["C++", "C#", "Node.js", "UI/UX"]), ["C++", "C#", "Node.js", "UI/UX"])

    def test_rejects_more_than_ten_new_skills(self):
        with self.assertRaises(Exception):
            self.field.clean([f"skill{i}" for i in range(11)])


class ProfileFormTests(TestCase):
    def test_class_of_outside_2023_2026_is_rejected(self):
        form = ProfileForm(data={"angkatan": "2019"})
        form.is_valid()
        self.assertIn("angkatan", form.errors)

    def test_class_of_inside_range_is_accepted(self):
        form = ProfileForm(data={"angkatan": "2025"})
        form.is_valid()
        self.assertNotIn("angkatan", form.errors)

    def test_handle_is_cleaned_and_validated(self):
        form = ProfileForm(data={"handle": "@wira.p"})
        form.is_valid()
        self.assertEqual(form.cleaned_data["handle"], "wira.p")
        bad = ProfileForm(data={"handle": "wi ra"})
        bad.is_valid()
        self.assertIn("handle", bad.errors)

    def test_photo_larger_than_limit_is_rejected(self):
        upload = SimpleUploadedFile("a.png", PNG, content_type="image/png")
        with patch("accounts.forms.MAX_PHOTO_BYTES", 10):
            form = ProfileForm(data={}, files={"foto": upload})
            form.is_valid()
        self.assertIn("foto", form.errors)

    def test_small_photo_is_accepted(self):
        upload = SimpleUploadedFile("a.png", PNG, content_type="image/png")
        form = ProfileForm(data={}, files={"foto": upload})
        form.is_valid()
        self.assertNotIn("foto", form.errors)

    def test_too_many_skills_is_rejected(self):
        ids = [Skill.objects.create(name=f"S{i}").pk for i in range(10)]
        data = MultiValueDict({
            "skills": [str(i) for i in ids],
            "skill_baru": [f"New{i}" for i in range(6)],
        })
        form = ProfileForm(data=data)
        form.is_valid()
        self.assertIn("skills", form.errors)


class SkillCleanupTests(TestCase):
    def test_unused_custom_skill_is_deleted_but_default_skill_stays(self):
        Skill.objects.create(name="Golang")
        Skill.objects.create(name=DEFAULT_SKILLS[0])
        cleanup_unused_skills()
        self.assertFalse(Skill.objects.filter(name="Golang").exists())
        self.assertTrue(Skill.objects.filter(name=DEFAULT_SKILLS[0]).exists())
