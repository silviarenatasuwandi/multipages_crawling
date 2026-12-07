
# =============================================================================
# kueri.py — Kueri pencarian Systematic Literature Review (SLR)
#
# Topik penelitian:
# Land Use and Land Cover (LULC) Classification
# Menggunakan citra Sentinel-2A dan metode Machine Learning (XGBoost)
#
# Fokus pencarian:
# 1. Land Use and Land Cover Classification
# 2. Sentinel-2 / Sentinel-2A
# 3. Machine Learning
# 4. XGBoost / Extreme Gradient Boosting
# 5. Perbandingan algoritma Machine Learning
# 6. Cloud Detection, Cloud Masking, Cloud Removal, dan Gap Filling
#    sebagai literatur pendukung preprocessing citra
#
# Rentang publikasi: 2016–2026
# =============================================================================


# =============================================================================
# RENTANG TAHUN PUBLIKASI
# =============================================================================

TAHUN_MULAI = 2021
TAHUN_AKHIR = 2026


# =============================================================================
# SCOPUS
# =============================================================================

SCOPUS = (
    'TITLE-ABS-KEY('
    '("land use and land cover" OR "land use land cover" '
    'OR LULC OR "land cover mapping" '
    'OR "land use mapping") '
    'AND '
    '("machine learning" OR XGBoost '
    'OR "Extreme Gradient Boosting" '
    'OR "Gradient Boosting") '
    'AND '
    '("Sentinel-2" OR "Sentinel-2A" '
    'OR "multispectral satellite imagery" '
    'OR "satellite remote sensing") '
    'AND '
    '(classification OR accuracy '
    'OR "overall accuracy" OR kappa '
    'OR "cloud masking" OR "cloud removal")'
    ') '
    'AND (DOCTYPE(ar) OR DOCTYPE(cp)) '
    'AND LANGUAGE(english)'
)


# =============================================================================
# WEB OF SCIENCE STARTER API
#
# CATATAN:
# Tidak menggunakan LA=(ENGLISH), karena field LA tidak didukung
# oleh Web of Science Starter API.
#
# Filter tahun ditambahkan otomatis oleh slr_fetch.py menggunakan PY.
# =============================================================================

WOS = (
    'TS=('
    '"land use and land cover" OR "land use land cover" '
    'OR LULC OR "land cover mapping" '
    'OR "land use mapping"'
    ') '
    'AND TS=('
    '"machine learning" OR XGBoost '
    'OR "Extreme Gradient Boosting" '
    'OR "Gradient Boosting"'
    ') '
    'AND TS=('
    '"Sentinel-2" OR "Sentinel-2A" OR "Sentinel-2B" '
    'OR "multispectral satellite imagery" '
    'OR "satellite remote sensing"'
    ') '
    'AND TS=('
    'classification OR accuracy '
    'OR "overall accuracy" OR kappa '
    'OR "cloud masking" OR "cloud removal"'
    ')'
)


# =============================================================================
# SCIENCEDIRECT
#
# Field:
# - title = pencarian pada judul artikel
# - qs    = pencarian pada isi artikel
#
# Setiap field maksimal 250 karakter.
#
# Catatan:
# ScienceDirect Search API menggunakan field title dan qs.
# Kueri dibagi menjadi beberapa kelompok agar pencarian lebih terarah.
# =============================================================================

SCIENCEDIRECT = [

    # -------------------------------------------------------------------------
    # QUERY 1
    # LULC + SENTINEL-2 + XGBOOST
    # -------------------------------------------------------------------------

    {
        "title": (
            '"Land Cover Classification" OR '
            '"Land Use and Land Cover" OR LULC'
        ),

        "qs": (
            '("Sentinel-2" OR "Sentinel-2A") AND '
            '(XGBoost OR "Extreme Gradient Boosting")'
        ),
    },


    # -------------------------------------------------------------------------
    # QUERY 2
    # LULC + SENTINEL-2 + MACHINE LEARNING
    # -------------------------------------------------------------------------

    {
        "title": (
            '"Land Use Classification" OR '
            '"Land Cover Mapping" OR LULC'
        ),

        "qs": (
            '("Sentinel-2" OR "multispectral imagery") AND '
            '("Machine Learning" OR "Random Forest" OR '
            '"Support Vector Machine")'
        ),
    },


    # -------------------------------------------------------------------------
    # QUERY 3
    # PERBANDINGAN ALGORITMA MACHINE LEARNING
    # -------------------------------------------------------------------------

    {
        "title": (
            '"Land Cover Classification" OR '
            '"Land Use and Land Cover"'
        ),

        "qs": (
            '(XGBoost OR "Random Forest" OR '
            '"Support Vector Machine" OR "Gradient Boosting") '
            'AND ("Satellite Imagery" OR "Remote Sensing")'
        ),
    },


    # -------------------------------------------------------------------------
    # QUERY 4
    # SENTINEL-2 + CLOUD DETECTION / CLOUD REMOVAL
    #
    # Literatur pendukung untuk preprocessing citra.
    # -------------------------------------------------------------------------

    {
        "title": (
            '"Sentinel-2" OR "Sentinel-2A" OR '
            '"Satellite Imagery"'
        ),

        "qs": (
            '("Cloud Detection" OR "Cloud Masking" OR '
            '"Cloud Removal" OR "Gap Filling") '
            'AND ("Remote Sensing" OR "Land Cover")'
        ),
    },


    # -------------------------------------------------------------------------
    # QUERY 5
    # LULC + EVALUASI KLASIFIKASI
    # -------------------------------------------------------------------------

    {
        "title": (
            '"Land Cover Classification" OR '
            '"Land Use Classification"'
        ),

        "qs": (
            '("Machine Learning" OR XGBoost OR "Random Forest") '
            'AND ("Overall Accuracy" OR "F1-Score" '
            'OR "Kappa Coefficient")'
        ),
    },

]


# =============================================================================
# AKHIR KONFIGURASI KUERI
# =============================================================================
