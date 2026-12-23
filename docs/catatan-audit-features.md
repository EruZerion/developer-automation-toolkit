# Panduan Audit Fitur Developer Automation Toolkit

## Apa itu Audit?
`audit` adalah subcommand yang mengeksekusi inspeksi otomatis terhadap repositori. Ia memeriksa:
- Keberadaan file wajib (README, LICENSE, .gitignore)
- Ukuran file yang terlalu besar
- Pola pencarian credential (API key, private key, dll)

## Fitur Audit
| Fitur | Deskripsi |
|---|---|
| **Missing Files** | Menemukan file yang tidak ada di repositori (misal: README, CONTRIBUTING) |
| **Large Files** | Menandai file > 1 MB (bisa disesuaikan) |
| **Secret Scan** | Mengidentifikasi pola API key, private key, dll dengan severity level |
| **Machine‑Readable** | Semua hasil dapat diekspor sebagai JSON (`--json`) untuk CI/CD |

## Contoh Output (JSON)
```json
{
  "missing_files": ["README.md", "LICENSE"],
  "large_files": ["data/big.csv (2.5 MB)"],
  "secrets": [
    {
      "severity": "high",
      "pattern": "aws_secret_access_key",
      "line": 12,
      "value": "AKIA..."
    }
  ]
}
```
