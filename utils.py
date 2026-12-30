import os
import av
from mutagen.mp4 import MP4, MP4StreamInfoError


def format_time(ms: int) -> str:
    """Convert milliseconds to HH:MM:SS or MM:SS."""
    seconds = max(0, ms // 1000)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def extract_m4b_metadata(file_path: str) -> dict:
    """Safely extract audiobook tags and cover art from an M4B/M4A file."""
    info = {
        "title": os.path.basename(file_path),
        "author": "Unknown Author",
        "narrator": None,
        "series": None,
        "year": None,
        "genre": None,
        "description": None,
        "cover_bytes": None,
        "chapters": [],
    }

    try:
        audio = MP4(file_path)
    except (MP4StreamInfoError, Exception):
        return info

    tags = audio.tags or {}

    def get_tag(*keys) -> str | None:
        for key in keys:
            val = tags.get(key)
            if val:
                item = val[0]
                if isinstance(item, bytes):
                    return item.decode("utf-8", errors="ignore").strip()
                return str(item).strip()
        return None

    info["title"] = get_tag("\xa9nam") or info["title"]
    info["author"] = get_tag("\xa9ART", "aART") or info["author"]
    info["narrator"] = get_tag("\xa9wrt", "----:com.apple.iTunes:NARRATOR")
    info["series"] = get_tag(
        "\xa9alb", "----:com.apple.iTunes:SERIES", "----:com.apple.iTunes:series"
    )
    info["year"] = get_tag("\xa9day")
    info["genre"] = get_tag("\xa9gen")
    info["description"] = get_tag("ldes", "\xa9cmt", "desc")

    if "covr" in tags and tags["covr"]:
        info["cover_bytes"] = bytes(tags["covr"][0])

    # Extract chapters (handles both QuickTime 'chap' and Nero 'chpl' formats)
    try:
        with av.open(file_path) as container:
            raw_chapters = container.chapters() if callable(container.chapters) else container.chapters
            for i, ch in enumerate(raw_chapters):
                if isinstance(ch, dict):
                    start_ms = int(ch["start"] * ch["time_base"] * 1000)
                    meta_dict = ch.get("metadata") or {}
                else:
                    start_ms = int(ch.start * ch.time_base * 1000)
                    meta_dict = ch.metadata or {}
                title = (meta_dict.get("title") or f"Chapter {i + 1}").strip()
                info["chapters"].append({"title": title, "start_ms": start_ms})
    except Exception:
        pass

    return info
