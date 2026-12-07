from django import forms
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
    # Kolom untuk mengetik skill baru (dipisah koma). Bukan field model.
    skill_baru = forms.CharField(
        required=False,
        max_length=200,
        label="Add your own skills",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Golang, Copywriting"}),
    )

    class Meta:
        model = Profile
        fields = [
            "nama_lengkap", "handle", "angkatan", "jurusan", "bio", "foto",
            "skills", "looking_for", "status", "jam_per_minggu",
            "github", "linkedin", "portfolio",
        ]
        labels = {
            "nama_lengkap": "Display name", "handle": "Handle", "bio": "About you",
            "status": "Status", "jam_per_minggu": "Hours per week",
            "github": "GitHub", "linkedin": "LinkedIn", "portfolio": "Portfolio",
        }
        widgets = {
            "nama_lengkap": forms.TextInput(attrs={"maxlength": 24}),
            "handle": forms.TextInput(attrs={"maxlength": 16}),
            "bio": forms.Textarea(attrs={"maxlength": 160, "rows": 4}),
            "skills": forms.CheckboxSelectMultiple,
            "github": forms.URLInput(attrs={"placeholder": "https://github.com/..."}),
            "linkedin": forms.URLInput(attrs={"placeholder": "https://linkedin.com/in/..."}),
            "portfolio": forms.URLInput(attrs={"placeholder": "https://..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Chip skill = skill bawaan + skill yang sudah dimiliki profil ini.
        own_ids = list(self.instance.skills.values_list("pk", flat=True)) if self.instance.pk else []
        self.fields["skills"].queryset = Skill.objects.filter(
            Q(name__in=DEFAULT_SKILLS) | Q(pk__in=own_ids)
        )

    def clean_skill_baru(self):
        names = []
        for part in self.cleaned_data.get("skill_baru", "").split(","):
            name = " ".join(part.split())  # rapikan spasi
            if not name:
                continue
            if len(name) > 50:
                raise forms.ValidationError("Nama skill maksimal 50 karakter.")
            if name.lower() not in [n.lower() for n in names]:
                names.append(name)
        if len(names) > 10:
            raise forms.ValidationError("Maksimal 10 skill baru sekaligus.")
        return names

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
            "nama_lomba": "Nama lomba", "peringkat": "Hasil", "tahun": "Tahun",
            "tim": "Nama tim (kosong = solo)", "bukti_link": "Link bukti (opsional)",
        }
        widgets = {
            "nama_lomba": forms.TextInput(attrs={"maxlength": 100}),
            "tahun": forms.NumberInput(attrs={"min": 2000, "max": 2100}),
            "tim": forms.TextInput(attrs={"maxlength": 60}),
        }
