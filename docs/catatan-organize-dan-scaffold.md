# Catatan `organize` dan `scaffold`

Dua subcommand ini mengurus file di disk, jadi keduanya dirancang dengan model
keamanan yang eksplisit: **dry-run dulu**, dan tidak ada file yang ditimpa tanpa
izin. Catatan ini merangkum perilaku yang benar-benar ada di
`devkit/organizer.py` dan `devkit/scaffold.py`.

## Ringkasan

| Subcommand | Modul | Menyentuh disk secara default? | Aksi utama |
|---|---|---|---|
| `organize` | `devkit/organizer.py` | Tidak (dry-run) | Memindahkan file ke folder kategori berdasarkan ekstensi |
| `scaffold` | `devkit/scaffold.py` | Ya (membuat file baru) | Membuat kerangka proyek dari template bawaan |

## `organize`

### Opsi CLI

| Opsi | Default | Efek |
|---|---|---|
| `directory` (posisional) | - | Direktori yang file-file langsungnya akan dirapikan |
| `--apply` | mati | Benar-benar memindahkan file; tanpa ini hanya mencetak rencana |
| `--force` | mati | Menimpa file tujuan yang sudah ada (pakai `os.replace`) |
| `--include-hidden` | mati | Ikut memproses file berawalan titik (`.env`, `.gitignore`, ...) |
| `--json` | mati | Mencetak `OrganizeReport.to_dict()` sebagai JSON |

### Kategori ekstensi

`CATEGORIES` memetakan nama folder ke kumpulan ekstensi. Ekstensi yang tidak
dikenal masuk ke folder `other`.

| Folder | Contoh ekstensi |
|---|---|
| `images` | `.png`, `.jpg`, `.svg`, `.webp` |
| `documents` | `.md`, `.pdf`, `.txt`, `.docx` |
| `spreadsheets` | `.csv`, `.xlsx`, `.ods` |
| `presentations` | `.pptx`, `.odp` |
| `audio` | `.mp3`, `.wav`, `.flac` |
| `video` | `.mp4`, `.mkv`, `.webm` |
| `archives` | `.zip`, `.tar`, `.gz`, `.7z` |
| `code` | `.py`, `.js`, `.ts`, `.go`, `.rs`, `.sql` |
| `data` | `.json`, `.yaml`, `.toml`, `.db`, `.sqlite` |
| `executables` | `.exe`, `.so`, `.jar`, `.deb` |
| `fonts` | `.ttf`, `.otf`, `.woff2` |
| `other` | semua ekstensi lain |

Pencocokan memakai `Path(path).suffix.lower()`, jadi `FOTO.PNG` tetap masuk
`images`.

### Aksi dalam rencana

Setiap `PlanItem` punya salah satu `action` berikut:

| `action` | Kapan | Apa yang terjadi saat `--apply` |
|---|---|---|
| `move` | File tujuan belum ada | `source.rename(destination)` |
| `overwrite` | Tujuan sudah ada **dan** `--force` | `os.replace(source, destination)` |
| `skip` | Tujuan sudah ada tanpa `--force` | Tidak ada perubahan; dilaporkan sebagai collision |

Yang **tidak pernah** dipindahkan: subdirektori, symlink, dan (kecuali
`--include-hidden`) file tersembunyi. Hanya file langsung di dalam
`directory` yang diproses - tidak rekursif.

### Contoh nyata

```text
$ python -m devkit organize ./messy
DRY RUN - no files were moved. Re-run with --apply to move files.
Move: arsip.zip -> messy/archives/arsip.zip
Move: catatan.md -> messy/documents/catatan.md
Move: data.csv -> messy/spreadsheets/data.csv
Move: foto.png -> messy/images/foto.png
Move: skrip.py -> messy/code/skrip.py
```

Setelah `--apply`, semua entri berubah menjadi `Moved: ...` dan file benar-benar
berada di folder kategorinya.

Lewat API Python:

```python
from devkit import organizer

laporan = organizer.organize("./messy", apply=False)
for item in laporan.planned:
    print(item.action, item.source.name, "->", item.destination)

# Setelah yakin, jalankan sungguhan:
# organizer.organize("./messy", apply=True, force=False)
```

## `scaffold`

### Template bawaan

`python -m devkit scaffold --list` mencetak:

| Template | Isi |
|---|---|
| `python-cli` | Paket Python layout `src/`, entry point argparse, suite `unittest` |
| `node-cli` | Paket ESM Node.js dengan `bin`, tes `node:test` |
| `docs-only` | Repo dokumentasi dengan `docs/` dan `mkdocs.yml` |

### Nama proyek

Nama proyek diubah menjadi dua bentuk sebelum dipakai di template:

| Bentuk | Fungsi | Contoh input | Hasil |
|---|---|---|---|
| Module name | `_module_name()` | `Demo Tool` | `demo_tool` |
| Slug | `_slug()` | `Demo Tool` | `demo-tool` |

Karakter selain huruf/angka/garis bawah menjadi `_` pada module name, dan
selain huruf/angka menjadi `-` pada slug. Jika nama diawali angka, module name
diberi prefiks `app_` (mis. `123tool` -> `app_123tool`).

### Pengaman saat menulis

| Kondisi target | Tanpa `--force` | Dengan `--force` |
|---|---|---|
| Belum ada | Dibuat | Dibuat |
| Direktori kosong | Dibuat | Dibuat |
| Direktori tidak kosong | `ScaffoldError`: *target directory is not empty* | File ditulis / ditimpa |
| Ada tapi bukan direktori | `ScaffoldError`: *target exists and is not a directory* | Sama |

### Contoh nyata

```text
$ python -m devkit scaffold python-cli ./demo-tool --name "Demo Tool"
Created 6 file(s) in .../demo-tool:
  .gitignore
  README.md
  pyproject.toml
  src/demo_tool/__init__.py
  src/demo_tool/cli.py
  tests/test_cli.py

$ python -m devkit scaffold python-cli ./demo-tool --name "Demo Tool"
error: target directory is not empty: .../demo-tool (use --force to write anyway)
# exit code 1
```

Proyek hasil scaffold langsung bisa diuji:

```bash
cd demo-tool
python -m unittest discover -s tests -v   # 3 tests, OK
```

## Checklist kontributor

- [ ] `organize` tetap dry-run secara default; jangan mengubahnya menjadi
      `apply=True` diam-diam.
- [ ] Collision tanpa `--force` tetap dilaporkan sebagai `skip`, bukan diabaikan.
- [ ] Kategori baru ditambahkan ke `CATEGORIES` dan dicek di `tests/test_organizer.py`.
- [ ] Template baru didaftarkan di `TEMPLATE_NAMES`, `_TEMPLATE_DESCRIPTIONS`,
      dan `_TEMPLATES`.
- [ ] Template yang dihasilkan tetap dapat diuji dengan
      `python -m unittest discover -s tests -v`.
- [ ] `scaffold` tetap menolak direktori tidak kosong tanpa `--force`.
