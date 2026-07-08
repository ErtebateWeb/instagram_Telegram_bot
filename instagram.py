"""
Instagram Media Downloader (mobile API + oembed + yt-dlp)
===========================================================
Supports: photos, videos, reels, carousels.

Usage:
    downloader = InstagramDownloader()
    result = downloader.download("https://www.instagram.com/p/ABC123/")
"""

import os
import re
import shutil
import tempfile
import hashlib
import requests
import yt_dlp
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class MediaInfo:
    media_type: str
    caption: str
    author: str
    shortcode: str
    url: str
    files: list[str] = field(default_factory=list)
    is_video: bool = False
    like_count: int = 0
    comment_count: int = 0
    view_count: int = 0


def _shortcode_to_id(shortcode: str) -> int:
    """Convert Instagram shortcode to media_id (base64-64 decoding)."""
    code = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'
    mid = 0
    for c in shortcode:
        mid = mid * 64 + code.index(c)
    return mid


class InstagramDownloader:

    POST_PATTERN = re.compile(
        r'instagram\.com/(?:[A-Za-z0-9_.]+/)?(?:p|tv|reel)/([A-Za-z0-9_-]+)'
    )
    STORY_PATTERN = re.compile(
        r'instagram\.com/stories/([A-Za-z0-9_.]+)/(\d+)?'
    )

    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Referer': 'https://www.instagram.com/',
        'X-IG-App-ID': '936619743392459',
    }

    # Headers for Instagram's mobile private API
    MOBILE_API_HEADERS = {
        'User-Agent': 'Instagram 10.3.2 (iPhone9,3; iOS 10_0_1; en_US; en-US; scale=2.00; 750x1334) AppleWebKit/420+',
        'Accept': '*/*',
        'Accept-Language': 'en-US;q=1',
        'X-IG-App-ID': '936619743392459',
        'X-IG-Capabilities': '3brTvx4=',
        'X-IG-Connection-Type': 'WIFI',
        'X-IG-Bandwidth-Speed-KBPS': '10000',
        'X-IG-Bandwidth-TotalBytes-B': '100000000',
    }

    def __init__(self, download_dir: str = "./downloads", cookie_file: str = ""):
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.cookie_file = cookie_file
        self._cookies_loaded = False

        # Session for regular HTTP requests
        self.session = requests.Session()
        self.session.headers.update(self.HEADERS)

        # Session for mobile API calls
        self.api_session = requests.Session()
        self.api_session.headers.update(self.MOBILE_API_HEADERS)

        if cookie_file and os.path.exists(cookie_file):
            self._load_cookies(cookie_file)

    def _load_cookies(self, cookie_file: str):
        try:
            with open(cookie_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    parts = line.split('\t')
                    if len(parts) >= 7 and 'instagram.com' in parts[0]:
                        self.session.cookies.set(parts[5], parts[6], domain=parts[0])
                        self.api_session.cookies.set(parts[5], parts[6], domain=parts[0])
            self._cookies_loaded = True
            print(f"[+] Loaded cookies from {cookie_file}")
        except Exception as e:
            print(f"[!] Failed to load cookies: {e}")

    def parse_url(self, url: str) -> dict:
        url = url.strip()
        if "/reel/" in url:
            return {"type": "reel", "shortcode": self._extract_shortcode(url), "url": url}
        if "/p/" in url or "/tv/" in url:
            return {"type": "post", "shortcode": self._extract_shortcode(url), "url": url}
        if self.STORY_PATTERN.search(url):
            return {"type": "story", "shortcode": None, "url": url}
        return {"type": "unknown", "shortcode": None, "url": url}

    def _extract_shortcode(self, url: str) -> Optional[str]:
        match = self.POST_PATTERN.search(url)
        return match.group(1) if match else None

    def _is_video_url(self, url: str) -> bool:
        return "/reel/" in url or "/tv/" in url

    def _normalize_url(self, url: str) -> str:
        sc = self._extract_shortcode(url)
        if sc:
            if "/reel/" in url:
                return f"https://www.instagram.com/reel/{sc}/"
            elif "/tv/" in url:
                return f"https://www.instagram.com/tv/{sc}/"
            else:
                return f"https://www.instagram.com/p/{sc}/"
        return url

    def download_from_url(self, url: str) -> MediaInfo:
        parsed = self.parse_url(url)
        if parsed["type"] in ("post", "reel", "story"):
            return self._download_media(url, parsed["type"])
        else:
            raise ValueError(f"Could not parse URL: {url}")

    def _download_media(self, url: str, media_type: str) -> MediaInfo:
        shortcode = self._extract_shortcode(url) or 'unknown'
        normalized_url = self._normalize_url(url)

        # For reels/IGTV, use yt-dlp
        if media_type == "reel" or self._is_video_url(url):
            print(f"[*] Video detected, using yt-dlp...")
            return self._download_via_ytdlp(normalized_url, shortcode)

        # For posts, try mobile API first (gets all carousel images)
        if self._cookies_loaded:
            print(f"[*] Using mobile API...")
            try:
                return self._download_via_api(shortcode)
            except Exception as e:
                print(f"[!] Mobile API failed: {e}")
        else:
            print(f"[!] No cookies loaded, skipping mobile API")

        # Fallback to oembed (single image)
        print(f"[*] Trying oembed fallback...")
        try:
            return self._download_via_oembed(normalized_url, shortcode)
        except Exception as e:
            print(f"[!] oembed failed: {e}")

        raise ValueError("Could not download media.")

    def _download_via_api(self, shortcode: str) -> MediaInfo:
        """
        Download media using Instagram's internal mobile API.
        Works for single images, carousels, and videos (when cookies are valid).
        """
        media_id = _shortcode_to_id(shortcode)
        api_url = f'https://i.instagram.com/api/v1/media/{media_id}/info/'

        # Add CSRF token from cookies
        csrf = self.api_session.cookies.get('csrftoken', domain='instagram.com')
        if csrf:
            self.api_session.headers.update({'X-CSRFToken': csrf})

        response = self.api_session.get(api_url, timeout=30)
        response.raise_for_status()

        data = response.json()

        if data.get('status') != 'ok' or not data.get('items'):
            raise ValueError(f"API returned error: {data.get('message', 'unknown')}")

        item = data['items'][0]
        media_type_code = item.get('media_type', 1)  # 1=photo, 2=video, 8=carousel

        # Extract caption
        caption = ''
        if item.get('caption'):
            caption = item['caption'].get('text', '')

        # Extract author
        author = ''
        if item.get('user'):
            author = item['user'].get('username', '')

        is_carousel = media_type_code == 8 or 'carousel_media' in item

        temp_dir = tempfile.mkdtemp(prefix="ig_api_")
        downloaded_files = []
        seen_hashes = set()

        try:
            if is_carousel:
                # Process carousel items
                carousel_items = item.get('carousel_media', [])
                print(f"[*] Found {len(carousel_items)} carousel items via API")

                for idx, child in enumerate(carousel_items):
                    child_type = child.get('media_type', 1)  # 1=image, 2=video

                    if child_type == 2:
                        # Video in carousel
                        video_versions = child.get('video_versions', [])
                        if video_versions:
                            video_url = video_versions[0]['url']
                            ext = '.mp4'
                            filename = f"{shortcode}_{idx+1}{ext}"
                            output_path = os.path.join(temp_dir, filename)
                            self._download_file(video_url, output_path)
                            if os.path.getsize(output_path) > 1000:
                                downloaded_files.append(output_path)
                                print(f"[+] Downloaded video {idx+1}")
                    else:
                        # Image in carousel
                        candidates = child.get('image_versions2', {}).get('candidates', [])
                        if candidates:
                            # Pick the highest resolution
                            img_url = max(candidates, key=lambda c: c.get('width', 0) * c.get('height', 0))['url']
                            ext = '.jpg'
                            filename = f"{shortcode}_{idx+1}{ext}"
                            output_path = os.path.join(temp_dir, filename)
                            self._download_file(img_url, output_path)
                            if os.path.getsize(output_path) > 1000:
                                # Dedup by hash
                                with open(output_path, 'rb') as f:
                                    file_hash = hashlib.md5(f.read()).hexdigest()
                                if file_hash not in seen_hashes:
                                    seen_hashes.add(file_hash)
                                    downloaded_files.append(output_path)
                                    print(f"[+] Downloaded image {idx+1}")
                                else:
                                    os.remove(output_path)
            else:
                # Single media (photo or video)
                if media_type_code == 2:
                    # Single video
                    video_versions = item.get('video_versions', [])
                    if video_versions:
                        video_url = video_versions[0]['url']
                        filename = f"{shortcode}.mp4"
                        output_path = os.path.join(temp_dir, filename)
                        self._download_file(video_url, output_path)
                        if os.path.getsize(output_path) > 1000:
                            downloaded_files.append(output_path)
                else:
                    # Single image
                    candidates = item.get('image_versions2', {}).get('candidates', [])
                    if candidates:
                        img_url = max(candidates, key=lambda c: c.get('width', 0) * c.get('height', 0))['url']
                        filename = f"{shortcode}.jpg"
                        output_path = os.path.join(temp_dir, filename)
                        self._download_file(img_url, output_path)
                        if os.path.getsize(output_path) > 1000:
                            downloaded_files.append(output_path)

            if not downloaded_files:
                raise ValueError("Failed to download any media")

            # Move to permanent directory
            post_dir = self.download_dir / shortcode
            post_dir.mkdir(parents=True, exist_ok=True)

            permanent_files = []
            for fpath in downloaded_files:
                fname = os.path.basename(fpath)
                dest = post_dir / fname
                shutil.move(fpath, str(dest))
                permanent_files.append(str(dest))

            # Determine media type
            is_video = any(f.lower().endswith(('.mp4', '.webm', '.mkv', '.avi')) for f in permanent_files)
            if is_carousel:
                mtype = "carousel"
            elif is_video:
                mtype = "video"
            else:
                mtype = "photo"

            return MediaInfo(
                media_type=mtype,
                caption=caption,
                author=author,
                shortcode=shortcode,
                url=f"https://www.instagram.com/p/{shortcode}/",
                files=permanent_files,
                is_video=is_video,
                like_count=item.get('like_count', 0),
                comment_count=item.get('comment_count', 0),
            )

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def _download_file(self, url: str, output_path: str):
        """Download a file from URL to the given path."""
        r = self.session.get(url, stream=True, timeout=30)
        r.raise_for_status()
        with open(output_path, 'wb') as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)

    def _download_via_oembed(self, url: str, shortcode: str) -> MediaInfo:
        """Fallback: single image via oembed."""
        temp_dir = tempfile.mkdtemp(prefix="ig_oembed_")

        try:
            oembed_url = f"https://www.instagram.com/api/v1/oembed/?url={url}"
            response = self.session.get(oembed_url, timeout=30)
            response.raise_for_status()

            data = response.json()
            thumbnail_url = data.get('thumbnail_url', '')
            author = data.get('author_name', '')
            title = data.get('title', '')

            if not thumbnail_url:
                raise ValueError("No thumbnail URL")

            hd_url = thumbnail_url.replace('p640x640', 'p1080x1080')

            filename = f"{shortcode}.jpg"
            output_path = os.path.join(temp_dir, filename)

            for try_url in [hd_url, thumbnail_url]:
                try:
                    r = self.session.get(try_url, stream=True, timeout=30)
                    r.raise_for_status()
                    with open(output_path, 'wb') as f:
                        for chunk in r.iter_content(chunk_size=8192):
                            f.write(chunk)
                    if os.path.getsize(output_path) > 1000:
                        break
                except Exception:
                    continue

            post_dir = self.download_dir / shortcode
            post_dir.mkdir(parents=True, exist_ok=True)

            permanent_files = []
            fname = os.path.basename(output_path)
            dest = post_dir / fname
            shutil.move(output_path, str(dest))
            permanent_files.append(str(dest))

            return MediaInfo(
                media_type="photo",
                caption=title,
                author=author,
                shortcode=shortcode,
                url=url,
                files=permanent_files,
            )

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def _download_via_ytdlp(self, url: str, shortcode: str) -> MediaInfo:
        """Download video/reel via yt-dlp."""
        temp_dir = tempfile.mkdtemp(prefix="ig_ytdlp_")

        try:
            ydl_opts = {
                'outtmpl': os.path.join(temp_dir, '%(title)s.%(ext)s'),
                'quiet': True,
                'no_warnings': True,
                'skip_download': False,
                'http_headers': self.HEADERS.copy(),
            }

            if self.cookie_file and os.path.exists(self.cookie_file):
                ydl_opts['cookiefile'] = self.cookie_file

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])

            files = []
            for root, dirs, filenames in os.walk(temp_dir):
                for fname in filenames:
                    fpath = os.path.join(root, fname)
                    ext = os.path.splitext(fname)[1].lower()
                    if ext in {'.mp4', '.webm', '.mkv', '.avi', '.jpg', '.jpeg', '.png'}:
                        files.append(fpath)

            if not files:
                raise ValueError("No files downloaded")

            info = {}
            try:
                info_opts = ydl_opts.copy()
                info_opts['skip_download'] = True
                with yt_dlp.YoutubeDL(info_opts) as ydl:
                    info = ydl.extract_info(url, download=False) or {}
            except Exception:
                pass

            post_dir = self.download_dir / shortcode
            post_dir.mkdir(parents=True, exist_ok=True)

            permanent_files = []
            for fpath in files:
                fname = os.path.basename(fpath)
                dest = post_dir / fname
                shutil.move(fpath, str(dest))
                permanent_files.append(str(dest))

            is_video = any(f.lower().endswith(('.mp4', '.webm', '.mkv', '.avi')) for f in permanent_files)

            return MediaInfo(
                media_type="video" if is_video else "photo",
                caption=info.get('description', '') or '',
                author=info.get('uploader', '') or '',
                shortcode=shortcode,
                url=url,
                files=permanent_files,
                is_video=is_video,
            )

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def cleanup(self, shortcode: str):
        post_dir = self.download_dir / shortcode
        if post_dir.exists():
            shutil.rmtree(post_dir)
