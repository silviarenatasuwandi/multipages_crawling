
# =============================================================================
# unduh_pdf.py
# Mengunduh PDF artikel SLR dari sumber Open Access
# Sumber pencarian PDF: Unpaywall dan OpenAlex
# =============================================================================

import csv
import re
import sys
import time
import requests

from pathlib import Path
from urllib.parse import quote


# =============================================================================
# PENGATURAN
# =============================================================================

EMAIL = "230411100022@student.trunojoyo.ac.id"

# Lokasi folder script
SCRIPT_DIR = Path(__file__).resolve().parent

# Lokasi folder utama LULC
PROJECT_DIR = SCRIPT_DIR.parent

# Dataset hasil penggabungan artikel
FILE_INPUT = SCRIPT_DIR / "hasil_slr" / "hasil_gabungan.csv"

# Folder penyimpanan PDF
FOLDER_PDF = PROJECT_DIR / "pdf_artikel"

# File laporan utama
FILE_LOG = SCRIPT_DIR / "hasil_slr" / "log_unduh_pdf.csv"

# File laporan cadangan jika file utama terkunci
FILE_LOG_CADANGAN = SCRIPT_DIR / "hasil_slr" / "log_unduh_pdf_cadangan.csv"

# Jeda antarpermintaan API
JEDA = 1


# =============================================================================
# PENGATURAN TERMINAL WINDOWS
# =============================================================================

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


# =============================================================================
# SESSION REQUESTS
# =============================================================================

session = requests.Session()

session.headers.update({
    "User-Agent": "SLR-PDF-Downloader/1.0",
    "Accept": "application/json,application/pdf,*/*"
})

FOLDER_PDF.mkdir(parents=True, exist_ok=True)
FILE_LOG.parent.mkdir(parents=True, exist_ok=True)


# =============================================================================
# MEMBERSIHKAN DOI
# =============================================================================

def bersihkan_doi(doi):

    doi = str(doi or "").strip()

    if doi.lower() in ["", "nan", "none"]:
        return ""

    doi = re.sub(
        r"^https?://(dx\.)?doi\.org/",
        "",
        doi,
        flags=re.IGNORECASE
    )

    return doi.strip()


# =============================================================================
# MEMBERSIHKAN NAMA FILE
# =============================================================================

def nama_file(judul, tahun, doi):

    judul = re.sub(
        r'[\\/:*?"<>|]',
        "",
        str(judul or "Artikel")
    )

    judul = re.sub(r"\s+", "_", judul.strip())

    judul = judul[:100]

    tahun = str(tahun or "").strip()

    suffix = re.sub(
        r"[^a-zA-Z0-9]",
        "_",
        doi
    )[-30:]

    return f"{tahun}_{judul}_{suffix}.pdf"


# =============================================================================
# MENCARI PDF MELALUI UNPAYWALL
# =============================================================================

def cari_unpaywall(doi):

    url = f"https://api.unpaywall.org/v2/{quote(doi, safe='')}"

    try:

        response = session.get(
            url,
            params={"email": EMAIL},
            timeout=30
        )

        if response.status_code != 200:

            print(f"  Unpaywall HTTP {response.status_code}")

            return None

        data = response.json()

        lokasi = data.get("best_oa_location") or {}

        pdf_url = lokasi.get("url_for_pdf")

        if pdf_url:
            return pdf_url

        # Memeriksa lokasi Open Access lainnya
        for lokasi in data.get("oa_locations") or []:

            pdf_url = lokasi.get("url_for_pdf")

            if pdf_url:
                return pdf_url

    except requests.RequestException as e:

        print(f"  Unpaywall error: {e}")

    except ValueError as e:

        print(f"  Gagal membaca respons Unpaywall: {e}")

    return None


# =============================================================================
# MENCARI PDF MELALUI OPENALEX
# =============================================================================

def cari_openalex(doi):

    url = (
        "https://api.openalex.org/works/"
        f"https://doi.org/{quote(doi, safe='/')}"
    )

    try:

        response = session.get(
            url,
            timeout=30
        )

        if response.status_code != 200:

            print(f"  OpenAlex HTTP {response.status_code}")

            return None

        data = response.json()

        lokasi = data.get("best_oa_location") or {}

        pdf_url = lokasi.get("pdf_url")

        if pdf_url:
            return pdf_url

        # Memeriksa lokasi lainnya
        for lokasi in data.get("locations") or []:

            pdf_url = lokasi.get("pdf_url")

            if pdf_url:
                return pdf_url

    except requests.RequestException as e:

        print(f"  OpenAlex error: {e}")

    except ValueError as e:

        print(f"  Gagal membaca respons OpenAlex: {e}")

    return None


# =============================================================================
# MENGUNDUH DAN MEMERIKSA FILE PDF
# =============================================================================

