from django import forms

from .models import Profile, Achievement

JURUSAN = ["Information Systems", "Computer Science", "Artificial Intelligence", "Computer Science KKI"]
LOOKING_FOR = ["Hackathon", "UI/UX", "Business Case", "Data Science"]


class ProfileForm(forms.ModelForm):
    jurusan = forms.ChoiceField(choices=[(j, j) for j in JURUSAN], label="Major")
    angkatan = forms.TypedChoiceField(
        choices=[(y, y) for y in range(2026, 2030)], coerce=int, label="Class of"
    )
    looking_for = forms.MultipleChoiceField(
        choices=[(x, x) for x in LOOKING_FOR],
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Looking for",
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