from django import forms

from .models import Profile


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["nama_lengkap", "fakultas", "jurusan", "angkatan", "bio", "foto", "skills"]
        widgets = {"skills": forms.CheckboxSelectMultiple}
