"""Mode-specific media selection rules shared by preview and analysis dialogs."""
from pathlib import Path

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp")
VIDEO_EXTENSIONS = (".avi", ".mp4", ".mkv", ".mov")
MODE_MEDIA = {"WCA": "image", "HIS": "video", "DROP": "video", "SPRAY_IMPACT": "video"}


def media_kind(path):
    if not isinstance(path, (str, Path)) or not path:
        return None
    suffix = Path(path).suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        return "image"
    if suffix in VIDEO_EXTENSIONS:
        return "video"
    return None


def required_media_kind(mode):
    return MODE_MEDIA.get(mode)


def media_filetypes(required=None):
    images = ("Images", " ".join(f"*{ext}" for ext in IMAGE_EXTENSIONS))
    videos = ("Videos", " ".join(f"*{ext}" for ext in VIDEO_EXTENSIONS))
    if required == "image":
        return [images]
    if required == "video":
        return [videos]
    return [videos, images]


def select_media_title(required=None):
    return {"image": "Select Image", "video": "Select Video"}.get(required, "Select Media")
