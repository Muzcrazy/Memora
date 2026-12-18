from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx
import trafilatura
from bs4 import BeautifulSoup

from app.config import settings
from app.security import UnsafeURLError, assert_safe_redirect_target

USER_AGENT = "Memora/0.1 (+local-first-memory; Mozilla/5.0)"


@dataclass
class ExtractionResult:
    raw_title: Optional[str] = None
    description: Optional[str] = None
    main_text: Optional[str] = None
    author: Optional[str] = None
    site_name: Optional[str] = None
    canonical_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    thumbnail_bytes: Optional[bytes] = None
    thumbnail_ext: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    extraction_status: str = "completed"  # completed | partial | failed
    error_message: Optional[str] = None


async def safe_fetch_bytes(
    url: str,
    *,
    headers: Optional[Dict[str, str]] = None,
    timeout: Optional[float] = None,
    max_bytes: Optional[int] = None,
) -> tuple[str, int, Dict[str, str], bytes]:
    """Fetch a URL safely with SSRF redirect revalidation, timeout, and size limits."""
    req_timeout = timeout or settings.fetch_timeout_seconds
    limit = max_bytes or settings.max_fetch_bytes
    current_url = assert_safe_redirect_target(url)

    merged_headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"}
    if headers:
        merged_headers.update(headers)

    async with httpx.AsyncClient(follow_redirects=False, timeout=req_timeout) as client:
        for _ in range(settings.max_redirects + 1):
            current_url = assert_safe_redirect_target(current_url)
            async with client.stream("GET", current_url, headers=merged_headers) as resp:
                if resp.status_code in {301, 302, 303, 307, 308} and "location" in resp.headers:
                    next_url = urljoin(current_url, resp.headers["location"])
                    current_url = assert_safe_redirect_target(next_url)
                    continue

                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.aiter_bytes(chunk_size=16384):
                    total += len(chunk)
                    if total > limit:
                        chunks.append(chunk[: max(0, limit - (total - len(chunk)))])
                        break
                    chunks.append(chunk)

                body = b"".join(chunks)
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                return current_url, resp.status_code, resp_headers, body

    raise UnsafeURLError("Too many redirects while fetching URL.")


def _fallback_title_from_url(url: str) -> str:
    parsed = urlparse(url)
    path = parsed.path.strip("/")
    if path:
        tail = path.split("/")[-1].replace("-", " ").replace("_", " ")
        return f"{parsed.hostname}: {tail[:120]}"
    return parsed.hostname or url


def _extract_html_meta(html: str, base_url: str) -> ExtractionResult:
    soup = BeautifulSoup(html, "lxml")

    def meta_content(*names: str) -> Optional[str]:
        for name in names:
            tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
            if tag and tag.get("content"):
                val = str(tag["content"]).strip()
                if val:
                    return val
        return None

    title = meta_content("og:title", "twitter:title")
    if not title and soup.title and soup.title.string:
        title = soup.title.string.strip()

    description = meta_content("og:description", "twitter:description", "description")
    author = meta_content("author", "article:author")
    site_name = meta_content("og:site_name")
    thumbnail = meta_content("og:image", "twitter:image")
    if thumbnail:
        thumbnail = urljoin(base_url, thumbnail)

    canonical = None
    canon_tag = soup.find("link", rel="canonical")
    if canon_tag and canon_tag.get("href"):
        canonical = urljoin(base_url, str(canon_tag["href"]).strip())

    main_text = None
    try:
        main_text = trafilatura.extract(html, include_comments=False, include_tables=True)
    except Exception:
        main_text = None

    if not main_text and soup.body:
        text = soup.body.get_text(" ", strip=True)
        main_text = re.sub(r"\s+", " ", text)[:8000] if text else None
    elif main_text:
        main_text = main_text[:12000]

    return ExtractionResult(
        raw_title=title[:500] if title else None,
        description=description[:2000] if description else None,
        main_text=main_text,
        author=author[:255] if author else None,
        site_name=site_name[:255] if site_name else None,
        canonical_url=canonical,
        thumbnail_url=thumbnail,
        extraction_status="completed",
    )


