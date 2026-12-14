"""Demucs로 악기 분리. 결과는 입력 파일 해시별로 캐시해 악기만 바꿔 다시 돌릴 때 재사용한다."""
import hashlib
from pathlib import Path
from typing import Callable, Optional

import numpy as np
import soundfile as sf

MODEL_NAME = "htdemucs_6s"  # vocals, drums, bass, guitar, piano, other
_model_cache = {}


def file_hash(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _get_model(name: str):
    if name not in _model_cache:
        from demucs.pretrained import get_model
        m = get_model(name)  # 첫 실행 시 가중치를 자동 다운로드
        m.eval()
        _model_cache[name] = m
    return _model_cache[name]


def _device():
    import torch
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def separate(audio_path: Path, cache_dir: Path, model=None, model_name: str = MODEL_NAME,
             progress: Optional[Callable[[float], None]] = None) -> dict:
    """모든 스템을 분리해 {스템이름: wav경로}를 돌려준다."""
    import librosa
    import torch
    from demucs.apply import apply_model

    out_dir = cache_dir / f"{file_hash(audio_path)}_{model_name}"
    model = model or _get_model(model_name)
    stems = {s: out_dir / f"{s}.wav" for s in model.sources}
    if all(p.exists() for p in stems.values()):
        return stems

    sr = model.samplerate
    wav, _ = librosa.load(str(audio_path), sr=sr, mono=False)
    if wav.ndim == 1:
        wav = np.stack([wav, wav])
    wav = torch.from_numpy(wav[: model.audio_channels]).float()

    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    mix = ((wav - mean) / std)[None]

    total = mix.shape[-1]

    def cb(d):
        if progress and d.get("state") == "end":
            progress(min(1.0, d.get("segment_offset", 0) / total))

    with torch.no_grad():
        out = apply_model(model, mix, device=_device(), shifts=1, split=True,
                          overlap=0.25, progress=False, callback=cb)[0]
    out = out * std + mean

    out_dir.mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(model.sources):
        sf.write(stems[s], out[i].T.cpu().numpy(), sr, subtype="PCM_16")
    return stems
