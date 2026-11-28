# Partner Lomba

Web cari partner lomba untuk civitas UI. Login SSO UI -> isi profil -> pilih lomba -> swipe / cari tim -> chat.

## Alur user
1. Buka `/` (belum login): landing page + tombol **Login dengan SSO UI**.
2. Setelah login:
   - belum punya profil -> diarahkan ke form profil (dipaksa oleh `ProfileRequiredMiddleware`)
   - sudah punya profil -> langsung ke **Home**
3. Di Home user pilih "mau cari tim buat lomba apa?" (disimpan di session, jadi `active_competition`).
   Discover dan Tim otomatis ke-filter sesuai pilihan itu (kosong = semua lomba).

## Navbar (6 tab)
Home | Discover | Tim | Chat | Notifikasi (ada badge) | Profil

## Setup
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
**Penting (cuma sekali):** migration belum ada di repo ini. Satu orang jalanin `makemigrations`,
commit semua folder `*/migrations/`, baru yang lain `git pull`. Jangan semua orang bikin migration awal sendiri-sendiri.

Data awal: login ke `/admin/`, tambah beberapa `Skill` dan `Competition` (centang `is_approved`).

## Pembagian app (1 fitur = 1 folder = 1 owner)
| App | Isi | Owner |
|---|---|---|
| `accounts` | SSO UI, User, Profile, Skill, portofolio & prestasi | |
| `competitions` | model Lomba, pilihan lomba aktif (session) | |
| `matching` | PartnerSearch, swipe, match (Discover) | |
| `teams` | team list, slot 3/4, join request & approval | |
| `chat` | DM + group chat | |
| `notifications` | model Notification, helper `notify()`, halaman notif | |
| `core` | landing, Home, base layout | |

## Kontrak antar app
- Notifikasi: dari app mana pun panggil `notifications.services.notify(recipient, type, message, url)`.
- Skill tag: `accounts.Skill`, dipakai Profile, PartnerSearch, dan Team.
- Lomba: `competitions.Competition`. Di template tersedia `active_competition`; di view ambil dari
  `request.session.get("active_competition_id")`.
- Referensi model app lain pakai string: `ForeignKey("accounts.Skill")` / `settings.AUTH_USER_MODEL`.

## Aturan biar gak bentrok
1. Cuma edit folder app milik sendiri.
2. File bersama (`config/settings.py`, `config/urls.py`, `templates/base.html`) -> kabarin di grup / PR kecil.
3. Perubahan model yang dipakai app lain (mis. `Skill`, `Competition`) -> kabarin dulu.
4. Migration bentrok: hapus migration milik sendiri yang belum di-merge, `git pull`, lalu `makemigrations` ulang.
5. Branch per fitur: `feat/<app>-<deskripsi>`, merge lewat PR. Jangan push ke `main`.
6. Template pakai namespace folder: `templates/<app>/...`.
