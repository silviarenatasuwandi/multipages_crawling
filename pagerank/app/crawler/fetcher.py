"""
Modul Fetcher untuk Web Crawler PPW-PageRank.
Mengambil konten web via HTTP/HTTPS menggunakan Requests dengan proteksi SSRF,
pemeriksaan robots.txt, penanganan redirect, dan validasi tipe konten HTML.
"""
import time
import socket
import logging
import ipaddress
import urllib.robotparser
from urllib.parse import urlparse
import requests

logger = logging.getLogger(__name__)

DEFAULT_USER_AGENT = (
    "PPW-PageRank-Crawler/1.0 (+https://github.com/silviarenatasuwandi/UAS_PPW; "
    "Educational Web Mining Project; Universitas Trunojoyo Madura)"
)

MAX_RESPONSE_SIZE = 5 * 1024 * 1024  # 5 MB
DEFAULT_TIMEOUT = 10  # 10 detik


def is_safe_ip(ip_str: str) -> bool:
    """
    Memvalidasi apakah alamat IP aman untuk diakses (bukan alamat privat atau lokal).
    Mencegah kerentanan Server-Side Request Forgery (SSRF).
    """
    try:
        ip = ipaddress.ip_address(ip_str)
        # Tolak alamat private, loopback (127.0.0.1), link-local, multicast, dan reserved
        if (ip.is_private or ip.is_loopback or ip.is_link_local or
                ip.is_multicast or ip.is_reserved or ip.is_unspecified):
            return False
        return True
    except ValueError:
        return False


def validate_url_ssrf(url: str) -> tuple:
    """
    Memeriksa hostname/domain dari URL terhadap serangan SSRF via resolusi DNS.
    
    Returns:
        tuple: (is_safe: bool, error_message: str, resolved_ip: str)
    """
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
        if not hostname:
            return False, "Hostname tidak ditemukan pada URL.", None

        # Tolak langsung pola hostname lokal yang umum
        if hostname.lower() in ('localhost', '127.0.0.1', '::1', '0.0.0.0', 'metadata.google.internal'):
            return False, f"Akses ke hostname lokal/metadata '{hostname}' diblokir (SSRF Protection).", None

        # Resolusi DNS untuk memeriksa alamat IP target
        addr_info = socket.getaddrinfo(hostname, None, socket.AF_UNSPEC, socket.SOCK_STREAM)
        if not addr_info:
            return False, f"Gagal menyelesaikan alamat DNS untuk '{hostname}'.", None

        # Ambil IP pertama hasil resolusi
        ip_str = addr_info[0][4][0]
        if not is_safe_ip(ip_str):
            return False, f"Alamat IP tujuan ({ip_str}) merupakan IP privat/lokal yang dilarang (SSRF Protection).", ip_str

        return True, "", ip_str
    except Exception as e:
        return False, f"Resolusi keamanan URL gagal: {str(e)}", None


class RobotsManager:
    """Pengelola dan pencatat cache aturan robots.txt per domain."""

    def __init__(self, user_agent: str = DEFAULT_USER_AGENT, timeout: int = 5):
        self.user_agent = user_agent
        self.timeout = timeout
        self.parsers = {}  # domain -> RobotFileParser

    def can_fetch(self, url: str) -> bool:
        """
        Memeriksa apakah User-Agent diizinkan meng-crawl URL target berdasarkan robots.txt domain.
        """
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            if not domain:
                return True

            if domain not in self.parsers:
                robots_url = f"{parsed.scheme}://{domain}/robots.txt"
                parser = urllib.robotparser.RobotFileParser()
                parser.set_url(robots_url)

                try:
                    # Ambil robots.txt dengan timeout pendek
                    response = requests.get(
                        robots_url,
                        headers={'User-Agent': self.user_agent},
                        timeout=self.timeout
                    )
                    if response.status_code == 200:
                        parser.parse(response.text.splitlines())
                    else:
                        # Jika 404 atau bukan 200, anggap diizinkan
                        parser.allow_all = True
                except Exception:
                    # Jika robots.txt tidak dapat diakses / timeout, default izinkan dengan sopan
                    parser.allow_all = True

                self.parsers[domain] = parser

            return self.parsers[domain].can_fetch(self.user_agent, url)
        except Exception:
            return True


class FetchResult:
    """Struktur data hasil pengambilan halaman web oleh Fetcher."""

    def __init__(self, success: bool, url: str, status_code: int = None,
                 final_url: str = None, html: str = None, content_type: str = None,
                 error_message: str = None, response_time: float = 0.0):
        self.success = success
        self.url = url
        self.status_code = status_code
        self.final_url = final_url or url
        self.html = html or ""
        self.content_type = content_type or ""
        self.error_message = error_message
        self.response_time = response_time

    def __repr__(self):
        return f"<FetchResult success={self.success} status={self.status_code} url='{self.url}'>"


