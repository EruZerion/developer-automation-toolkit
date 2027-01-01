# Catatan: Generator README (`devkit readme`)

## Penjelasan

`devkit/readme_gen.py` mengubah spesifikasi `project.json` yang kecil menjadi README
Markdown. Modul ini hanya memakai standard library (`json`, `pathlib`) dan terdiri dari
tiga fungsi utama:

| Fungsi | Tugas | Perilaku penting |
|---|---|---|
| `load_spec(path)` | Membaca dan memvalidasi spec | Melempar `SpecError` bila file tidak ada, JSON rusak, bukan objek, atau `name` kosong |
| `render_readme(spec)` | Menyusun teks Markdown | Melempar `SpecError` bila `name` kosong; key tak dikenal diabaikan |
| `generate_readme(spec_path, output_path)` | Menulis hasil ke disk | Default `README.md` di folder yang sama dengan spec; membuat parent directory; UTF-8 dengan newline `\n` |

CLI-nya ada di `devkit/cli.py` (`cmd_readme`) dan dipanggil dengan
`python -m devkit readme <spec> [-o OUTPUT | --stdout]`.

## Field yang didukung

| Key | Tipe | Render menjadi |
|---|---|---|
| `name` | string | Heading `# <name>` (**wajib**) |
| `description` | string | Paragraf setelah judul |
| `features` | list/string | `## Features` + bullet |
| `requirements` | list/string | `## Requirements` + bullet |
| `install` | string/list | `## Installation`; blok `bash` bila multiline, list, atau diawali `git `, `pip `, `npm `, `python `, `$ `; selain itu paragraf |
| `commands` | list | `## Usage` + `### <name>`, deskripsi, dan contoh `bash` |
| `usage` | list | Blok `bash`; heading `## Usage` hanya ditambahkan bila `commands` kosong |
| `structure` | list | `## Project structure` dalam blok kode polos |
| `testing` | string | `## Testing` dalam blok `bash` |
| `roadmap` | list/string | `## Roadmap` + bullet |
| `contributing` | string | `## Contributing` + paragraf |
| `license` | string | `## License`; default `MIT` bila kosong/tidak ada |
| `author` | string | Ditambahkan ke baris lisensi: `Copyright (c) <author>.` |

List boleh berisi nilai tunggal (string), bukan hanya array: `_as_list()` membungkus nilai
non-list dan membuang entri `None` atau string kosong. Setiap item pada `commands` boleh
berupa objek `{name, description, example}` atau string perintah biasa.

## Contoh Nyata

Menjalankan generator pada spec contoh repo ini:

```bash
python -m devkit readme ./examples/project.json --stdout
```

Kutipan output (bagian awal):

````markdown
# devkit

Offline developer workflow automation toolkit written in Python (stdlib only).

## Features

- Organize a folder by file extension with a safe dry-run default
- Scaffold new projects from built-in templates
...

## Installation

```bash
git clone https://github.com/EruZerion/developer-automation-toolkit.git
cd developer-automation-toolkit
```

## Usage

### organize

Sort files into category folders (dry-run by default).

```bash
python -m devkit organize ./downloads --apply
```
````

Perhatikan `install` di `examples/project.json` berisi dua baris perintah, sehingga
dirender sebagai blok `bash`, bukan paragraf.

## Kesalahan yang Sering Muncul

| Pesan `SpecError` | Penyebab |
|---|---|
| `spec not found: <path>` | Path spec salah |
| `invalid JSON in <path>: ...` | JSON tidak valid (koma berlebih, kutip salah) |
| `<path>: project spec must be a JSON object` | Root JSON berupa array/string |
| `missing required field 'name'` | `name` tidak ada atau kosong |
| `spec has no 'name'` | `render_readme()` dipanggil langsung dengan dict tanpa `name` |

CLI menangkap `SpecError`, mencetak `error: ...` ke stderr, dan mengembalikan exit code 1.

## Checklist

- [ ] `name` terisi dan deskriptif sebelum menjalankan generator.
- [ ] `install` ditulis sebagai perintah nyata (multiline) agar keluar sebagai blok `bash`.
- [ ] Contoh di setiap `commands[].example` sudah diuji, bukan karangan.
- [ ] Cek hasil dengan `--stdout` sebelum menulis file: `python -m devkit readme ./project.json --stdout`.
- [ ] Setelah menulis, baca ulang README dan pastikan tidak menimpa README manual yang sudah ada.
- [ ] Key di luar daftar di atas diabaikan; jangan berharap field tersebut muncul.
