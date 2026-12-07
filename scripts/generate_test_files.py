#!/usr/bin/env python3
"""
Skrip pembuat berkas PDF uji untuk pengujian KF-03 (TC-04: 4,9 MB dan TC-05: 5,1 MB).
Berkas dibuat secara lokal di folder test_files/ (masuk .gitignore, tidak di-commit ke repo).
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / 'test_files'


def build_dummy_pdf_bytes(target_size_bytes: int) -> bytes:
    header = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >> endobj\n"
    )
    footer = (
        b"\nxref\n0 4\n"
        b"0000000000 65535 f \n"
        b"0000000009 00000 n \n"
        b"0000000058 00000 n \n"
        b"0000000115 00000 n \n"
        b"trailer << /Size 4 /Root 1 0 R >>\n"
        b"startxref\n184\n%%EOF\n"
    )
    comment_prefix = b"% SIM-KLINIK TEST PAYLOAD "
    overhead = len(header) + len(comment_prefix) + len(footer)
    if target_size_bytes <= overhead:
        return (header + footer)[:target_size_bytes]
    pad_len = target_size_bytes - overhead
    return header + comment_prefix + (b"A" * pad_len) + footer


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    size_4_9_mb = int(4.9 * 1024 * 1024)  # 5,138,022 bytes (~4,90 MB)
    size_5_1_mb = int(5.1 * 1024 * 1024)  # 5,347,737 bytes (~5,10 MB)

    file_49 = OUT_DIR / 'rekam_medis_4_9mb.pdf'
    file_51 = OUT_DIR / 'rekam_medis_5_1mb.pdf'

    file_49.write_bytes(build_dummy_pdf_bytes(size_4_9_mb))
    file_51.write_bytes(build_dummy_pdf_bytes(size_5_1_mb))

    print(f"Dibuat: {file_49} ({file_49.stat().st_size} bytes / {file_49.stat().st_size / (1024*1024):.2f} MB)")
    print(f"Dibuat: {file_51} ({file_51.stat().st_size} bytes / {file_51.stat().st_size / (1024*1024):.2f} MB)")


if __name__ == '__main__':
    main()
