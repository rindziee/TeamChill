# TODO(teams):
#   Team(nama, competition -> "competitions.Competition", deskripsi, max_members, leader, skills_wanted -> "accounts.Skill")
#       tampil "3/4" dari members.count() / max_members; open kalau masih ada slot
#   TeamMember(team, user, role)
#   JoinRequest(team, user, pesan, status: pending/accepted/rejected)
#       -> notify() ke leader saat dibuat, notify() ke pemohon saat diterima/ditolak
