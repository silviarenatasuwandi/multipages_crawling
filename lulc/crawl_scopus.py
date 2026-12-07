"""
crawl_scopus.py — Tahap 2: Crawling Scopus, WoS, OpenAlex, dan Semantic Scholar.

Mengambil metadata artikel per tahun dari 4 sumber:
1. Scopus Search API (butuh env SCOPUS_API_KEY)
2. Web of Science Starter API (butuh env WOS_API_KEY)
3. OpenAlex API (gratis tanpa API key; opsional env OPENALEX_EMAIL)
4. Semantic Scholar API (gratis tanpa API key; opsional env S2_API_KEY)

Semua hasil digabungkan, duplikat dibuang berdasarkan DOI dan judul,
lalu disimpan ke hasil_slr/hasil_gabungan.csv.
"""

from __future__ import annotations

import csv
import os
import re
import sys
import time
from pathlib import Path

import requests

ROOT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT_DIR / "1_skrip_python_pencarian"))

from kueri import SCOPUS, TAHUN_AKHIR, TAHUN_MULAI, WOS  # noqa: E402

SCOPUS_URL = "https://api.elsevier.com/content/search/scopus"
WOS_URL = "https://api.clarivate.com/apis/wos-starter/v1/documents"
OPENALEX_URL = "https://api.openalex.org/works"
S2_URL = "https://api.semanticscholar.org/graph/v1/paper/search"

OUT_CSV = ROOT_DIR / "hasil_slr" / "hasil_gabungan.csv"

KOLOM_CSV = [
    "paper_id",
    "sumber",
    "judul",
    "penulis",
    "tahun",
    "jurnal",
    "doi",
    "eid",
    "cited_by",
    "url_scopus",
]

# Kueri ringkas untuk OpenAlex & Semantic Scholar (selaras dengan 4 blok kueri.py)
OPENALEX_SEARCH = (
    '("land use and land cover" OR "land use land cover" OR LULC OR "land cover mapping") '
    'AND ("machine learning" OR XGBoost OR "Extreme Gradient Boosting" OR "Gradient Boosting") '
    'AND ("Sentinel-2" OR "Sentinel-2A" OR "satellite remote sensing") '
    'AND (classification OR accuracy OR kappa OR "cloud masking" OR "cloud removal")'
)
S2_QUERY = "land use land cover Sentinel-2 machine learning XGBoost classification"


def normalisasi_teks(teks: str) -> str:
    """Ubah teks ke huruf kecil dan buang tanda baca untuk deteksi duplikat."""
    teks = (teks or "").lower().strip()
    teks = re.sub(r"[^a-z0-9\s]", " ", teks)
    return re.sub(r"\s+", " ", teks).strip()


def normalisasi_doi(doi: str) -> str:
    """Bersihkan prefix URL dan spasi pada DOI."""
    doi = (doi or "").strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if doi.startswith(prefix):
            doi = doi[len(prefix) :]
    return doi.strip()


def http_get_retry(
    session: requests.Session,
    url: str,
    headers: dict,
    params: dict,
    label: str,
    maks_coba: int = 3,
) -> requests.Response | None:
    """Lakukan GET dengan retry otomatis untuk status 429/5xx."""
    resp = None
    for percobaan in range(1, maks_coba + 1):
        try:
            resp = session.get(url, headers=headers, params=params, timeout=30)
        except requests.RequestException as exc:
            print(f"  [Ulangi] {label} error jaringan ({exc}), tunggu {2 * percobaan}s...")
            time.sleep(2 * percobaan)
            continue

        if resp.status_code in (429, 500, 502, 503, 504):
            jeda = 3 * percobaan
            print(f"  [Ulangi] {label} status {resp.status_code}, tunggu {jeda}s...")
            time.sleep(jeda)
            continue
        return resp
    return resp


