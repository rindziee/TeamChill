from django import forms

from competitions.models import Competition

from .models import Team


class TeamForm(forms.ModelForm):
    class Meta:
        model = Team
        fields = ["nama", "competition", "deskripsi", "max_members", "skills_wanted"]
        labels = {
            "nama": "Nama tim",
            "competition": "Lomba",
            "deskripsi": "Deskripsi singkat",
            "max_members": "Maks anggota",
            "skills_wanted": "Butuh skill",
        }
        widgets = {
            "nama": forms.TextInput(attrs={"maxlength": 120}),
            "deskripsi": forms.Textarea(attrs={"rows": 3, "maxlength": 300}),
            "max_members": forms.NumberInput(attrs={"min": 2, "max": 6}),
            "skills_wanted": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["competition"].queryset = Competition.objects.approved()
        self.fields["competition"].empty_label = "Pilih lomba"

    def clean(self):
        cleaned = super().clean()
        competition = cleaned.get("competition")
        max_members = cleaned.get("max_members")
        if competition is not None and max_members and max_members > competition.max_team_size:
            self.add_error(
                "max_members",
                f"Maksimal anggota untuk lomba ini {competition.max_team_size}.",
            )
        return cleaned
