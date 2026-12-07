import re

from django import forms
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db.models import Q

from .models import Profile, Achievement, Skill

JURUSAN = ["Information Systems", "Computer Science", "Artificial Intelligence", "Computer Science KKI"]
LOOKING_FOR = ["Hackathon", "UI/UX", "Business Case", "Data Science"]
# Skill bawaan yang muncul sebagai chip untuk semua user.
# Skill buatan user lain TIDAK ikut muncul, hanya skill milik profil yang sedang diedit.
DEFAULT_SKILLS = [
    "React", "Figma", "UI design", "Python", "SQL",
    "Pitching", "Flutter", "Data viz", "Copywriting", "Public speaking",
]

MAX_PHOTO_BYTES = 2 * 1024 * 1024   # 2 MB
MAX_SKILLS = 15                      # skill per profil
MAX_NEW_SKILLS = 10                  # skill baru per sekali simpan
MAX_SKILL_NAME = 30
SKILL_NAME_RE = re.compile(r"^[\w+#./ -]+$")
HANDLE_RE = re.compile(r"^[A-Za-z0-9._]+$")


class NewSkillsField(forms.Field):
    """Skill baru: tiap skill dikirim browser sebagai input 'skill_baru' sendiri (satu per chip)."""
    widget = forms.MultipleHiddenInput

    def clean(self, value):
        names = []
        for raw in value or []:
            name = " ".join(str(raw).split())  # rapikan spasi
            if not name:
                continue
            if len(name) > MAX_SKILL_NAME:
                raise forms.ValidationError(f"Skill names must be {MAX_SKILL_NAME} characters or fewer.")
            if not SKILL_NAME_RE.match(name):
                raise forms.ValidationError("Skill names may only use letters, numbers, spaces and + # . / -")
            if name.lower() not in [n.lower() for n in names]:
                names.append(name)
        if len(names) > MAX_NEW_SKILLS:
            raise forms.ValidationError(f"Add at most {MAX_NEW_SKILLS} new skills at a time.")
        return names


def cleanup_unused_skills():
    """Hapus skill buatan user yang sudah tidak dipakai siapa pun (di semua app)."""
    relations = [
        f for f in Skill._meta.get_fields(include_hidden=True)
        if f.auto_created and not f.concrete and (f.one_to_many or f.one_to_one or f.many_to_many)
    ]
    for skill in Skill.objects.exclude(name__in=DEFAULT_SKILLS):
        used = any(
            rel.related_model._default_manager.filter(**{rel.field.name: skill}).exists()
            for rel in relations
        )
        if not used:
            skill.delete()


class ProfileForm(forms.ModelForm):
    jurusan = forms.ChoiceField(choices=[(j, j) for j in JURUSAN], label="Major")
    angkatan = forms.TypedChoiceField(
        choices=[(y, y) for y in range(2023, 2027)], coerce=int, label="Class of"
    )
    looking_for = forms.MultipleChoiceField(
        choices=[(x, x) for x in LOOKING_FOR],
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Looking for",
    )
    # Skill baru yang ditambahkan lewat tombol ADD SKILL (bukan field model).
    skill_baru = NewSkillsField(required=False)
    # Dicentang oleh tombol REMOVE PHOTO.
    hapus_foto = forms.BooleanField(required=False)

    class Meta:
        model = Profile
        fields = [
            "nama_lengkap", "handle", "angkatan", "jurusan", "bio", "foto",
            "skills", "looking_for", "status", "jam_per_minggu",
            "github", "linkedin", "portfolio",
        ]
        labels = {
            "nama_lengkap": "Display name", "handle": "Social Media", "bio": "About you",
            "status": "Status", "jam_per_minggu": "Hours per week",
            "github": "GitHub", "linkedin": "LinkedIn", "portfolio": "Portfolio",
        }
        widgets = {
            "nama_lengkap": forms.TextInput(attrs={"maxlength": 24}),
            "handle": forms.TextInput(attrs={"maxlength": 16, "placeholder": "username"}),
            "bio": forms.Textarea(attrs={"maxlength": 160, "rows": 4}),
            "skills": forms.CheckboxSelectMultiple,
            "github": forms.URLInput(attrs={"placeholder": "https://github.com/..."}),
            "linkedin": forms.URLInput(attrs={"placeholder": "https://linkedin.com/in/..."}),
            "portfolio": forms.URLInput(attrs={"placeholder": "https://..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        saved = self.instance.pk is not None

        # Chip skill = skill bawaan + skill yang sudah dimiliki profil ini.
        own_ids = list(self.instance.skills.values_list("pk", flat=True)) if saved else []
        self.fields["skills"].queryset = Skill.objects.filter(
            Q(name__in=DEFAULT_SKILLS) | Q(pk__in=own_ids)
        )

        # Angkatan lama di luar 2023-2026 tetap jadi pilihan supaya tidak berubah diam-diam.
        years = list(range(2023, 2027))
        if saved and self.instance.angkatan and self.instance.angkatan not in years:
            years.insert(0, self.instance.angkatan)
        self.fields["angkatan"].choices = [(y, y) for y in years]

        # Untuk menghapus foto lama saat diganti.
        self._old_foto = self.instance.foto.name if saved and self.instance.foto else None

    def clean_handle(self):
        value = (self.cleaned_data.get("handle") or "").strip().lstrip("@")
        if value and not HANDLE_RE.match(value):
            raise forms.ValidationError("Use only letters, numbers, dots and underscores.")
        return value

    def clean_foto(self):
        foto = self.cleaned_data.get("foto")
        # Hanya cek file yang baru diunggah (foto lama tidak perlu dibuka dari disk).
        if isinstance(foto, UploadedFile) and foto.size > MAX_PHOTO_BYTES:
            raise forms.ValidationError("Photo must be 2 MB or smaller.")
        return foto

    def clean(self):
        data = super().clean()
        chosen = {s.name.lower() for s in (data.get("skills") or [])}
        new = [n for n in (data.get("skill_baru") or []) if n.lower() not in chosen]
        if len(chosen) + len(new) > MAX_SKILLS:
            self.add_error("skills", f"Pick at most {MAX_SKILLS} skills.")
        return data

    def apply_photo_removal(self, profile):
        """Dipanggil sebelum profile.save(): hapus foto lama kalau dihapus atau diganti."""
        new_upload = self.files.get("foto")
        if self.cleaned_data.get("hapus_foto") and not new_upload and profile.foto:
            profile.foto.delete(save=False)
        elif new_upload and self._old_foto:
            default_storage.delete(self._old_foto)

    def add_new_skills(self, profile):
        """Dipanggil setelah profil + m2m tersimpan: tambahkan skill yang diketik."""
        for name in self.cleaned_data.get("skill_baru", []):
            skill = Skill.objects.filter(name__iexact=name).first() or Skill.objects.create(name=name)
            profile.skills.add(skill)


class AchievementForm(forms.ModelForm):
    class Meta:
        model = Achievement
        fields = ["nama_lomba", "peringkat", "tahun", "tim", "bukti_link"]
        labels = {
            "nama_lomba": "Contest name", "peringkat": "Result", "tahun": "Year",
            "tim": "Team name (empty = solo)", "bukti_link": "Proof link (optional)",
        }
        widgets = {
            "nama_lomba": forms.TextInput(attrs={"maxlength": 100}),
            "tahun": forms.NumberInput(attrs={"min": 2000, "max": 2100}),
            "tim": forms.TextInput(attrs={"maxlength": 60}),
        }