def parse_scopus_entry(entry: dict) -> dict:
    tanggal = entry.get("prism:coverDate", "") or ""
    tahun = tanggal[:4] if len(tanggal) >= 4 else ""
    scopus_link = ""
    for link in entry.get("link", []) or []:
        if link.get("@ref") == "scopus":
            scopus_link = link.get("@href", "")
            break

    return {
        "paper_id": entry.get("dc:identifier", "").replace("SCOPUS_ID:", "").strip(),
        "sumber": "Scopus",
        "judul": (entry.get("dc:title") or "").strip(),
        "penulis": (entry.get("dc:creator") or "").strip(),
        "tahun": tahun,
        "jurnal": (entry.get("prism:publicationName") or "").strip(),
        "doi": normalisasi_doi(entry.get("prism:doi") or ""),
        "eid": (entry.get("eid") or "").strip(),
        "cited_by": str(entry.get("citedby-count") or "0").strip(),
        "url_scopus": scopus_link,
    }


def parse_wos_hit(hit: dict) -> dict:
    names = (hit.get("names") or {}).get("authors") or []
    penulis = "; ".join(
        (a.get("wosStandard") or a.get("displayName") or "").strip()
        for a in names
        if (a.get("wosStandard") or a.get("displayName"))
    )
    src = hit.get("source") or {}
    ids = hit.get("identifiers") or {}
    cites = hit.get("citations") or []
    cited_by = str(cites[0].get("count", "0")) if cites and isinstance(cites[0], dict) else "0"

    return {
        "paper_id": (hit.get("uid") or "").strip(),
        "sumber": "WoS",
        "judul": (hit.get("title") or "").strip(),
        "penulis": penulis,
        "tahun": str(src.get("publishYear") or "").strip(),
        "jurnal": (src.get("sourceTitle") or "").strip(),
        "doi": normalisasi_doi(ids.get("doi") or ""),
        "eid": (hit.get("uid") or "").strip(),
        "cited_by": cited_by,
        "url_scopus": ((hit.get("links") or {}).get("record") or "").strip(),
    }


def parse_openalex_work(work: dict) -> dict:
    authorships = work.get("authorships") or []
    penulis = "; ".join(
        ((a.get("author") or {}).get("display_name") or "").strip()
        for a in authorships
        if ((a.get("author") or {}).get("display_name"))
    )
    src = ((work.get("primary_location") or {}).get("source") or {})
    oa_id = (work.get("id") or "").replace("https://openalex.org/", "").strip()

    return {
        "paper_id": oa_id,
        "sumber": "OpenAlex",
        "judul": (work.get("title") or "").strip(),
        "penulis": penulis,
        "tahun": str(work.get("publication_year") or "").strip(),
        "jurnal": (src.get("display_name") or "").strip(),
        "doi": normalisasi_doi(work.get("doi") or ""),
        "eid": oa_id,
        "cited_by": str(work.get("cited_by_count") or "0").strip(),
        "url_scopus": (work.get("id") or "").strip(),
    }


def parse_s2_paper(paper: dict) -> dict:
    authors = paper.get("authors") or []
    penulis = "; ".join(
        (a.get("name") or "").strip() for a in authors if a.get("name")
    )
    ext = paper.get("externalIds") or {}
    pid = (paper.get("paperId") or "").strip()

    return {
        "paper_id": pid,
        "sumber": "SemanticScholar",
        "judul": (paper.get("title") or "").strip(),
        "penulis": penulis,
        "tahun": str(paper.get("year") or "").strip(),
        "jurnal": (paper.get("venue") or "").strip(),
        "doi": normalisasi_doi(ext.get("DOI") or ""),
        "eid": pid,
        "cited_by": str(paper.get("citationCount") or "0").strip(),
        "url_scopus": (paper.get("url") or "").strip(),
    }


