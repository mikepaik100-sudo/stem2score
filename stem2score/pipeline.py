"""전체 파이프라인: 입력 → (분리) → 채보 → 악보 파일들."""
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional

from music21 import key as m21key

from .audio import to_wav
from .instruments import INSTRUMENTS
from .notation import build_score, render_svg_pages, write_musicxml
from .separate import separate
from .transcribe import estimate_beats, estimate_key, transcribe

WORK_DIR = Path(__file__).resolve().parent.parent / "work"


@dataclass
class Result:
    stem_wav: Path
    midi: Optional[Path] = None
    musicxml: Optional[Path] = None
    svg_pages: List[str] = field(default_factory=list)
    bpm: float = 0.0
    key: str = ""
    n_notes: int = 0


def _slug(s: str) -> str:
    return re.sub(r"[^\w\-]+", "_", s).strip("_")[:60] or "track"


def run(source: Path, instrument_key: str, *, title: str = "", skip_separation: bool = False,
        bpm: Optional[float] = None, time_sig: str = "4/4", divisions: int = 4,
        sensitivity: float = 0.0, out_dir: Optional[Path] = None,
        log: Callable[[str, float], None] = lambda msg, frac: None) -> Result:
    spec = INSTRUMENTS[instrument_key]
    out_dir = out_dir or WORK_DIR / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    title = title or source.stem
    base = f"{_slug(title)}_{instrument_key}"

    # 0) 어떤 형식이든 WAV로 통일
    log("오디오 불러오는 중...", 0.02)
    source = to_wav(source, WORK_DIR / "inputs")

    # 1) 악기 분리
    if skip_separation:
        stem = source
    else:
        log("악기 분리 중 (Demucs, CPU에선 곡 길이의 1~2배 걸림)...", 0.05)
        stems = separate(source, WORK_DIR / "stems",
                         progress=lambda f: log("악기 분리 중...", 0.05 + 0.55 * f))
        stem = out_dir / f"{base}.wav"
        shutil.copy(stems[instrument_key], stem)
    res = Result(stem_wav=stem)
    if not spec.transcribable:
        log("드럼은 분리만 지원합니다.", 1.0)
        return res

    # 2) 템포/박 (원곡 믹스 기준)
    log("템포 추정 중...", 0.62)
    res.bpm, first_beat = estimate_beats(source, bpm)
    key_name = estimate_key(source)

    # 3) 채보
    log("채보 중 (Basic Pitch)...", 0.68)
    notes, midi = transcribe(stem, spec, sensitivity)
    res.n_notes = len(notes)
    res.midi = out_dir / f"{base}.mid"
    midi.write(str(res.midi))

    # 4) 악보
    log("악보 생성 중...", 0.85)
    score = build_score(notes, spec, res.bpm, first_beat, time_sig, divisions,
                        title=f"{title} — {spec.label}", key_name=key_name)
    res.key = m21key.Key(key_name).name
    res.musicxml = write_musicxml(score, out_dir / f"{base}.musicxml")
    res.svg_pages = render_svg_pages(res.musicxml)
    log("완료", 1.0)
    return res
