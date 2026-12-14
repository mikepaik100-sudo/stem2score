"""악기별 설정. Demucs htdemucs_6s 모델의 스템 이름을 기준으로 한다."""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class InstrumentSpec:
    key: str                 # Demucs 스템 이름
    label: str               # UI 표시 이름
    min_hz: Optional[float]  # 채보 주파수 범위
    max_hz: Optional[float]
    mono: Optional[str]      # 'highest' | 'lowest' | None(화음 허용)
    max_poly: int            # 한 시점의 최대 동시음 수
    staff: str               # 'treble' | 'bass' | 'grand'
    written_shift: int = 0   # 기보 관례상 옥타브 위로 적는 악기(기타·베이스)는 +12
    m21_instrument: str = "Piano"
    transcribable: bool = True
    onset_threshold: float = 0.5
    frame_threshold: float = 0.3
    min_note_ms: float = 100.0


INSTRUMENTS = {
    "vocals": InstrumentSpec("vocals", "보컬", 80, 1100, "highest", 1, "treble",
                             m21_instrument="Vocalist", onset_threshold=0.6, min_note_ms=120),
    "guitar": InstrumentSpec("guitar", "기타 (Guitar)", 75, 1400, None, 4, "treble", written_shift=12,
                             m21_instrument="ElectricGuitar"),
    "bass":   InstrumentSpec("bass", "베이스", 30, 400, "lowest", 1, "bass", written_shift=12,
                             m21_instrument="ElectricBass", onset_threshold=0.45),
    "piano":  InstrumentSpec("piano", "피아노", 27, 4200, None, 5, "grand",
                             m21_instrument="Piano", frame_threshold=0.35),
    "other":  InstrumentSpec("other", "그 외 악기 (신스·현악·관악 등)", 50, 3000, None, 4, "grand",
                             m21_instrument="Piano"),
    "drums":  InstrumentSpec("drums", "드럼 (분리만, 악보 미지원)", None, None, None, 0, "treble",
                             transcribable=False),
}