BLOCKED_IMAGE_DOMAINS_OR_SUBSTRINGS = (
    "avatars.githubusercontent.com",
    "contrib.rocks",
    "gravatar.com",
    "opencollective.com",
    "img.shields.io",
    "shields.io",
    "badgen.net",
    "codecov.io",
    "coveralls.io",
    "travis-ci.org",
    "travis-ci.com",
    "david-dm.org",
    "buymeacoffee.com",
    "ko-fi.com",
    "komarev.com",
    "visitor-badge",
    "badge",
    "/workflows/",
    "/actions/",
    "1x1",
    "pixel",
    "favicon",
)

PROJECT_IMAGE_KEYWORDS = (
    "screenshot",
    "banner",
    "hero",
    "preview",
    "demo",
    "cover",
    "architecture",
    "ui",
    "showcase",
    "overview",
)


def _is_noise_image_url(url: str, alt: str = "") -> bool:
    combined = f"{url} {alt}".lower()
    if any(marker in combined for marker in BLOCKED_IMAGE_DOMAINS_OR_SUBSTRINGS):
        return True
    if "avatar" in combined or "contributor" in combined or "sponsor" in combined:
        return True
    return False


def _resolve_github_image_url(raw_src: str, owner: str, repo: str, default_branch: str) -> Optional[str]:
    src = raw_src.strip().strip('"').strip("'")
    if not src or src.startswith("data:"):
        return None
    if src.startswith("http://") or src.startswith("https://"):
        # Convert github.com/owner/repo/blob/branch/path -> raw.githubusercontent.com
        m = re.match(r"https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)", src)
        if m:
            return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/{m.group(3)}/{m.group(4)}"
        return src
    if src.startswith("//"):
        return f"https:{src}"
    rel = src.lstrip("/")
    if rel.startswith("./"):
        rel = rel[2:]
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{default_branch}/{rel}"


