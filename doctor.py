"""설치 자가 점검: python doctor.py

짧은 테스트 음원을 만들어 변환 → 분리 → 채보 → 악보까지 실제로 한 번 돌려 본다.
실패하면 어느 단계에서 왜 실패했는지 출력하므로, 그 내용을 그대로 복사해 알려주면 된다.
"""
import platform
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
results = []


def step(name):
    def deco(fn):
        print(f"\n[{len(results) + 1}] {name} ...", flush=True)
        t = time.time()
        try:
            detail = fn() or ""
            results.append((name, True))
            print(f"    -> OK ({time.time() - t:.1f}초) {detail}", flush=True)
        except Exception as e:
            results.append((name, False))
            print(f"    -> 실패: {type(e).__name__}: {e}", flush=True)
            print("    ----- 자세한 오류 (이 부분을 복사해서 알려주세요) -----")
            traceback.print_exc()
            print("    -----------------------------------------------------")
        return fn
    return deco


print("=" * 60)
print(" stem2score 설치 점검")
print("=" * 60)
print(f"Python {platform.python_version()} ({sys.executable})")
print(f"OS     {platform.platform()}")


def memory_gb():
    """(전체 RAM, 지금 남은 RAM) GB. 알 수 없으면 None."""
    try:
        if sys.platform == "win32":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            st = MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(st)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
            return st.ullTotalPhys / 2**30, st.ullAvailPhys / 2**30
        info = dict(line.split(":", 1) for line in open("/proc/meminfo"))
        kb = lambda k: int(info[k].split()[0]) / 2**20
        return kb("MemTotal"), kb("MemAvailable")
    except Exception:
        return None


import shutil  # noqa: E402

mem = memory_gb()
if mem:
    print(f"RAM    전체 {mem[0]:.1f} GB / 지금 남은 메모리 {mem[1]:.1f} GB")
disk = shutil.disk_usage(ROOT)
print(f"디스크 남은 공간 {disk.free / 2**30:.1f} GB ({ROOT.anchor or '/'})")
warnings = []
if mem and mem[1] < 2.0:
    warnings.append(f"남은 메모리가 {mem[1]:.1f} GB로 적습니다. 악기 분리에는 약 2 GB가 필요합니다. "
                    "브라우저 탭이나 다른 프로그램을 닫고 다시 실행해 보세요.")
if disk.free < 3 * 2**30:
    warnings.append(f"디스크 남은 공간이 {disk.free / 2**30:.1f} GB로 적습니다. "
                    "3 GB 이상 비워 주세요 (Windows는 디스크가 꽉 차면 메모리도 부족해집니다).")
for w in warnings:
    print(f"  ! 주의: {w}")


@step("Python 버전 확인 (3.10 ~ 3.12 필요)")
def _():
    v = sys.version_info
    if not ((3, 10) <= (v.major, v.minor) <= (3, 12)):
        raise RuntimeError(f"Python {v.major}.{v.minor}은 지원하지 않습니다. 3.11로 가상환경을 다시 만드세요.")


@step("필요한 라이브러리 불러오기")
def _():
    import importlib
    missing = []
    for mod in ["numpy", "torch", "demucs", "basic_pitch", "onnxruntime", "librosa",
                "soundfile", "music21", "verovio", "gradio", "yt_dlp", "imageio_ffmpeg"]:
        try:
            importlib.import_module(mod)
        except Exception as e:
            missing.append(f"{mod} ({type(e).__name__}: {e})")
    if missing:
        raise RuntimeError("불러오지 못한 라이브러리: " + "; ".join(missing))
    import torch
    dev = "CUDA GPU" if torch.cuda.is_available() else "CPU"
    return f"torch {torch.__version__}, 계산 장치: {dev}"


tmp = Path(tempfile.mkdtemp(prefix="stem2score_check_"))
test_mp3 = tmp / "test.mp3"


@step("ffmpeg 확인 + 테스트 MP3 만들기")
def _():
    import numpy as np
    import soundfile as sf

    from stem2score.audio import ffmpeg_exe, to_wav

    sr, bpm = 44100, 100
    beat = 60 / bpm
    y = np.zeros(int(sr * beat * 9))
    for i, midi in enumerate([60, 62, 64, 65, 67, 69, 71, 72]):  # 도레미파솔라시도
        t = np.arange(int(sr * beat * 0.9)) / sr
        f = 440 * 2 ** ((midi - 69) / 12)
        tone = sum(0.3 / h * np.sin(2 * np.pi * f * h * t) for h in range(1, 5))
        s = int(i * beat * sr)
        y[s:s + len(tone)] += tone * np.exp(-t * 2)
    wav = tmp / "test.wav"
    sf.write(wav, np.stack([y, y], 1) * 0.5, sr)

    import subprocess
    exe = ffmpeg_exe()
    subprocess.run([exe, "-hide_banner", "-loglevel", "error", "-y", "-i", str(wav), str(test_mp3)],
                   check=True)
    back = to_wav(test_mp3, tmp / "conv")
    return f"ffmpeg: {exe}  /  MP3 -> WAV 변환 성공 ({back.stat().st_size // 1024} KB)"


@step("악기 분리 모델 준비 (처음 한 번 약 80MB 다운로드)")
def _():
    from stem2score.separate import MODEL_NAME, _get_model
    m = _get_model(MODEL_NAME)
    return f"모델 {MODEL_NAME}: {', '.join(m.sources)}"


@step("전체 실행 테스트 (테스트 MP3 -> 분리 -> 채보 -> 악보)")
def _():
    if not test_mp3.exists():
        raise RuntimeError("앞 단계(테스트 MP3 만들기)가 실패해서 건너뜁니다.")
    from stem2score.pipeline import run
    res = run(test_mp3, "piano", title="설치 점검", out_dir=tmp / "out",
              log=lambda m, f: print(f"      {int(f * 100):3d}% {m}", flush=True))
    if not res.svg_pages:
        raise RuntimeError("악보가 만들어지지 않았습니다.")
    return f"음표 {res.n_notes}개, 템포 {res.bpm:.0f} BPM, 조성 {res.key}"


print("\n" + "=" * 60)
ok = all(r for _, r in results)
for name, r in results:
    print(f" {'OK  ' if r else '실패'}  {name}")
print("=" * 60)
if ok:
    print(" 모두 정상입니다! run.bat (또는 python app.py) 으로 프로그램을 실행하세요.")
else:
    print(" 실패한 항목이 있습니다. 위의 '자세한 오류' 부분을 복사해서 알려주세요.")
    after = memory_gb()
    if after:
        print(f" (점검 후 남은 메모리 {after[1]:.1f} GB / 전체 {after[0]:.1f} GB)")
sys.exit(0 if ok else 1)
