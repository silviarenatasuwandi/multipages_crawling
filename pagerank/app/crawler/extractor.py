"""
Modul Extractor untuk Web Crawler PPW-PageRank.
Mengekstraksi judul halaman dan seluruh hyperlink (a href) beserta anchor text menggunakan BeautifulSoup4.
"""
import re
import logging
from bs4 import BeautifulSoup
from app.crawler.url_normalizer import normalize_url, get_url_hash, get_domain, is_html_target

logger = logging.getLogger(__name__)


class ExtractedLink:
    """Representasi data hyperlink yang diekstrak dari halaman HTML."""

    def __init__(self, target_url: str, target_url_hash: str, domain: str, anchor_text: str = ""):
        self.target_url = target_url
        self.target_url_hash = target_url_hash
        self.domain = domain
        self.anchor_text = anchor_text

    def __repr__(self):
        return f"<ExtractedLink url='{self.target_url}' anchor='{self.anchor_text[:20]}'>"


class PageContent:
    """Struktur data hasil ekstraksi halaman web."""

    def __init__(self, title: str = None, links: list = None):
        self.title = title
        self.links = links or []

    def __repr__(self):
        return f"<PageContent title='{self.title}' links_count={len(self.links)}>"


class Extractor:
    """Parser HTML menggunakan BeautifulSoup4 untuk mengekstraksi judul dan hyperlink."""

    def __init__(self):
        pass

    def extract(self, html: str, base_url: str) -> PageContent:
        """
        Mengekstraksi judul dan hyperlink dari dokumen HTML.
        
        Args:
            html (str): String HTML dokumen.
            base_url (str): URL sumber halaman untuk resolusi relative hyperlink.
            
        Returns:
            PageContent: Objek berisi judul dan daftar ExtractedLink unik.
        """
        if not html or not isinstance(html, str):
            return PageContent()

        try:
            # Gunakan html.parser (standar Python) untuk keandalan maksimal
            soup = BeautifulSoup(html, 'html.parser')
        except Exception as e:
            logger.error(f"Gagal melakukan parsing HTML untuk {base_url}: {e}")
            return PageContent()

        # 1. Ekstrak Judul Halaman
        title = None
        title_tag = soup.find('title')
        if title_tag and title_tag.string:
            title = re.sub(r'\s+', ' ', title_tag.string).strip()
            # Batasi panjang judul agar pas dengan kolom database
            if len(title) > 500:
                title = title[:497] + "..."

        # Jika title kosong, coba ambil dari tag h1 pertama
        if not title:
            h1_tag = soup.find('h1')
            if h1_tag:
                title = re.sub(r'\s+', ' ', h1_tag.get_text()).strip()
                if len(title) > 500:
                    title = title[:497] + "..."

        # 2. Ekstrak Seluruh Hyperlink (a href)
        unique_links = {}  # target_url_hash -> ExtractedLink

        # Periksa apakah ada tag <base href="...">
        doc_base_url = base_url
        base_tag = soup.find('base', href=True)
        if base_tag:
            custom_base = base_tag['href'].strip()
            if custom_base:
                doc_base_url = normalize_url(custom_base, base_url) or base_url

        for a_tag in soup.find_all('a', href=True):
            raw_href = a_tag['href'].strip()
            if not raw_href or raw_href.startswith('#'):
                continue

            # Abaikan skema non-web
            if raw_href.lower().startswith(('javascript:', 'mailto:', 'tel:', 'data:', 'ftp:')):
                continue

            # Normalisasi dan resolusi relative URL
            normalized_target = normalize_url(raw_href, doc_base_url)
            if not normalized_target:
                continue

            # Filter ekstensi file non-HTML (gambar, zip, pdf, dll.)
            if not is_html_target(normalized_target):
                continue

            target_hash = get_url_hash(normalized_target)

            # Ekstrak anchor text
            anchor_text = a_tag.get_text(separator=' ', strip=True)
            anchor_text = re.sub(r'\s+', ' ', anchor_text).strip()
            if len(anchor_text) > 255:
                anchor_text = anchor_text[:252] + "..."

            # Hindari duplikasi hyperlink dari halaman yang sama ke target yang sama
            if target_hash not in unique_links:
                unique_links[target_hash] = ExtractedLink(
                    target_url=normalized_target,
                    target_url_hash=target_hash,
                    domain=get_domain(normalized_target),
                    anchor_text=anchor_text
                )
            elif not unique_links[target_hash].anchor_text and anchor_text:
                # Perbarui anchor text jika sebelumnya kosong
                unique_links[target_hash].anchor_text = anchor_text

        return PageContent(
            title=title,
            links=list(unique_links.values())
        )