def extract_readme_image_candidates(
    readme_text: str, owner: str, repo: str, default_branch: str
) -> List[str]:
    if not readme_text:
        return []

    raw_candidates: List[Tuple[int, str]] = []
    seen: set[str] = set()

    # Markdown: ![alt](url "optional title")
    for m in re.finditer(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)", readme_text):
        alt, src = m.group(1), m.group(2)
        resolved = _resolve_github_image_url(src, owner, repo, default_branch)
        if not resolved or resolved in seen or _is_noise_image_url(resolved, alt):
            continue
        seen.add(resolved)
        low = f"{resolved} {alt}".lower()
        score = 0
        if any(ext in low for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")):
            score += 3
        if any(kw in low for kw in PROJECT_IMAGE_KEYWORDS):
            score += 4
        if low.endswith(".svg"):
            score -= 1
        raw_candidates.append((score, resolved))

    # HTML: <img ... src="..." ...>
    soup = BeautifulSoup(readme_text, "lxml")
    for img in soup.find_all("img"):
        src = str(img.get("src") or "").strip()
        alt = str(img.get("alt") or "").strip()
        resolved = _resolve_github_image_url(src, owner, repo, default_branch)
        if not resolved or resolved in seen or _is_noise_image_url(resolved, alt):
            continue
        seen.add(resolved)
        low = f"{resolved} {alt}".lower()
        score = 0
        if any(ext in low for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")):
            score += 3
        if any(kw in low for kw in PROJECT_IMAGE_KEYWORDS):
            score += 4
        if low.endswith(".svg"):
            score -= 1
        raw_candidates.append((score, resolved))

    raw_candidates.sort(key=lambda pair: pair[0], reverse=True)
    return [url for _, url in raw_candidates[:8]]


async def validate_and_fetch_image(url: str) -> Optional[Tuple[bytes, str]]:
    """Safely fetch & validate a thumbnail image (SSRF checks, MIME type, size limit)."""
    try:
        _final_url, status, headers, body = await safe_fetch_bytes(
            url,
            headers={"Accept": "image/avif,image/webp,image/png,image/jpeg,image/svg+xml,image/*;q=0.8"},
            timeout=8.0,
            max_bytes=3 * 1024 * 1024,
        )
        if status != 200 or not body:
            return None
        ctype = headers.get("content-type", "").split(";")[0].strip().lower()
        if not ctype.startswith("image/"):
            return None
        if "svg" not in ctype and len(body) < 1200:
            return None
        ext_map = {
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/webp": ".webp",
            "image/gif": ".gif",
            "image/svg+xml": ".svg",
        }
        ext = ext_map.get(ctype, ".png")
        return body, ext
    except Exception:
        return None


async def _extract_github(url: str) -> ExtractionResult:
    parsed = urlparse(url)
    parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(parts) >= 2 and parsed.hostname in {"github.com", "www.github.com"}:
        owner, repo = parts[0], parts[1].removesuffix(".git")
        api_url = f"https://api.github.com/repos/{owner}/{repo}"
        try:
            _, status, _, body = await safe_fetch_bytes(
                api_url,
                headers={"Accept": "application/vnd.github+json"},
            )
            if status == 200:
                data = json.loads(body.decode("utf-8", errors="replace"))
                topics = data.get("topics") or []
                lang = data.get("language")
                desc = data.get("description") or ""
                stars = data.get("stargazers_count", 0)
                forks = data.get("forks_count", 0)
                default_branch = data.get("default_branch") or "main"

                readme_text = ""
                try:
                    readme_url = f"https://api.github.com/repos/{owner}/{repo}/readme"
                    _, r_status, _, r_body = await safe_fetch_bytes(
                        readme_url,
                        headers={"Accept": "application/vnd.github.raw+json"},
                        max_bytes=256 * 1024,
                    )
                    if r_status == 200:
                        readme_text = r_body.decode("utf-8", errors="replace")[:16000]
                except Exception:
                    pass

                # Priority 1: Relevant image embedded in README
                chosen_thumb_url: Optional[str] = None
                chosen_thumb_bytes: Optional[bytes] = None
                chosen_thumb_ext: Optional[str] = None
                for cand_url in extract_readme_image_candidates(readme_text, owner, repo, default_branch):
                    fetched = await validate_and_fetch_image(cand_url)
                    if fetched:
                        chosen_thumb_bytes, chosen_thumb_ext = fetched
                        chosen_thumb_url = cand_url
                        break

                # Priority 2: Repository-specific GitHub social preview / Open Graph image (never owner avatar)
                if not chosen_thumb_bytes:
                    try:
                        repo_html_url = data.get("html_url") or f"https://github.com/{owner}/{repo}"
                        final_u, h_status, _, h_body = await safe_fetch_bytes(repo_html_url)
                        if h_status == 200:
                            html_meta = _extract_html_meta(h_body.decode("utf-8", errors="replace"), final_u)
                            og_img = html_meta.thumbnail_url
                            if og_img and not _is_noise_image_url(og_img):
                                fetched = await validate_and_fetch_image(og_img)
                                if fetched:
                                    chosen_thumb_bytes, chosen_thumb_ext = fetched
                                    chosen_thumb_url = og_img
                    except Exception:
                        pass

                return ExtractionResult(
                    raw_title=data.get("full_name") or f"{owner}/{repo}",
                    description=desc[:2000] if desc else None,
                    main_text=(readme_text[:10000] if readme_text else desc),
                    author=owner,
                    site_name="GitHub",
                    canonical_url=data.get("html_url") or url,
                    thumbnail_url=chosen_thumb_url,
                    thumbnail_bytes=chosen_thumb_bytes,
                    thumbnail_ext=chosen_thumb_ext,
                    metadata={
                        "stars": stars,
                        "forks": forks,
                        "language": lang,
                        "topics": topics,
                        "default_branch": default_branch,
                        "open_issues": data.get("open_issues_count"),
                        "license": (data.get("license") or {}).get("spdx_id"),
                    },
                    extraction_status="completed",
                )
        except UnsafeURLError:
            raise
        except Exception:
            pass

    # Fallback to HTML meta extraction for GitHub (still rejecting owner avatars)
    final_url, status, _, body = await safe_fetch_bytes(url)
    if status >= 400:
        return ExtractionResult(
            raw_title=_fallback_title_from_url(url),
            site_name="GitHub",
            extraction_status="partial",
            error_message=f"GitHub returned HTTP {status}",
        )
    res = _extract_html_meta(body.decode("utf-8", errors="replace"), final_url)
    res.site_name = res.site_name or "GitHub"
    if res.thumbnail_url and _is_noise_image_url(res.thumbnail_url):
        res.thumbnail_url = None
    return res


async def _extract_youtube(url: str) -> ExtractionResult:
    oembed_url = f"https://www.youtube.com/oembed?url={url}&format=json"
    result = ExtractionResult(site_name="YouTube", extraction_status="partial")
    try:
        _, status, _, body = await safe_fetch_bytes(oembed_url)
        if status == 200:
            data = json.loads(body.decode("utf-8", errors="replace"))
            result.raw_title = data.get("title")
            result.author = data.get("author_name")
            result.thumbnail_url = data.get("thumbnail_url")
            result.metadata = {
                "author_url": data.get("author_url"),
                "provider_name": data.get("provider_name", "YouTube"),
            }
            result.extraction_status = "completed"
    except UnsafeURLError:
        raise
    except Exception:
        pass

    try:
        final_url, status, _, body = await safe_fetch_bytes(url)
        if status == 200:
            html_res = _extract_html_meta(body.decode("utf-8", errors="replace"), final_url)
            result.raw_title = result.raw_title or html_res.raw_title
            result.description = html_res.description
            result.main_text = html_res.description or html_res.main_text
            result.thumbnail_url = result.thumbnail_url or html_res.thumbnail_url
            result.canonical_url = html_res.canonical_url or final_url
            result.extraction_status = "completed"
    except UnsafeURLError:
        raise
    except Exception as exc:
        if not result.raw_title:
            result.raw_title = _fallback_title_from_url(url)
            result.error_message = str(exc)

    return result


async def _extract_social_with_fallback(url: str, platform_name: str) -> ExtractionResult:
    """Instagram and LinkedIn frequently block automated scraping; degrade gracefully without failing capture."""
    try:
        final_url, status, _, body = await safe_fetch_bytes(url)
        if status < 400:
            html = body.decode("utf-8", errors="replace")
            res = _extract_html_meta(html, final_url)
            res.site_name = res.site_name or platform_name
            # Detect login wall pages
            lower_title = (res.raw_title or "").lower()
            if any(marker in lower_title for marker in ["login", "sign in", "log in", "authwall"]):
                res.extraction_status = "partial"
                res.error_message = f"{platform_name} requires authentication for full content extraction. Saved URL and user note safely."
                if not res.raw_title or "login" in lower_title:
                    res.raw_title = _fallback_title_from_url(url)
                return res
            if res.raw_title or res.description:
                res.extraction_status = "completed"
                return res
    except UnsafeURLError:
        raise
    except Exception as exc:
        return ExtractionResult(
            raw_title=_fallback_title_from_url(url),
            site_name=platform_name,
            extraction_status="partial",
            error_message=f"Automatic {platform_name} preview unavailable ({exc}). Saved URL and user note safely.",
        )

    return ExtractionResult(
        raw_title=_fallback_title_from_url(url),
        site_name=platform_name,
        extraction_status="partial",
        error_message=f"{platform_name} restricted automated access. Saved URL and user note safely.",
    )


async def extract_url_metadata(url: str, platform: str) -> ExtractionResult:
    try:
        if platform == "github":
            return await _extract_github(url)
        if platform == "youtube":
            return await _extract_youtube(url)
        if platform == "instagram":
            return await _extract_social_with_fallback(url, "Instagram")
        if platform == "linkedin":
            return await _extract_social_with_fallback(url, "LinkedIn")

        final_url, status, resp_headers, body = await safe_fetch_bytes(url)
        if status >= 400:
            return ExtractionResult(
                raw_title=_fallback_title_from_url(url),
                extraction_status="partial",
                error_message=f"Remote server returned HTTP {status}. Saved URL and note safely.",
            )

        content_type = resp_headers.get("content-type", "")
        if "text/html" not in content_type and "application/xhtml" not in content_type:
            return ExtractionResult(
                raw_title=_fallback_title_from_url(url),
                canonical_url=final_url,
                metadata={"content_type": content_type},
                extraction_status="partial",
                error_message=f"Non-HTML content ({content_type or 'unknown'}). Saved URL safely.",
            )

        html = body.decode("utf-8", errors="replace")
        res = _extract_html_meta(html, final_url)
        if not res.raw_title:
            res.raw_title = _fallback_title_from_url(final_url)
        return res
    except UnsafeURLError as exc:
        return ExtractionResult(
            raw_title=_fallback_title_from_url(url),
            extraction_status="failed",
            error_message=f"Blocked unsafe URL target: {exc}",
        )
    except Exception as exc:
        return ExtractionResult(
            raw_title=_fallback_title_from_url(url),
            extraction_status="failed",
            error_message=f"Extraction error: {exc}",
        )