class Fetcher:
    """Mesin pengambil konten HTTP/HTTPS dengan perlindungan SSRF dan kepatuhan robots.txt."""

    def __init__(self, user_agent: str = DEFAULT_USER_AGENT, timeout: int = DEFAULT_TIMEOUT,
                 max_size: int = MAX_RESPONSE_SIZE, delay: float = 0.5,
                 check_robots: bool = True):
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_size = max_size
        self.delay = delay
        self.check_robots = check_robots
        self.robots_manager = RobotsManager(user_agent=user_agent) if check_robots else None
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': self.user_agent})

    def fetch(self, url: str) -> FetchResult:
        """
        Mengambil konten halaman web dengan penanganan error komprehensif.
        
        Args:
            url (str): URL target.
            
        Returns:
            FetchResult: Objek hasil pengambilan.
        """
        start_time = time.time()

        # 1. Validasi Keamanan SSRF
        is_safe, error_msg, _ = validate_url_ssrf(url)
        if not is_safe:
            logger.warning(f"SSRF Blocked: {url} -> {error_msg}")
            return FetchResult(
                success=False,
                url=url,
                error_message=f"SSRF Blocked: {error_msg}",
                response_time=time.time() - start_time
            )

        # 2. Periksa Kepatuhan robots.txt
        if self.check_robots and self.robots_manager:
            if not self.robots_manager.can_fetch(url):
                logger.info(f"Robots.txt Disallow: {url}")
                return FetchResult(
                    success=False,
                    url=url,
                    error_message="Akses dilarang oleh aturan robots.txt situs.",
                    response_time=time.time() - start_time
                )

        # 3. Terapkan jeda (politeness delay)
        if self.delay > 0:
            time.sleep(self.delay)

        try:
            # Gunakan stream=True untuk memeriksa header Content-Type dan ukuran sebelum membaca body
            response = self.session.get(
                url,
                timeout=self.timeout,
                stream=True,
                allow_redirects=True
            )

            status_code = response.status_code
            final_url = response.url
            content_type = response.headers.get('Content-Type', '').lower()

            # Validasi URL final setelah redirect terhadap SSRF
            if final_url != url:
                safe_redirect, redirect_err, _ = validate_url_ssrf(final_url)
                if not safe_redirect:
                    return FetchResult(
                        success=False,
                        url=url,
                        final_url=final_url,
                        status_code=status_code,
                        error_message=f"Redirect ke alamat dilarang: {redirect_err}",
                        response_time=time.time() - start_time
                    )

            # Hanya proses konten bertipe HTML
            if 'text/html' not in content_type and 'application/xhtml+xml' not in content_type:
                return FetchResult(
                    success=False,
                    url=url,
                    final_url=final_url,
                    status_code=status_code,
                    content_type=content_type,
                    error_message=f"Konten diabaikan karena bukan HTML (Content-Type: {content_type})",
                    response_time=time.time() - start_time
                )

            # Periksa ukuran konten jika header Content-Length tersedia
            content_length = response.headers.get('Content-Length')
            if content_length and int(content_length) > self.max_size:
                return FetchResult(
                    success=False,
                    url=url,
                    final_url=final_url,
                    status_code=status_code,
                    error_message=f"Ukuran konten ({content_length} bytes) melebihi batas {self.max_size} bytes",
                    response_time=time.time() - start_time
                )

            # Baca body konten dengan batas ukuran
            content_chunks = []
            bytes_read = 0
            for chunk in response.iter_content(chunk_size=16384, decode_unicode=True):
                if chunk:
                    content_chunks.append(chunk)
                    bytes_read += len(chunk)
                    if bytes_read > self.max_size:
                        return FetchResult(
                            success=False,
                            url=url,
                            final_url=final_url,
                            status_code=status_code,
                            error_message="Ukuran body melebihi batas maksimal respons.",
                            response_time=time.time() - start_time
                        )

            html = "".join(content_chunks)

            # Status code harus 2xx untuk dianggap sukses
            is_success = (200 <= status_code < 300)
            err_msg = None if is_success else f"HTTP Status {status_code}"

            return FetchResult(
                success=is_success,
                url=url,
                final_url=final_url,
                status_code=status_code,
                html=html,
                content_type=content_type,
                error_message=err_msg,
                response_time=time.time() - start_time
            )

        except requests.exceptions.Timeout:
            return FetchResult(
                success=False,
                url=url,
                error_message=f"Request timeout setelah {self.timeout} detik.",
                response_time=time.time() - start_time
            )
        except requests.exceptions.SSLError as ssl_err:
            return FetchResult(
                success=False,
                url=url,
                error_message=f"SSL Certificate Error: {str(ssl_err)}",
                response_time=time.time() - start_time
            )
        except requests.exceptions.ConnectionError as conn_err:
            return FetchResult(
                success=False,
                url=url,
                error_message=f"Koneksi gagal: {str(conn_err)}",
                response_time=time.time() - start_time
            )
        except Exception as e:
            return FetchResult(
                success=False,
                url=url,
                error_message=f"Kesalahan tak terduga saat fetch: {str(e)}",
                response_time=time.time() - start_time
            )