def unduh_file(url, tujuan):

    file_sementara = tujuan.with_suffix(
        tujuan.suffix + ".part"
    )

    try:

        with session.get(
            url,
            timeout=60,
            stream=True,
            allow_redirects=True,
            headers={
                "Accept": "application/pdf,*/*"
            }
        ) as response:

            if response.status_code != 200:

                print(
                    f"  HTTP Error saat mengunduh: "
                    f"{response.status_code}"
                )

                return False

            iterator = response.iter_content(8192)

            awal = next(iterator, b"")

            # Memastikan file benar-benar PDF
            if not awal.startswith(b"%PDF-"):

                print("  File yang diterima bukan PDF.")

                return False

            # Menyimpan file sementara
            with open(file_sementara, "wb") as file:

                file.write(awal)

                for bagian in iterator:

                    if bagian:
                        file.write(bagian)

        # Memindahkan file sementara menjadi PDF
        file_sementara.replace(tujuan)

        return True

    except requests.RequestException as e:

        print(f"  Gagal mengunduh: {e}")

    except OSError as e:

        print(f"  Gagal menyimpan file: {e}")

    finally:

        # Menghapus file sementara jika masih ada
        if file_sementara.exists():

            try:
                file_sementara.unlink()

            except OSError:
                pass

    return False


# =============================================================================
# MENYIMPAN LOG
# =============================================================================

KOLOM_LOG = [
    "title",
    "year",
    "source",
    "doi",
    "status",
    "sumber_pdf",
    "file_pdf"
]


