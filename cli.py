"""명령줄 사용 예:
  python cli.py song.mp3 --instrument guitar
  python cli.py "https://www.youtube.com/watch?v=..." --instrument bass --bpm 96
"""
import argparse
from pathlib import Path

from stem2score.download import download_youtube
from stem2score.instruments import INSTRUMENTS
from stem2score.pipeline import WORK_DIR, run


def main():
    ap = argparse.ArgumentParser(description="음원/유튜브 → 악기 분리 → 악보")
    ap.add_argument("source", help="오디오 파일 경로 또는 유튜브 URL")
    ap.add_argument("-i", "--instrument", default="guitar", choices=list(INSTRUMENTS))
    ap.add_argument("--bpm", type=float, default=None, help="템포 직접 지정 (기본: 자동)")
    ap.add_argument("--time-sig", default="4/4")
    ap.add_argument("--grid", type=int, default=4, choices=[2, 4, 8],
                    help="한 박을 몇 칸으로 나눌지 (2=8분, 4=16분, 8=32분)")
    ap.add_argument("--sensitivity", type=float, default=0.0, help="-0.2 ~ 0.2")
    ap.add_argument("--no-separate", action="store_true", help="이미 분리된 트랙이면 분리 생략")
    ap.add_argument("-o", "--out", type=Path, default=WORK_DIR / "output")
    a = ap.parse_args()

    src = a.source
    if src.startswith(("http://", "https://")):
        print("유튜브에서 오디오 다운로드 중...")
        path = download_youtube(src, WORK_DIR / "downloads")
    else:
        path = Path(src)

    res = run(path, a.instrument, skip_separation=a.no_separate, bpm=a.bpm,
              time_sig=a.time_sig, divisions=a.grid, sensitivity=a.sensitivity, out_dir=a.out,
              log=lambda m, f: print(f"[{int(f * 100):3d}%] {m}"))
    print(f"\n분리된 트랙 : {res.stem_wav}")
    if res.musicxml:
        svg = a.out / f"{res.musicxml.stem}.html"
        svg.write_text("<html><body style='background:#fff'>" + "".join(res.svg_pages) + "</body></html>",
                       encoding="utf-8")
        print(f"MIDI        : {res.midi}\nMusicXML    : {res.musicxml}\n악보 (HTML) : {svg}")
        print(f"템포 {res.bpm:.0f} BPM · 조성 {res.key} · 음표 {res.n_notes}개")


if __name__ == "__main__":
    main()
