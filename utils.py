import os
import av
from mutagen.mp4 import MP4, MP4StreamInfoError


def ms_to_timestamp(ms: int) -> str:
    """Convert milliseconds to HH:MM:SS or MM:SS."""
    seconds = max(0, ms // 1000)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def timestamp_to_ms(timestamp: str) -> int:
    """Convert HH:MM:SS or MM:SS back to milliseconds."""
    parts = timestamp.strip().split(":")
    if len(parts) not in (2, 3):
        raise ValueError(f"Invalid time format: {timestamp!r}")

    values = [int(part) for part in parts]
    if len(values) == 2:
        hours = 0
        minutes, seconds = values
    else:
        hours, minutes, seconds = values

    if hours < 0 or minutes < 0 or seconds < 0:
        raise ValueError(f"Time components cannot be negative: {timestamp!r}")
    if minutes >= 60 or seconds >= 60:
        raise ValueError(f"Minutes and seconds must be less than 60: {timestamp!r}")

    total_seconds = hours * 3600 + minutes * 60 + seconds
    return total_seconds * 1000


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
