# stem2score 🎼

MP3를 올리거나 유튜브 URL을 넣으면 **원하는 악기만 분리(isolated track)** 하고, 그 악기의 **악보**를 그려주는 프로그램입니다.

```
입력(MP3 / 유튜브) ─▶ 악기 분리 ─▶ 채보(오디오→음표) ─▶ 양자화·조성·박자 ─▶ 악보
     yt-dlp           Demucs          Basic Pitch          music21            Verovio
                   (htdemucs_6s)        (ONNX)                              (SVG 렌더링)
```

| 단계 | 사용 기술 | 설명 |
|---|---|---|
| 유튜브 다운로드 | yt-dlp + ffmpeg | 최고 음질 오디오를 WAV로 추출 |
| 악기 분리 | Meta **Demucs** `htdemucs_6s` | 보컬·드럼·베이스·기타·피아노·그 외, 6개 스템 |
| 채보 | Spotify **Basic Pitch** | 다성(화음) 지원, 악기별 주파수 범위·민감도 적용 |
| 템포·조성 | librosa | 원곡 믹스에서 BPM·첫 박·조성(Krumhansl) 추정 |
| 악보 | music21 → MusicXML, **Verovio** → SVG | 16분음표 격자 양자화, 큰보표(피아노), 기타·베이스 옥타브 기보 |

## 설치

Python 3.10~3.12, **ffmpeg** 필요 (`brew install ffmpeg` / `sudo apt install ffmpeg` / Windows는 ffmpeg.org).

```bash
cd stem2score
python3.11 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install --no-deps basic-pitch==0.4.0
```

> basic-pitch는 기본 의존성으로 TensorFlow를 설치하는데, 이 프로젝트는 ONNX 백엔드만 쓰므로 `--no-deps`로 설치합니다.
> 처음 분리할 때 Demucs 모델 가중치(약 80MB)를 자동 다운로드합니다.

## 사용법

### 웹 UI
```bash
python app.py
```
브라우저에서 http://127.0.0.1:7860 → 파일 업로드 또는 유튜브 URL 입력 → 악기 선택 → **분리 + 악보 만들기**

결과: 분리된 트랙 재생, 악보 화면 표시, **WAV / MIDI / MusicXML** 다운로드.
MusicXML은 MuseScore(무료)에서 열어 수정하고 PDF로 인쇄할 수 있습니다.

### 명령줄
```bash
python cli.py song.mp3 --instrument guitar
python cli.py "https://www.youtube.com/watch?v=XXXX" -i bass --bpm 96
python cli.py vocals_only.wav -i vocals --no-separate      # 이미 분리된 트랙
```
결과는 `work/output/`에 저장됩니다 (`.wav`, `.mid`, `.musicxml`, 악보 `.html`).

| 옵션 | 설명 |
|---|---|
| `-i` | `vocals` `guitar` `bass` `piano` `other` `drums` |
| `--bpm` | 템포 직접 지정 (자동 추정이 절반/두 배로 잡히면 사용) |
| `--time-sig` | 박자 (기본 4/4) |
| `--grid` | 2=8분, 4=16분(기본), 8=32분음표 격자 |
| `--sensitivity` | -0.2(음표 적게) ~ 0.2(음표 많이) |

## 처리 시간 (4분 곡 기준, 대략)
- 분리: CPU 3~8분 / NVIDIA GPU 20초 내외 / Apple Silicon(MPS) 1분 내외
- 같은 곡은 분리 결과를 캐시하므로 **악기만 바꿔 다시 돌리면 몇 초**면 됩니다.

## 한계 (꼭 읽어주세요)
- 자동 채보는 **초안**입니다. 특히 디스토션 기타, 리버브가 많은 보컬, 빽빽한 화음은 틀린 음이 섞입니다. MusicXML을 MuseScore에서 다듬는 것을 전제로 합니다.
- 박의 시작(다운비트)과 박자표는 자동으로 정확히 잡기 어렵습니다. 마디가 어긋나면 BPM·박자를 직접 지정하세요.
- 드럼은 분리 트랙만 제공합니다 (타악 기보는 미지원).
- 기타/베이스 탭(TAB) 악보는 아직 없습니다. 오선보만 생성합니다.
- 유튜브 음원 다운로드는 저작권과 YouTube 약관을 지켜 개인 학습 용도로만 사용하세요.

## 구조
```
app.py                  웹 UI (Gradio)
cli.py                  명령줄
stem2score/
  instruments.py        악기별 설정 (주파수 범위, 단선율/화음, 보표, 옥타브 기보)
  download.py           유튜브 → WAV
  separate.py           Demucs 분리 + 캐시
  transcribe.py         Basic Pitch 채보, 템포·조성 추정
  notation.py           양자화, music21 악보, MusicXML, Verovio SVG
  pipeline.py           전체 흐름
```
