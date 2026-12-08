# Partner Lomba (TeamChill)

## 1. Deskripsi

**Partner Lomba (TeamChill)** adalah aplikasi web untuk membantu civitas Universitas Indonesia mencari partner dan tim
untuk mengikuti lomba. Pengguna masuk dengan akun SSO UI, mengisi profil (skill, minat, jam yang tersedia), memilih
lomba yang ingin diikuti, lalu mencari partner lewat swipe atau mencari tim, dan berkomunikasi lewat chat.

Dibuat dengan **Python** dan **Django**.

### Fitur utama
- **Login SSO UI** dan pembuatan akun otomatis saat login pertama.
- **Profil**: foto, nama, social media, angkatan, jurusan, bio, skill (pilih atau tambah sendiri), minat lomba,
  tautan GitHub / LinkedIn / portofolio, dan riwayat lomba. Halaman edit punya *live preview*.
- **Home**: pilih "mau cari tim buat lomba apa?".
- **Discover**: swipe dan match partner.
- **Tim**: daftar tim, slot anggota, permintaan bergabung dan persetujuan.
- **Chat**: pesan pribadi dan grup.
- **Notifikasi**: daftar per kategori (match, tim, chat, sistem), tandai dibaca, hapus, badge di navbar, dan
  pengaturan alert per pengguna.

### Alur pengguna
1. Buka `/` (belum login): landing page dan tombol **Login dengan SSO UI**.
2. Setelah login:
   - belum punya profil -> diarahkan ke form profil (dipaksa oleh `ProfileRequiredMiddleware`)
   - sudah punya profil -> langsung ke **Home**
3. Di Home, pengguna memilih lomba yang ingin diikuti (disimpan di session sebagai `active_competition`).
   Discover dan Tim otomatis difilter sesuai pilihan itu (kosong = semua lomba).

### Navbar (6 tab)
Home | Discover | Tim | Chat | Notifikasi (ada badge) | Profil

## 2. Dependensi

Python **3.10 atau lebih baru**. Semua paket tercatat di `requirements.txt`:

| Paket | Fungsi |
|---|---|
| `Django` (>=5.1, <5.3) | framework web |
| `Pillow` (>=10.0) | memproses foto profil |
| `requests` (>=2.31) | memvalidasi tiket SSO UI |
| `python-dotenv` (>=1.0) | membaca konfigurasi dari file `.env` |

## 3. Instalasi

```bash
git clone https://github.com/rindziee/TeamChill.git
cd TeamChill
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Isi `.env` sesuai kebutuhan. Daftar variabel yang tersedia ada di `.env.example` (antara lain `SSO_SERVER_URL`).
File `.env` tidak ikut di-commit.

Siapkan database:

```bash
python manage.py migrate
python manage.py createsuperuser
```

> **Migration:** folder `*/migrations/` ikut di-commit. Setelah setiap `git pull`, jalankan `python manage.py migrate`.
> Hanya satu orang yang membuat migration awal (`makemigrations`), lalu commit, dan anggota lain `git pull`.
> Jangan semua orang membuat migration awal sendiri-sendiri.

**Data awal:** login ke `/admin/`, tambahkan beberapa `Skill` dan `Competition` (centang `is_approved`).

## 4. Cara menjalankan

```bash
python manage.py runserver
```

Buka `http://127.0.0.1:8000`.

Menjalankan tes otomatis:

```bash
python manage.py test
```

## 5. Struktur folder

```text
TeamChill/
├── manage.py
├── requirements.txt          # daftar dependensi
├── README.md
├── .env.example              # contoh konfigurasi (salin jadi .env)
├── .gitignore
├── config/                   # settings.py, urls.py, wsgi.py
├── accounts/                 # SSO, User, Profile, Skill, portofolio & prestasi
├── competitions/             # model Lomba, pilihan lomba aktif
├── matching/                 # PartnerSearch, swipe, match (Discover)
├── teams/                    # tim, slot, join request & approval
├── chat/                     # DM dan group chat
├── notifications/            # model Notification, notify(), halaman notifikasi
├── core/                     # landing page dan Home
├── templates/                # base.html dan partials (navbar, footer)
└── static/                   # CSS bersama (navbar.css, profile.css)
```

Template tiap app berada di `<app>/templates/<app>/...`.

## 6. Pembagian app (1 fitur = 1 folder = 1 owner)

| App | Isi | Owner |
|---|---|---|
| `accounts` | SSO UI, User, Profile, Skill, portofolio & prestasi | (isi nama) |
| `competitions` | model Lomba, pilihan lomba aktif (session) | (isi nama) |
| `matching` | PartnerSearch, swipe, match (Discover) | (isi nama) |
| `teams` | team list, slot 3/4, join request & approval | (isi nama) |
| `chat` | DM + group chat | (isi nama) |
| `notifications` | model Notification, helper `notify()`, halaman notif | (isi nama) |
| `core` | landing, Home, base layout | (isi nama) |

## 7. Kontrak antar app

- Notifikasi: dari app mana pun panggil `notifications.services.notify(recipient, type, message, url)`.
  `url` harus berupa alamat di situs ini (alamat luar diabaikan saat notifikasi dibuka).
- Skill tag: `accounts.Skill`, dipakai Profile, PartnerSearch, dan Team.
- Lomba: `competitions.Competition`. Di template tersedia `active_competition`; di view ambil dari
  `request.session.get("active_competition_id")`.
- Referensi model app lain pakai string: `ForeignKey("accounts.Skill")` / `settings.AUTH_USER_MODEL`.

## 8. Aturan kerja tim

1. Cuma edit folder app milik sendiri.
2. File bersama (`config/settings.py`, `config/urls.py`, `templates/base.html`) -> kabarin di grup atau lewat PR kecil.
3. Perubahan model yang dipakai app lain (mis. `Skill`, `Competition`) -> kabarin dulu.
4. Migration bentrok: hapus migration milik sendiri yang belum di-merge, `git pull`, lalu `makemigrations` ulang.
5. Branch per fitur: `feat/<app>-<deskripsi>`, merge lewat PR. Jangan push ke `main`.
6. Template pakai namespace folder: `templates/<app>/...`.

### Konvensi kode (keterbacaan)
- Ikuti PEP 8 untuk Python: nama fungsi dan variabel `snake_case`, nama class `PascalCase`.
- Beri komentar singkat untuk logika yang tidak langsung terbaca. Jangan biarkan kode yang tidak terpakai.
- Satu file = satu tanggung jawab (model di `models.py`, validasi di `forms.py`, alur di `views.py`).
- Tulis tes untuk logika penting (`tests.py` di tiap app).

### Riwayat commit
Setiap anggota meng-commit pekerjaannya sendiri dengan nama dan email Git masing-masing:

```bash
git config user.name "pangeranwr"
git config user.email "pangeran.hanung@ui.ac.id"
git config user.name "rindziee"
git config user.email "rindiviadz@gmail.com"
git config user.name "letitiayedidyah-ui"
git config user.email "letitia.yedidyah@ui.ac.id"
```

Pesan commit singkat dan jelas, misalnya `Profile: tambah tombol Remove Photo`. Lihat kontribusi tiap anggota dengan:

```bash
git shortlog -sn
```

## 9. Anggota tim
|             Nama             |    NPM     |             Bagian yang dikerjakan             |
| Pangeran Hanung Wiratama     | 2606748811 | Profile, Edit Profile, Logout, Notification    |
| Rindivia Derilla Zihan       | 2606748944 | Landing Page, Home, Chat, SSO UI Login Feature |
| Letitia Yedidyah Tangkilisan | 2606887992 | Create Team, Team List, Match                  |