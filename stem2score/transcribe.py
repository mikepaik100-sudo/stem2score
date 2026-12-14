"""오디오 → 음표 이벤트 (Spotify Basic Pitch, ONNX) + 템포/박 추정 (librosa)."""
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from .instruments import InstrumentSpec


@dataclass
class NoteEvent:
    start: float   # 초
    end: float
    pitch: int     # MIDI 번호 (실음)
    velocity: float


def transcribe(audio_path: Path, spec: InstrumentSpec, sensitivity: float = 0.0
               ) -> Tuple[List[NoteEvent], "pretty_midi.PrettyMIDI"]:
    """sensitivity: -0.2(보수적, 음 적게) ~ +0.2(민감, 음 많이)."""
    from basic_pitch import ICASSP_2022_MODEL_PATH
    from basic_pitch.inference import predict

    onset = float(np.clip(spec.onset_threshold - sensitivity, 0.1, 0.9))
    frame = float(np.clip(spec.frame_threshold - sensitivity * 0.5, 0.1, 0.9))
    _, midi, events = predict(
        str(audio_path),
        ICASSP_2022_MODEL_PATH,
        onset_threshold=onset,
        frame_threshold=frame,
        minimum_note_length=spec.min_note_ms,
        minimum_frequency=spec.min_hz,
        maximum_frequency=spec.max_hz,
        melodia_trick=True,
    )
    notes = [NoteEvent(float(s), float(e), int(p), float(a)) for s, e, p, a, _ in events]
    if notes:
        # 배음·잔향 때문에 생기는 여린 유령 음 제거 (전체 세기 중앙값 대비)
        med = float(np.median([n.velocity for n in notes]))
        floor = med * float(np.clip(0.55 - sensitivity, 0.2, 0.8))
        notes = [n for n in notes if n.velocity >= floor]
    notes.sort(key=lambda n: (n.start, n.pitch))
    return notes, midi


def estimate_beats(audio_path: Path, bpm_override: Optional[float] = None) -> Tuple[float, float]:
    """(BPM, 첫 박 위치[초]) 추정. 반드시 원곡 믹스(박이 분명한 쪽)를 넣는 것이 좋다."""
    import librosa

    y, sr = librosa.load(str(audio_path), sr=22050, mono=True, duration=240)
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, units="time")
    tempo = float(np.atleast_1d(tempo)[0]) if np.size(tempo) else 120.0
    if bpm_override and bpm_override > 0:
        tempo = float(bpm_override)
    else:
        # 추정 템포가 절반/두 배로 잡히는 경우가 흔하므로 읽기 좋은 범위로 접는다
        while tempo < 65:
            tempo *= 2
        while tempo > 180:
            tempo /= 2
    period = 60.0 / tempo
    first_beat = float(beats[0]) if len(beats) else 0.0
    return tempo, first_beat % period


# Krumhansl-Kessler 조성 프로파일
_MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
_NAMES = ["C", "C#", "D", "E-", "E", "F", "F#", "G", "A-", "A", "B-", "B"]


def estimate_key(audio_path: Path) -> str:
    """원곡 믹스의 크로마로 조성 추정. music21 형식 문자열 반환 (예: 'G', 'e', 'B-')."""
    import librosa

    y, sr = librosa.load(str(audio_path), sr=22050, mono=True, duration=240)
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr).mean(axis=1)
    best, best_r = "C", -2.0
    for tonic in range(12):
        for prof, minor in ((_MAJ, False), (_MIN, True)):
            r = np.corrcoef(chroma, np.roll(prof, tonic))[0, 1]
            if r > best_r:
                best_r = r
                name = _NAMES[tonic]
                best = name.lower() if minor else name
    return best
