# Panduan Backup dan Restore Aman

## Ringkasan

`python -m devkit backup` mengemas sebuah direktori menjadi arsip zip beserta
`manifest.json`. `python -m devkit restore` mengekstraknya kembali, tetapi
arsip diperlakukan sebagai **input yang tidak dipercaya**: setiap entri
divalidasi dan isinya diverifikasi terhadap checksum sebelum ditulis ke disk.

Implementasi berada di `devkit/backup.py`.

## Format `manifest.json`

| Field | Tipe | Keterangan |
|---|---|---|
| `format` | string | Selalu `"devkit-backup"`. Arsip lain ditolak saat dibaca. |
| `version` | integer | Versi format manifest (saat ini `1`). |
| `created_utc` | string | Waktu pembuatan, format `YYYY-MM-DDTHH:MM:SSZ` (UTC). |
| `source` | string | Nama direktori yang dibackup. |
| `file_count` | integer | Jumlah file yang masuk arsip. |
| `total_bytes` | integer | Total ukuran file sebelum kompresi. |
| `files` | array | Daftar objek `{ "path", "size", "sha256" }` per file. |
| `skipped` | array | Path symlink yang dilewati saat pembuatan backup. |

`read_manifest()` menolak arsip yang tidak punya `manifest.json`, bukan zip
yang valid, atau manifest dengan `format` yang tidak dikenal.

## Yang dilakukan saat backup

- Hanya **file biasa** yang dimasukkan; symlink dicatat di `skipped` dan tidak
  diarsipkan.
- Arsip output sendiri dikecualikan, jadi backup tidak merekam dirinya sendiri.
- Setiap file dibaca sekali, lalu `size` dan `sha256` dihitung dari isi yang
  sama yang ditulis ke arsip.

Contoh nyata:

```text
$ python -m devkit backup ./src -o ./backups/src.zip --json
{
  "archive": "backups/src.zip",
  "file_count": 2,
  "total_bytes": 12,
  "skipped": ["link.txt"]
}
```

## Validasi saat restore

Sebelum file ditulis, `restore_backup()` memeriksa setiap entri:

| Kondisi entri | Alasan penolakan (`rejected[].reason`) |
|---|---|
| Nama kosong | `empty entry name` |
| Berakhir dengan `/` | `directory entry` |
| Diawali `/` atau `C:\` | `absolute path` |
| Mengandung `..` | `path traversal` |
| Mengandung `:` pada salah satu bagian | `drive or stream separator in name` |
| Entri symlink | `symbolic link entries are not restored` |
| Hasil resolve keluar dari tujuan | `escapes destination directory` |
| Tujuan sudah berupa direktori | `destination is a directory` |

Selain penolakan di atas:

- File yang **sudah ada** di tujuan dilewati (`skipped`) kecuali dipanggil
  dengan `--force`.
- File yang checksum-nya tidak cocok dengan manifest dicatat sebagai
  `corrupted` dan **tidak ditulis**.
- Dengan parameter `strict=True`, adanya entri yang ditolak melempar
  `UnsafeArchiveError`.

## Contoh penggunaan

```bash
# Buat backup dengan manifest SHA-256
python -m devkit backup ./src -o ./backups/src-2026-01-01.zip

# Restore ke direktori baru
python -m devkit restore ./backups/src-2026-01-01.zip ./restored

# Restore menimpa file yang sudah ada
python -m devkit restore ./backups/src-2026-01-01.zip ./restored --force
```

Lewat API Python:

```python
from devkit import backup

hasil = backup.create_backup("./src", "./backups/src.zip")
print(hasil["file_count"], "file dibackup")

laporan = backup.restore_backup("./backups/src.zip", "./restored")
print("dipulihkan:", laporan["restored"])
print("ditolak   :", laporan["rejected"])
print("korup     :", laporan["corrupted"])
```

## Checklist kontributor

- [ ] Perubahan format manifest menaikkan `MANIFEST_VERSION` dan tetap
      kompatibel-mundur saat membaca.
- [ ] Setiap entri baru divalidasi lewat `_safe_member_path()` **sebelum**
      menyentuh disk.
- [ ] Checksum tetap dicek sebelum `write_bytes()`.
- [ ] Ada test di `tests/test_backup.py` untuk kasus traversal, symlink, dan
      checksum yang tidak cocok.
- [ ] Tidak ada path absolut atau `..` yang lolos ke `destination`.
