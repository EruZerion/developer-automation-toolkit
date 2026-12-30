# Catatan Subcommand `envcheck`

## Ringkasan

`envcheck` memeriksa toolchain lokal (Python, Node, Git, dan command tambahan)
lalu mencetak laporan terstruktur sebagai teks atau JSON. Implementasinya ada di
`devkit/envcheck.py`, sedangkan parsing argumennya di `devkit/cli.py`
(`cmd_envcheck`).

Perintah ini **tidak mengubah apa pun** di sistem: hanya membaca `PATH`,
menjalankan `<command> --version`, dan membandingkan versi.

```bash
python -m devkit envcheck
python -m devkit envcheck --require docker --min-python 3.10
python -m devkit envcheck --json
```

## Opsi CLI

| Opsi | Default | Arti |
| --- | --- | --- |
| `--require COMMAND` | `[]` | Command yang **wajib** ada. Bisa diulang. |
| `--min-python VERSION` | `3.10` | Versi Python minimum, misalnya `3.10` atau `3.11.2`. |
| `--json` | mati | Cetak laporan sebagai JSON, bukan teks. |

`node` dan `git` selalu diperiksa, tetapi bersifat **opsional**. Nama yang sudah
diperiksa (termasuk `python`, `node`, `git`) dilewati bila diminta lagi lewat
`--require`, jadi tidak ada baris ganda di laporan.

## Struktur satu pemeriksaan (`CheckResult`)

Setiap pemeriksaan adalah dataclass dengan field berikut:

| Field | Tipe | Keterangan |
| --- | --- | --- |
| `name` | `str` | Nama atau path command, misalnya `python`, `node`, `docker`. |
| `required` | `bool` | `true` untuk Python dan setiap `--require`. |
| `found` | `bool` | Apakah command ditemukan di `PATH`. |
| `path` | `str \| null` | Lokasi executable hasil `shutil.which`. |
| `version` | `str \| null` | Versi pertama yang cocok dengan pola `\d+\.\d+(\.\d+)?`. |
| `ok` | `bool` | `true` bila command berhasil dijalankan dengan exit code `0` (Python: versi mencukupi). |
| `detail` | `str` | Baris pertama keluaran command, atau pesan kesalahan. |

## Format teks

```
Environment check
=================
[OK     ] python       3.13.5         (required)
[OK     ] node         22.23.5        (optional)
[OK     ] git          2.47.3         (optional)

3/3 checks passed; overall: PASS
```

Label status yang dipakai `format_report`:

| Label | Kondisi |
| --- | --- |
| `OK` | `ok` bernilai `true`. |
| `MISSING` | Command tidak ditemukan (`found == false`). |
| `FAIL` | Ditemukan tetapi gagal dijalankan atau versi Python terlalu rendah. |

Baris `detail` hanya dicetak untuk pemeriksaan yang tidak `OK`.

## Format JSON

Contoh keluaran nyata `python -m devkit envcheck --require docker --json`
(dipotong):

```json
{
  "checks": [
    {
      "name": "python",
      "required": true,
      "found": true,
      "path": "/usr/bin/python3",
      "version": "3.13.5",
      "ok": true,
      "detail": "Python 3.13.5"
    }
  ],
  "summary": { "total": 4, "ok": 4, "failed": 0 },
  "ok": true,
  "required_failures": []
}
```

Kunci level atas:

| Kunci | Arti |
| --- | --- |
| `checks` | Daftar `CheckResult` yang sudah di-serialize. |
| `summary` | Jumlah `total`, `ok`, dan `failed`. |
| `ok` | `true` bila tidak ada pemeriksaan wajib yang gagal. |
| `required_failures` | Nama-nama command wajib yang gagal. |

## Perbandingan versi

`parse_version` mengambil tuple angka pertama dari teks (misalnya
`Docker version 29.8.2, build ...` menjadi `(29, 8, 2)`), lalu
`version_at_least` membandingkan tuple dengan padding nol, sehingga
`3.13` dianggap sama dengan `3.13.0` dan tetap lebih besar dari `3.10`.

## Exit code

| Kode | Arti |
| --- | --- |
| `0` | Semua pemeriksaan wajib lulus (`report["ok"] == true`). |
| `1` | Ada pemeriksaan wajib yang gagal. |
| `2` | Nilai `--min-python` tidak valid. |

## Checklist kontributor

- [ ] Menambah command opsional lewat parameter `optional_commands`, bukan di-hardcode di `cmd_envcheck`.
- [ ] Menjaga `--require` tetap bisa diulang dan tidak menghasilkan pemeriksaan ganda.
- [ ] Memastikan laporan tetap JSON-serializable (`CheckResult.to_dict()`).
- [ ] Menambah test di `tests/test_envcheck.py` untuk perilaku baru.
- [ ] Menjalankan `python -m unittest discover -s tests -v` sebelum membuka PR.