def tulis_log(lokasi, hasil):

    with open(
        lokasi,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        penulis = csv.DictWriter(
            file,
            fieldnames=KOLOM_LOG
        )

        penulis.writeheader()
        penulis.writerows(hasil)


def simpan_log(hasil):

    # Mencoba menyimpan ke file log utama
    try:

        tulis_log(FILE_LOG, hasil)

        return True

    except PermissionError:

        print(
            "\nPERINGATAN: File log utama sedang terkunci "
            "atau tidak memiliki izin akses."
        )

        print("Mencoba menyimpan ke file log cadangan...")

    # Jika file utama tidak bisa diakses,
    # simpan ke file cadangan
    try:

        tulis_log(FILE_LOG_CADANGAN, hasil)

        print(
            f"Log cadangan berhasil disimpan: "
            f"{FILE_LOG_CADANGAN}"
        )

        return True

    except (PermissionError, OSError) as e:

        print(f"GAGAL menyimpan log cadangan: {e}")

        return False

    except OSError as e:

        print(f"GAGAL menyimpan log utama: {e}")

        return False


# =============================================================================
# MEMERIKSA DATASET
# =============================================================================

if not FILE_INPUT.exists():

    raise FileNotFoundError(
        "\nFile dataset tidak ditemukan!\n"
        f"Lokasi yang dicari: {FILE_INPUT}\n\n"
        "Pastikan hasil_gabungan.csv berada di folder:\n"
        f"{SCRIPT_DIR / 'hasil_slr'}"
    )


# =============================================================================
# MEMBACA DATASET
# =============================================================================

with open(
    FILE_INPUT,
    "r",
    encoding="utf-8-sig",
    newline=""
) as file:

    pembaca = csv.DictReader(file)

    dataset = list(pembaca)

    kolom_dataset = pembaca.fieldnames or []


# =============================================================================
# MEMERIKSA KOLOM DATASET
# =============================================================================

kolom_wajib = [
    "title",
    "year",
    "source",
    "doi"
]

kolom_tidak_ada = [
    kolom
    for kolom in kolom_wajib
    if kolom not in kolom_dataset
]

if kolom_tidak_ada:

    raise ValueError(
        "Kolom dataset tidak lengkap.\n"
        f"Kolom tidak ditemukan: {kolom_tidak_ada}\n"
        f"Kolom tersedia: {kolom_dataset}"
    )


# =============================================================================
# MENAMPILKAN INFORMASI AWAL
# =============================================================================

print("=" * 65)
print("PROSES PENGUNDUHAN PDF ARTIKEL SLR")
print("=" * 65)

print(f"Dataset                     : {FILE_INPUT}")
print(f"Jumlah artikel dalam dataset: {len(dataset)}")
print(f"Folder penyimpanan PDF      : {FOLDER_PDF}")
print(f"File laporan                : {FILE_LOG}")

print()


# =============================================================================
# INISIALISASI
# =============================================================================

hasil_log = []

doi_diproses = set()


# =============================================================================
# LOOP PENGUNDUHAN ARTIKEL
# =============================================================================

for nomor, artikel in enumerate(dataset, start=1):

    judul = artikel.get("title", "") or ""

    tahun = artikel.get("year", "") or ""

    sumber = artikel.get("source", "") or ""

    doi = bersihkan_doi(
        artikel.get("doi", "")
    )

    status = ""
    sumber_pdf = ""
    lokasi_pdf = ""

    print(
        f"[{nomor}/{len(dataset)}] "
        f"{judul[:75]}"
    )

    # -------------------------------------------------------------------------
    # DOI TIDAK TERSEDIA
    # -------------------------------------------------------------------------

    if not doi:

        status = "DOI tidak tersedia"

        print("  DOI tidak tersedia.")

    # -------------------------------------------------------------------------
    # DOI DUPLIKAT
    # -------------------------------------------------------------------------

    elif doi in doi_diproses:

        status = "DOI duplikat"

        print("  DOI duplikat.")

    # -------------------------------------------------------------------------
    # DOI TERSEDIA
    # -------------------------------------------------------------------------

    else:

        doi_diproses.add(doi)

        nama = nama_file(
            judul,
            tahun,
            doi
        )

        tujuan = FOLDER_PDF / nama

        # ---------------------------------------------------------------------
        # MEMERIKSA PDF YANG SUDAH TERSEDIA
        # ---------------------------------------------------------------------

        if tujuan.exists() and tujuan.stat().st_size > 0:

            status = "Sudah tersedia"

            sumber_pdf = "Folder lokal"

            lokasi_pdf = str(tujuan)

            print("  PDF sudah tersedia di folder lokal.")

        # ---------------------------------------------------------------------
        # MENCARI DAN MENGUNDUH PDF
        # ---------------------------------------------------------------------

        else:

            berhasil = False

            # Mencoba Unpaywall terlebih dahulu
            print("  Mencari PDF melalui Unpaywall...")

            url_pdf = cari_unpaywall(doi)

            if url_pdf:

                print("  Mencoba mengunduh dari Unpaywall...")

                berhasil = unduh_file(
                    url_pdf,
                    tujuan
                )

                if berhasil:

                    status = "Berhasil diunduh"

                    sumber_pdf = "Unpaywall"

                    lokasi_pdf = str(tujuan)

                    print("  BERHASIL: Unpaywall")

            # -----------------------------------------------------------------
            # JIKA UNPAYWALL GAGAL, COBA OPENALEX
            # -----------------------------------------------------------------

            if not berhasil:

                print("  Mencari PDF melalui OpenAlex...")

                url_pdf = cari_openalex(doi)

                if url_pdf:

                    print("  Mencoba mengunduh dari OpenAlex...")

                    berhasil = unduh_file(
                        url_pdf,
                        tujuan
                    )

                    if berhasil:

                        status = "Berhasil diunduh"

                        sumber_pdf = "OpenAlex"

                        lokasi_pdf = str(tujuan)

                        print("  BERHASIL: OpenAlex")

            # -----------------------------------------------------------------
            # JIKA KEDUA SUMBER GAGAL
            # -----------------------------------------------------------------

            if not berhasil:

                status = "PDF tidak dapat diunduh"

                sumber_pdf = ""

                print("  PDF tidak berhasil diunduh dari kedua sumber.")

        # Jeda antarpermintaan API
        time.sleep(JEDA)

    # -------------------------------------------------------------------------
    # MENYIMPAN HASIL ARTIKEL
    # -------------------------------------------------------------------------

    hasil_log.append({

        "title": judul,

        "year": tahun,

        "source": sumber,

        "doi": doi,

        "status": status,

        "sumber_pdf": sumber_pdf,

        "file_pdf": lokasi_pdf

    })

    # -------------------------------------------------------------------------
    # MENYIMPAN LOG SETIAP ARTIKEL
    # -------------------------------------------------------------------------

    simpan_log(hasil_log)

    print(f"  Status: {status}")

    print("-" * 65)


# =============================================================================
# RINGKASAN HASIL
# =============================================================================

total_berhasil = sum(
    1 for x in hasil_log
    if x["status"] == "Berhasil diunduh"
)

total_tersedia = sum(
    1 for x in hasil_log
    if x["status"] == "Sudah tersedia"
)

total_tidak = sum(
    1 for x in hasil_log
    if x["status"] == "PDF Open Access tidak ditemukan"
)

total_tanpa_doi = sum(
    1 for x in hasil_log
    if x["status"] == "DOI tidak tersedia"
)

total_gagal = sum(
    1 for x in hasil_log
    if x["status"] == "PDF tidak dapat diunduh"
)

total_duplikat = sum(
    1 for x in hasil_log
    if x["status"] == "DOI duplikat"
)


# =============================================================================
# MENAMPILKAN RINGKASAN
# =============================================================================

print()

print("=" * 65)
print("PENGUNDUHAN SELESAI")
print("=" * 65)

print(f"Total artikel                : {len(dataset)}")
print(f"Berhasil diunduh             : {total_berhasil}")
print(f"Sudah tersedia sebelumnya    : {total_tersedia}")
print(f"PDF tidak ditemukan          : {total_tidak}")
print(f"PDF gagal diunduh            : {total_gagal}")
print(f"Artikel tanpa DOI            : {total_tanpa_doi}")
print(f"DOI duplikat                 : {total_duplikat}")

print()

print(f"Folder PDF                   : {FOLDER_PDF}")
print(f"Laporan utama                : {FILE_LOG}")
print(f"Laporan cadangan             : {FILE_LOG_CADANGAN}")

print("=" * 65)

# =============================================================================
# SELESAI
# =============================================================================
