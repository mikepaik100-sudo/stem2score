"""웹 UI: python app.py  →  http://127.0.0.1:7860"""
import shutil
import traceback
from pathlib import Path

import gradio as gr

from stem2score.download import download_youtube
from stem2score.instruments import INSTRUMENTS
from stem2score.pipeline import WORK_DIR, run

INSTRUMENT_CHOICES = [(spec.label, k) for k, spec in INSTRUMENTS.items()]
GRID_CHOICES = [("8분음표", 2), ("16분음표 (기본)", 4), ("32분음표", 8)]


def process(audio_file, url, instrument, bpm, time_sig, grid, sensitivity, skip_sep,
            progress=gr.Progress()):
    if not audio_file and not (url or "").strip():
        raise gr.Error("MP3 파일을 올리거나 유튜브 URL을 입력하세요.")

    if not shutil.which("ffmpeg"):
        raise gr.Error("ffmpeg를 찾을 수 없습니다. ffmpeg를 설치한 뒤 cmd 창을 새로 열고 "
                       "python app.py를 다시 실행하세요.", duration=None)

    if audio_file:
        source = Path(audio_file)
        title = source.stem
    else:
        progress(0.01, desc="유튜브에서 오디오 다운로드 중...")
        try:
            source = download_youtube(url.strip(), WORK_DIR / "downloads")
        except Exception as e:
            traceback.print_exc()
            raise gr.Error(f"유튜브 다운로드 실패: {e}", duration=None)
        title = source.stem

    stage = {"msg": "준비"}

    def log(msg, frac):
        stage["msg"] = msg
        progress(frac, desc=msg)

    try:
        res = run(source, instrument, title=title, skip_separation=skip_sep,
                  bpm=bpm or None, time_sig=time_sig, divisions=int(grid),
                  sensitivity=sensitivity, log=log)
    except Exception as e:
        traceback.print_exc()
        raise gr.Error(f"'{stage['msg']}' 단계에서 실패: {type(e).__name__}: {e}", duration=None)

    files = [str(p) for p in (res.stem_wav, res.midi, res.musicxml) if p]
    if not res.svg_pages:
        return str(res.stem_wav), "<p>이 악기는 분리 트랙만 제공합니다 (악보 미지원).</p>", files, ""
    html = ("<div style='background:#fff;padding:12px;border-radius:8px;overflow-x:auto'>"
            + "".join(res.svg_pages) + "</div>")
    info = (f"**템포** {res.bpm:.0f} BPM · **조성** {res.key} · **음표** {res.n_notes}개  \n"
            "MusicXML 파일은 MuseScore 등에서 열어 수정·인쇄(PDF)할 수 있습니다.")
    return str(res.stem_wav), html, files, info


with gr.Blocks(title="stem2score") as demo:
    gr.Markdown("# 🎼 stem2score\n음원에서 원하는 악기만 분리하고, 그 악기의 악보를 그려줍니다.")
    with gr.Row():
        with gr.Column(scale=1):
            audio_in = gr.Audio(label="MP3 / WAV 업로드", type="filepath", sources=["upload"])
            url_in = gr.Textbox(label="또는 유튜브 URL", placeholder="https://www.youtube.com/watch?v=...")
            inst = gr.Dropdown(INSTRUMENT_CHOICES, value="guitar", label="악기")
            with gr.Accordion("고급 설정", open=False):
                bpm = gr.Number(value=0, label="템포(BPM) — 0이면 자동 추정", precision=0)
                ts = gr.Dropdown(["4/4", "3/4", "6/8", "2/4", "12/8"], value="4/4", label="박자")
                grid = gr.Dropdown(GRID_CHOICES, value=4, label="리듬 격자 (가장 짧은 음표)")
                sens = gr.Slider(-0.2, 0.2, value=0.0, step=0.05,
                                 label="채보 민감도 (낮추면 음표가 줄고, 높이면 늘어남)")
                skip = gr.Checkbox(False, label="이미 분리된 단일 악기 트랙임 (분리 생략)")
            btn = gr.Button("분리 + 악보 만들기", variant="primary")
        with gr.Column(scale=2):
            stem_out = gr.Audio(label="분리된 트랙", type="filepath")
            info_out = gr.Markdown()
            score_out = gr.HTML(label="악보")
            files_out = gr.File(label="다운로드 (WAV · MIDI · MusicXML)", file_count="multiple")

    btn.click(process, [audio_in, url_in, inst, bpm, ts, grid, sens, skip],
              [stem_out, score_out, files_out, info_out])


if __name__ == "__main__":
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    demo.queue().launch(allowed_paths=[str(WORK_DIR)], show_error=True)
