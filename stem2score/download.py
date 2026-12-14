"""유튜브 URL → 오디오 파일 (yt-dlp + ffmpeg)."""
from pathlib import Path


def download_youtube(url: str, out_dir: Path) -> Path:
    import yt_dlp

    out_dir.mkdir(parents=True, exist_ok=True)
    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(out_dir / "%(id)s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    path = out_dir / f"{info['id']}.wav"
    if not path.exists():
        raise RuntimeError(f"다운로드한 오디오를 찾을 수 없습니다: {path}")
    return path
