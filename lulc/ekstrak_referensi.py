"""
ekstrak_referensi.py — Tahap 3: Ekstrak daftar referensi tiap artikel.

Membaca hasil_slr/hasil_gabungan.csv, mengambil daftar referensi tiap artikel
berdasarkan DOI dari OpenAlex (cadangan: Crossref), menyimpan cache di
hasil_slr/cache_referensi.sqlite agar aman diulang jika terputus, dan
menghasilkan hasil_slr/referensi_long.csv.

Kolom output:
  paper_id, paper_title, paper_year, ref_id, ref_doi, ref_title, ref_year
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

import requests

ROOT_DIR = Path(__file__).resolve().parent
IN_CSV = ROOT_DIR / "hasil_slr" / "hasil_gabungan.csv"
OUT_CSV = ROOT_DIR / "hasil_slr" / "referensi_long.csv"
CACHE_DB = ROOT_DIR / "hasil_slr" / "cache_referensi.sqlite"

KOLOM_OUTPUT = [
    "paper_id",
    "paper_title",
    "paper_year",
    "ref_id",
    "ref_doi",
    "ref_title",
    "ref_year",
]


def normalisasi_doi(doi: str) -> str:
    doi = (doi or "").strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix) :]
    return doi.strip()


def ringkas_openalex_id(oa_url: str) -> str:
    return (oa_url or "").replace("https://openalex.org/", "").strip()


def buka_cache(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS api_cache (
            cache_key TEXT PRIMARY KEY,
            payload   TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def cache_get(conn: sqlite3.Connection, key: str) -> dict | list | None:
    row = conn.execute(
        "SELECT payload FROM api_cache WHERE cache_key = ?", (key,)
    ).fetchone()
    if row:
        return json.loads(row[0])
    return None


def cache_put(conn: sqlite3.Connection, key: str, value: dict | list) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO api_cache (cache_key, payload) VALUES (?, ?)",
        (key, json.dumps(value, ensure_ascii=False)),
    )
    conn.commit()


def http_get_json(
    session: requests.Session,
    url: str,
    headers: dict,
    params: dict | None = None,
) -> tuple[int, dict | None]:
    for percobaan in range(1, 4):
        try:
            resp = session.get(url, headers=headers, params=params, timeout=30)
        except requests.RequestException:
            time.sleep(2 * percobaan)
            continue

        if resp.status_code == 200:
            return 200, resp.json()
        if resp.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 * percobaan)
            continue
        return resp.status_code, None
    return 0, None


def ambil_referensi_openalex(
    session: requests.Session,
    conn: sqlite3.Connection,
    headers: dict,
    doi: str,
) -> list[str]:
    """Ambil daftar OpenAlex ID referensi dari sebuah DOI."""
    key = f"oa_work|{doi}"
    cached = cache_get(conn, key)
    if cached is not None:
        return cached.get("referenced_works", [])

    url = f"https://api.openalex.org/works/https://doi.org/{doi}"
    status, data = http_get_json(
        session, url, headers=headers, params={"select": "id,referenced_works"}
    )
    refs = data.get("referenced_works", []) if (status == 200 and data) else []
    cache_put(conn, key, {"status": status, "referenced_works": refs})
    time.sleep(0.12)
    return refs


def lengkapi_metadata_openalex_batch(
    session: requests.Session,
    conn: sqlite3.Connection,
    headers: dict,
    oa_ids: list[str],
) -> dict[str, dict]:
    """Ambil judul, DOI, dan tahun untuk banyak OpenAlex ID sekaligus (batch 50)."""
    hasil: dict[str, dict] = {}
    belum_ada: list[str] = []

    for oid in oa_ids:
        short_id = ringkas_openalex_id(oid)
        if not short_id:
            continue
        cached = cache_get(conn, f"oa_meta|{short_id}")
        if cached is not None:
            hasil[short_id] = cached
        else:
            belum_ada.append(short_id)

    # Batch per 50 ID agar hemat request API
    ukuran_batch = 50
    total_batch = (len(belum_ada) + ukuran_batch - 1) // ukuran_batch
    for i in range(0, len(belum_ada), ukuran_batch):
        batch = belum_ada[i : i + ukuran_batch]
        nomor_batch = (i // ukuran_batch) + 1
        if nomor_batch % 10 == 1 or nomor_batch == total_batch:
            print(f"  Mengambil metadata referensi OpenAlex batch {nomor_batch}/{total_batch}...")

        filter_val = "|".join(batch)
        status, data = http_get_json(
            session,
            "https://api.openalex.org/works",
            headers=headers,
            params={
                "filter": f"openalex:{filter_val}",
                "per-page": ukuran_batch,
                "select": "id,doi,title,publication_year",
            },
        )
        ditemukan: set[str] = set()
        if status == 200 and data:
            for w in data.get("results", []) or []:
                sid = ringkas_openalex_id(w.get("id", ""))
                if not sid:
                    continue
                meta = {
                    "ref_id": sid,
                    "ref_doi": normalisasi_doi(w.get("doi") or ""),
                    "ref_title": (w.get("title") or "").strip(),
                    "ref_year": str(w.get("publication_year") or "").strip(),
                }
                cache_put(conn, f"oa_meta|{sid}", meta)
                hasil[sid] = meta
                ditemukan.add(sid)

        # Tandai ID yang tidak ditemukan agar tidak diulang terus
        for sid in batch:
            if sid not in ditemukan:
                kosong = {"ref_id": sid, "ref_doi": "", "ref_title": "", "ref_year": ""}
                cache_put(conn, f"oa_meta|{sid}", kosong)
                hasil[sid] = kosong

        time.sleep(0.15)

    return hasil


def ambil_referensi_crossref(
    session: requests.Session,
    conn: sqlite3.Connection,
    headers: dict,
    doi: str,
) -> list[dict]:
    """Cadangan: ambil daftar referensi dari Crossref API."""
    key = f"cr_work|{doi}"
    cached = cache_get(conn, key)
    if cached is not None:
        return cached

    url = f"https://api.crossref.org/works/{doi}"
    status, data = http_get_json(session, url, headers=headers)
    refs_out: list[dict] = []

    if status == 200 and data:
        raw_refs = ((data.get("message") or {}).get("reference")) or []
        for r in raw_refs:
            r_doi = normalisasi_doi(r.get("DOI") or "")
            r_title = (
                r.get("article-title")
                or r.get("volume-title")
                or r.get("series-title")
                or r.get("unstructured")
                or ""
            ).strip()
            r_year = str(r.get("year") or "").strip()

            if r_doi:
                r_id = f"doi:{r_doi}"
            elif r_title:
                digest = hashlib.md5(r_title.lower().encode("utf-8")).hexdigest()[:12]
                r_id = f"cr:{digest}"
            else:
                continue

            refs_out.append(
                {
                    "ref_id": r_id,
                    "ref_doi": r_doi,
                    "ref_title": r_title[:500],
                    "ref_year": r_year,
                }
            )

    cache_put(conn, key, refs_out)
    time.sleep(0.15)
    return refs_out


def main() -> None:
    if not IN_CSV.exists():
        raise FileNotFoundError(f"File input tidak ditemukan: {IN_CSV}")

    with IN_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        papers = list(csv.DictReader(f))

    email = os.environ.get("OPENALEX_EMAIL", "").strip() or "student@example.com"
    headers = {"User-Agent": f"SLR-Bibliometrik/1.0 (mailto:{email})"}

    conn = buka_cache(CACHE_DB)
    paper_refs_oa: dict[str, list[str]] = {}
    paper_refs_cr: dict[str, list[dict]] = {}
    semua_oa_ids: set[str] = set()

    total = len(papers)
    ada_doi = 0
    sumber_oa = 0
    sumber_cr = 0

    with requests.Session() as session:
        print(f"Memproses {total} artikel dari {IN_CSV.name}...")
        for idx, p in enumerate(papers, start=1):
            pid = (p.get("paper_id") or "").strip() or f"ROW_{idx}"
            doi = normalisasi_doi(p.get("doi") or "")
            if not doi:
                continue
            ada_doi += 1

            oa_refs = ambil_referensi_openalex(session, conn, headers, doi)
            if oa_refs:
                sumber_oa += 1
                short_ids = [ringkas_openalex_id(u) for u in oa_refs if ringkas_openalex_id(u)]
                paper_refs_oa[pid] = short_ids
                semua_oa_ids.update(short_ids)
            else:
                cr_refs = ambil_referensi_crossref(session, conn, headers, doi)
                if cr_refs:
                    sumber_cr += 1
                    paper_refs_cr[pid] = cr_refs

            if idx % 50 == 0 or idx == total:
                print(f"  Progres daftar referensi: {idx}/{total} artikel")

        print(f"Total OpenAlex reference ID unik yang perlu dilengkapi: {len(semua_oa_ids)}")
        oa_meta_map = lengkapi_metadata_openalex_batch(
            session, conn, headers, sorted(semua_oa_ids)
        )

    conn.close()

    baris_output: list[dict] = []
    for idx, p in enumerate(papers, start=1):
        pid = (p.get("paper_id") or "").strip() or f"ROW_{idx}"
        ptitle = (p.get("judul") or "").strip()
        pyear = (p.get("tahun") or "").strip()

        if pid in paper_refs_oa:
            for sid in paper_refs_oa[pid]:
                meta = oa_meta_map.get(sid, {})
                baris_output.append(
                    {
                        "paper_id": pid,
                        "paper_title": ptitle,
                        "paper_year": pyear,
                        "ref_id": meta.get("ref_id") or sid,
                        "ref_doi": meta.get("ref_doi") or "",
                        "ref_title": meta.get("ref_title") or "",
                        "ref_year": meta.get("ref_year") or "",
                    }
                )
        elif pid in paper_refs_cr:
            for meta in paper_refs_cr[pid]:
                baris_output.append(
                    {
                        "paper_id": pid,
                        "paper_title": ptitle,
                        "paper_year": pyear,
                        "ref_id": meta["ref_id"],
                        "ref_doi": meta["ref_doi"],
                        "ref_title": meta["ref_title"],
                        "ref_year": meta["ref_year"],
                    }
                )

    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=KOLOM_OUTPUT)
        writer.writeheader()
        writer.writerows(baris_output)

    print("\n=== RINGKASAN EKSTRAK REFERENSI ===")
    print(f"Total artikel input          : {total}")
    print(f"Artikel memiliki DOI         : {ada_doi}")
    print(f"Referensi dari OpenAlex      : {sumber_oa} artikel")
    print(f"Referensi cadangan Crossref  : {sumber_cr} artikel")
    print(f"Total pasangan jurnal-ref    : {len(baris_output)} baris")
    print(f"Cache disimpan di            : {CACHE_DB}")
    print(f"Output disimpan ke           : {OUT_CSV}")


if __name__ == "__main__":
    main()
