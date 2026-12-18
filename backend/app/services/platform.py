from __future__ import annotations

from urllib.parse import urlparse


def detect_platform(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    path = (parsed.path or "").lower()

    if host in {"github.com", "www.github.com", "gist.github.com"} or host.endswith(".github.io"):
        if host in {"github.com", "www.github.com", "gist.github.com"}:
            return "github"

    if host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}:
        return "youtube"

    if host in {"instagram.com", "www.instagram.com", "instagr.am"}:
        return "instagram"

    if host in {"linkedin.com", "www.linkedin.com", "lnkd.in"}:
        return "linkedin"

    if (
        host.startswith("docs.")
        or host.startswith("developer.")
        or host.endswith(".readthedocs.io")
        or host in {"devdocs.io", "react.dev", "python.org", "docs.python.org", "fastapi.tiangolo.com"}
        or "/docs" in path
        or "/documentation" in path
        or "/reference" in path
    ):
        return "docs"

    if host in {
        "npmjs.com",
        "www.npmjs.com",
        "pypi.org",
        "crates.io",
        "hub.docker.com",
        "producthunt.com",
        "www.producthunt.com",
        "huggingface.co",
        "cursor.com",
        "www.cursor.com",
        "raycast.com",
        "www.raycast.com",
        "vercel.com",
        "supabase.com",
        "ollama.com",
    }:
        return "tool"

    if (
        host in {"medium.com", "dev.to", "news.ycombinator.com", "arxiv.org"}
        or host.endswith(".substack.com")
        or host.endswith(".medium.com")
        or host.startswith("blog.")
        or "/blog" in path
        or "/article" in path
    ):
        return "article"

    if host:
        return "website"

    return "other"


def default_category_for_platform(platform: str) -> str:
    mapping = {
        "github": "code-repository",
        "youtube": "video",
        "instagram": "social-post",
        "linkedin": "social-post",
        "docs": "documentation",
        "tool": "developer-tool",
        "article": "article",
        "website": "website",
        "other": "uncategorized",
    }
    return mapping.get(platform, "uncategorized")