def fetch_scopus_per_tahun(
    session: requests.Session,
    api_key: str,
    inst_token: str,
    query: str,
    tahun: int,
) -> list[dict]:
    headers = {"X-ELS-APIKey": api_key, "Accept": "application/json"}
    if inst_token:
        headers["X-ELS-Insttoken"] = inst_token

    query_tahun = f"{query} AND PUBYEAR IS {tahun}"
    hasil: list[dict] = []
    start = 0
    count = 25
    total_results = None

    while True:
        resp = http_get_retry(
            session,
            SCOPUS_URL,
            headers=headers,
            params={"query": query_tahun, "start": start, "count": count},
            label=f"Scopus {tahun}",
        )
        if resp is None or resp.status_code != 200:
            code = resp.status_code if resp is not None else "None"
            print(f"  [Peringatan] Scopus {tahun} dilewati (status {code}).")
            break

        data = resp.json().get("search-results", {})
        if total_results is None:
            total_results = int(data.get("opensearch:totalResults", 0) or 0)
            print(f"[Scopus]          Tahun {tahun}: {total_results} artikel")
            if total_results == 0:
                break

        entries = data.get("entry", []) or []
        if not entries or (len(entries) == 1 and entries[0].get("error")):
            break

        for e in entries:
            hasil.append(parse_scopus_entry(e))

        start += len(entries)
        if start >= total_results:
            break
        time.sleep(0.35)

    return hasil


def fetch_wos_per_tahun(
    session: requests.Session,
    api_key: str,
    query: str,
    tahun: int,
) -> list[dict]:
    headers = {"X-ApiKey": api_key}
    query_tahun = f"({query}) AND PY={tahun}"
    hasil: list[dict] = []
    page = 1
    limit = 50
    total = None

    while True:
        resp = http_get_retry(
            session,
            WOS_URL,
            headers=headers,
            params={"db": "WOS", "q": query_tahun, "limit": limit, "page": page},
            label=f"WoS {tahun}",
        )
        if resp is None or resp.status_code != 200:
            code = resp.status_code if resp is not None else "None"
            print(f"  [Peringatan] WoS {tahun} dilewati (status {code} — kuota/rate limit).")
            return hasil

        payload = resp.json()
        meta = payload.get("metadata") or {}
        if total is None:
            total = int(meta.get("total", 0) or 0)
            print(f"[WoS]             Tahun {tahun}: {total} artikel")
            if total == 0:
                break

        hits = payload.get("hits") or []
        for h in hits:
            hasil.append(parse_wos_hit(h))

        if not hits or page * limit >= total:
            break
        page += 1
        time.sleep(1.1)

    return hasil


def fetch_openalex_per_tahun(
    session: requests.Session,
    email: str,
    tahun: int,
) -> list[dict]:
    hasil: list[dict] = []
    cursor = "*"
    total_tercetak = False
    headers = {"User-Agent": f"SLR-Bibliometrik/1.0 (mailto:{email or 'student@example.com'})"}

    while cursor:
        params = {
            "filter": f"publication_year:{tahun},language:en,type:article",
            "search": OPENALEX_SEARCH,
            "per-page": 100,
            "cursor": cursor,
        }
        if email:
            params["mailto"] = email

        resp = http_get_retry(
            session, OPENALEX_URL, headers=headers, params=params, label=f"OpenAlex {tahun}"
        )
        if resp is None or resp.status_code != 200:
            code = resp.status_code if resp is not None else "None"
            print(f"  [Peringatan] OpenAlex {tahun} gagal (status {code}), dilewati.")
            break

        payload = resp.json()
        meta = payload.get("meta") or {}
        if not total_tercetak:
            print(f"[OpenAlex]        Tahun {tahun}: {meta.get('count', 0)} artikel")
            total_tercetak = True

        results = payload.get("results") or []
        if not results:
            break

        for w in results:
            hasil.append(parse_openalex_work(w))

        cursor = meta.get("next_cursor")
        if len(hasil) >= 500:
            break
        time.sleep(0.2)

    return hasil


