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


CHUNK_SECONDS = 30.0    # 한 번에 분리할 길이. 메모리 사용량이 곡 길이와 무관하게 일정해진다
OVERLAP_SECONDS = 2.0   # 조각 경계는 겹쳐서 부드럽게 이어 붙인다


def separate(audio_path: Path, cache_dir: Path, model=None, model_name: str = MODEL_NAME,
             progress: Optional[Callable[[float], None]] = None) -> dict:
    """모든 스템을 분리해 {스템이름: wav경로}를 돌려준다.

    곡 전체를 한꺼번에 처리하지 않고 30초 조각으로 나눠 분리한 뒤 바로 파일에 쓴다.
    """
    import gc

    import torch
    from demucs.apply import apply_model

    out_dir = cache_dir / f"{file_hash(audio_path)}_{model_name}"
    model = model or _get_model(model_name)
    stems = {s: out_dir / f"{s}.wav" for s in model.sources}
    if all(p.exists() for p in stems.values()):
        return stems

    sr = model.samplerate
    wav, file_sr = sf.read(str(audio_path), dtype="float32", always_2d=True)  # (n, ch)
    if file_sr != sr:
        import librosa
        wav = librosa.resample(wav.T, orig_sr=file_sr, target_sr=sr).T
    wav = wav.T  # (ch, n)
    if wav.shape[0] == 1:
        wav = np.concatenate([wav, wav])
    wav = torch.from_numpy(np.ascontiguousarray(wav[: model.audio_channels]))

    ref = wav.mean(0)
    mean, std = ref.mean(), ref.std() + 1e-8
    mix = (wav - mean) / std
    del wav, ref
    n = mix.shape[-1]
    step = int(CHUNK_SECONDS * sr)
    ov = int(OVERLAP_SECONDS * sr)

    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = {s: out_dir / f"{s}.partial.wav" for s in model.sources}
    writers = {s: sf.SoundFile(str(tmp[s]), "w", sr, model.audio_channels, subtype="PCM_16")
               for s in model.sources}
    try:
        start, tail = 0, None
        while True:
            end = min(n, start + step + ov)
            with torch.inference_mode():
                out = apply_model(model, mix[None, :, start:end], device=_device(), shifts=1,
                                  split=True, overlap=0.25, progress=False)[0].cpu()
            out = out * std + mean  # (sources, ch, L)
            if tail is not None:  # 앞 조각 끝부분과 교차 페이드
                k = tail.shape[-1]
                fade = torch.linspace(0.0, 1.0, k)
                out[..., :k] = tail * (1 - fade) + out[..., :k] * fade
            last = end >= n
            keep = out if last else out[..., : out.shape[-1] - ov]
            for i, s in enumerate(model.sources):
                writers[s].write(keep[i].T.numpy())
            tail = None if last else out[..., out.shape[-1] - ov:].clone()
            del out, keep
            gc.collect()
            if progress:
                progress(min(1.0, end / n))
            if last:
                break
            start = end - ov
    finally:
        for w in writers.values():
            w.close()
    for s in model.sources:  # 끝까지 성공했을 때만 캐시로 확정
        tmp[s].replace(stems[s])
    return stems
