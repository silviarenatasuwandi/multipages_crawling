"""
Modul Normalisasi URL untuk Web Crawler PPW-PageRank.
Menyediakan fungsi pembersihan, resolusi URL relatif, validasi, dan hashing SHA-256.
"""
import hashlib
import re
from urllib.parse import urlparse, urlunparse, urljoin, parse_qsl, urlencode

VALID_SCHEMES = {'http', 'https'}

# Ekstensi file non-HTML yang harus diabaikan crawler
IGNORED_EXTENSIONS = {
    '.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.webp', '.ico',
    '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
    '.zip', '.tar', '.gz', '.rar', '.7z',
    '.mp3', '.mp4', '.avi', '.mov', '.wmv', '.flv',
    '.css', '.js', '.json', '.xml', '.rss', '.woff', '.woff2', '.ttf', '.eot'
}


def normalize_url(url: str, base_url: str = None) -> str:
    """
    Menormalkan URL ke format standar kanonikal:
    - Resolusi URL relatif terhadap base_url
    - Menghapus fragment (#...)
    - Mengubah scheme dan host menjadi huruf kecil (lowercase)
    - Menghapus port default (80 untuk HTTP, 443 untuk HTTPS)
    - Menghapus trailing dot pada hostname
    - Menghapus trailing slash ganda pada path
    - Menjaga query parameter yang relevan dan mengurutkannya secara konsisten
    
    Args:
        url (str): URL yang akan dinormalisasi.
        base_url (str, optional): URL basis untuk resolusi relative URL.
        
    Returns:
        str: URL hasil normalisasi, atau None jika URL tidak valid.
    """
    if not url or not isinstance(url, str):
        return None

    url = url.strip()

    # Tolak scheme non-HTTP/HTTPS yang umum
    if url.lower().startswith(('javascript:', 'mailto:', 'tel:', 'data:', 'ftp:', 'file:')):
        return None

    # Resolusi dengan base_url jika tersedia
    if base_url:
        try:
            url = urljoin(base_url, url)
        except Exception:
            return None

    try:
        parsed = urlparse(url)
    except Exception:
        return None

    # Skema harus HTTP atau HTTPS
    scheme = parsed.scheme.lower()
    if scheme not in VALID_SCHEMES:
        return None

    # Hostname harus ada
    netloc = parsed.netloc.lower().strip()
    if not netloc:
        return None

    # Hapus trailing dot pada hostname (contoh: example.com. -> example.com)
    netloc = netloc.rstrip('.')

    # Hapus port default
    if ':' in netloc:
        host, port = netloc.rsplit(':', 1)
        if (scheme == 'http' and port == '80') or (scheme == 'https' and port == '443'):
            netloc = host

    # Bersihkan path
    path = parsed.path or '/'
    # Bersihkan multiple slashes yang tidak sengaja (misal: //about -> /about)
    path = re.sub(r'/+', '/', path)

    # Tangani trailing slash pada path:
    # Jika root domain tanpa path, selalu beri trailing slash '/'
    if not path or path == '':
        path = '/'
    elif len(path) > 1 and path.endswith('/'):
        # Normalisasi: hapus trailing slash untuk path direktori agar URL konsisten
        # Contoh: /tentang/ -> /tentang
        path = path.rstrip('/')

    # Urutkan query parameter untuk konsistensi hash
    query = ''
    if parsed.query:
        query_params = parse_qsl(parsed.query, keep_blank_values=True)
        if query_params:
            # Urutkan berdasarkan kunci
            query_params.sort(key=lambda x: x[0])
            query = urlencode(query_params)

    # Bangun kembali URL tanpa fragment (parsed.fragment diabaikan)
    normalized = urlunparse((scheme, netloc, path, '', query, ''))
    return normalized


def get_url_hash(url: str) -> str:
    """
    Menghasilkan hash SHA-256 dari URL yang dinormalisasi.
    
    Args:
        url (str): URL input.
        
    Returns:
        str: String heksadesimal 64 karakter dari SHA-256 hash.
    """
    if not url:
        return None
    return hashlib.sha256(url.encode('utf-8')).hexdigest()


def get_domain(url: str) -> str:
    """
    Mengekstrak domain/hostname dari URL.
    
    Args:
        url (str): URL input.
        
    Returns:
        str: Domain dalam format lowercase (contoh: trunojoyo.ac.id).
    """
    if not url:
        return ''
    try:
        parsed = urlparse(url)
        netloc = parsed.netloc.lower()
        if ':' in netloc:
            netloc = netloc.split(':', 1)[0]
        return netloc
    except Exception:
        return ''


def is_html_target(url: str) -> bool:
    """
    Memeriksa apakah URL kemungkinan mengarah ke file non-HTML berdasarkan ekstensinya.
    
    Args:
        url (str): URL yang diperiksa.
        
    Returns:
        bool: True jika kemungkinan besar HTML, False jika berupa file binary/gambar/dokumen.
    """
    if not url:
        return False
    try:
        parsed = urlparse(url)
        path = parsed.path.lower()
        for ext in IGNORED_EXTENSIONS:
            if path.endswith(ext):
                return False
        return True
    except Exception:
        return False


def is_valid_url(url: str) -> bool:
    """Memeriksa apakah URL memiliki struktur yang valid dan scheme yang didukung."""
    normalized = normalize_url(url)
    return normalized is not None