def fetch_s2_per_tahun(
    session: requests.Session,
    api_key: str,
    tahun: int,
) -> list[dict]:
    headers = {"x-api-key": api_key} if api_key else {}
    hasil: list[dict] = []
    offset = 0
    limit = 100
    total_tercetak = False

    while True:
        params = {
            "query": S2_QUERY,
            "year": str(tahun),
            "offset": offset,
            "limit": limit,
            "fields": "paperId,title,authors,year,venue,externalIds,citationCount,url",
        }
        resp = http_get_retry(
            session, S2_URL, headers=headers, params=params, label=f"SemanticScholar {tahun}"
        )
        if resp is None or resp.status_code != 200:
            code = resp.status_code if resp is not None else "None"
            print(f"  [Peringatan] Semantic Scholar {tahun} dilewati (status {code}).")
            break

        payload = resp.json()
        total = int(payload.get("total", 0) or 0)
        if not total_tercetak:
            print(f"[SemanticScholar] Tahun {tahun}: {total} artikel")
            total_tercetak = True

        data = payload.get("data") or []
        if not data:
            break

        for p in data:
            hasil.append(parse_s2_paper(p))

        offset += len(data)
        if offset >= min(total, 500):
            break
        time.sleep(1.2)

    return hasil


def buang_duplikat(records: list[dict]) -> list[dict]:
    """Buang duplikat berdasarkan DOI dan judul yang dinormalisasi."""
    unik: list[dict] = []
    seen_doi: set[str] = set()
    seen_judul: set[str] = set()

    for rec in records:
        doi = normalisasi_doi(rec.get("doi", ""))
        judul_norm = normalisasi_teks(rec.get("judul", ""))

        if doi and doi in seen_doi:
            continue
        if judul_norm and judul_norm in seen_judul:
            continue

        if doi:
            seen_doi.add(doi)
        if judul_norm:
            seen_judul.add(judul_norm)
        unik.append(rec)

    return unik


def main() -> None:
    scopus_key = os.environ.get("SCOPUS_API_KEY", "").strip()
    wos_key = os.environ.get("WOS_API_KEY", "").strip()
    inst_token = os.environ.get("SCOPUS_INSTTOKEN", "").strip()
    openalex_email = os.environ.get("OPENALEX_EMAIL", "").strip()
    s2_key = os.environ.get("S2_API_KEY", "").strip()

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    semua_rekord: list[dict] = []

    with requests.Session() as session:
        if scopus_key:
            for tahun in range(TAHUN_MULAI, TAHUN_AKHIR + 1):
                semua_rekord.extend(
                    fetch_scopus_per_tahun(session, scopus_key, inst_token, SCOPUS, tahun)
                )
        else:
            print("[Lewati] SCOPUS_API_KEY tidak diisi.")

        if wos_key:
            for tahun in range(TAHUN_MULAI, TAHUN_AKHIR + 1):
                semua_rekord.extend(fetch_wos_per_tahun(session, wos_key, WOS, tahun))
        else:
            print("[Lewati] WOS_API_KEY tidak diisi.")

        for tahun in range(TAHUN_MULAI, TAHUN_AKHIR + 1):
            semua_rekord.extend(fetch_openalex_per_tahun(session, openalex_email, tahun))

        for tahun in range(TAHUN_MULAI, TAHUN_AKHIR + 1):
            semua_rekord.extend(fetch_s2_per_tahun(session, s2_key, tahun))

    jumlah_mentah = len(semua_rekord)
    rekord_bersih = buang_duplikat(semua_rekord)
    jumlah_bersih = len(rekord_bersih)

    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=KOLOM_CSV)
        writer.writeheader()
        writer.writerows(rekord_bersih)

    per_sumber: dict[str, int] = {}
    for r in rekord_bersih:
        per_sumber[r["sumber"]] = per_sumber.get(r["sumber"], 0) + 1

    print("\n=== RINGKASAN CRAWLING 4 SUMBER ===")
    print(f"Total mentah       : {jumlah_mentah} artikel")
    print(f"Duplikat dibuang   : {jumlah_mentah - jumlah_bersih} artikel")
    print(f"Total bersih (unik): {jumlah_bersih} artikel")
    print(f"Rincian per sumber : {per_sumber}")
    print(f"Disimpan ke        : {OUT_CSV}")


if __name__ == "__main__":
    main()
