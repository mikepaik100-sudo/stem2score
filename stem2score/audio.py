"""오디오 형식 변환. ffmpeg는 시스템에 설치돼 있으면 그것을, 없으면 imageio-ffmpeg에 포함된 것을 쓴다."""
import hashlib
import shutil
import subprocess
from pathlib import Path


def ffmpeg_exe() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def to_wav(src: Path, out_dir: Path, sr: int = 44100) -> Path:
    """MP3/M4A/WAV 등 어떤 입력이든 44.1kHz 스테레오 WAV로 바꾼다 (같은 파일은 캐시)."""
    h = hashlib.sha1()
    with open(src, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    out_dir.mkdir(parents=True, exist_ok=True)
    dst = out_dir / f"{h.hexdigest()[:16]}.wav"
    if dst.exists():
        return dst
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
           "-vn", "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(dst)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not dst.exists():
        raise RuntimeError(f"오디오 변환 실패 (ffmpeg): {r.stderr.strip()[-500:]}")
    return dst
