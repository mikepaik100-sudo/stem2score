"""음표 이벤트 → 양자화 → music21 악보 → MusicXML / SVG(Verovio)."""
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

from music21 import (chord, clef, duration, instrument, interval, key, layout, metadata,
                     meter, note, stream, tempo)

from .instruments import InstrumentSpec
from .transcribe import NoteEvent

SPLIT_POINT = 60  # 큰보표: 가운데 도(C4) 이상은 오른손


def _quantize(notes: List[NoteEvent], bpm: float, offset_s: float, divisions: int):
    """초 단위 → 4분음표 단위로 바꾸고 1/divisions 박 격자에 맞춘다."""
    q = 1.0 / divisions
    beat = 60.0 / bpm
    out = []
    for n in notes:
        s = max(0.0, (n.start - offset_s) / beat)
        e = max(0.0, (n.end - offset_s) / beat)
        qs = round(s / q) * q
        qe = max(qs + q, round(e / q) * q)
        out.append((qs, qe, n.pitch, n.velocity))
    return out


def _to_chord_stream(qnotes, mono: Optional[str], max_poly: int, shift: int,
                     cls=stream.Part) -> stream.Part:
    """같은 시작점의 음은 화음으로 묶고, 다음 시작점에서 끊어 성부가 하나인 읽기 쉬운 악보를 만든다."""
    by_onset: Dict[float, list] = defaultdict(list)
    for s, e, p, v in qnotes:
        by_onset[s].append((e, p, v))

    part = cls()
    onsets = sorted(by_onset)
    for i, s in enumerate(onsets):
        group = by_onset[s]
        # 같은 음높이 중복 제거(가장 긴 것 유지)
        uniq = {}
        for e, p, v in group:
            if p not in uniq or e > uniq[p][0]:
                uniq[p] = (e, v)
        items = sorted(((p, e, v) for p, (e, v) in uniq.items()), key=lambda x: -x[2])
        if mono == "highest":
            items = [max(items, key=lambda x: x[0])]
        elif mono == "lowest":
            items = [min(items, key=lambda x: x[0])]
        else:
            items = items[:max_poly]

        end = max(e for _, e, _ in items)
        if i + 1 < len(onsets):
            nxt = onsets[i + 1]
            # 다음 음까지 짧은 틈(16분음표 이하)은 메워서 자잘한 쉼표를 없앤다
            end = nxt if nxt - end <= 0.25 else min(end, nxt)
        dur = end - s
        if dur <= 0:
            continue
        pitches = sorted(p + shift for p, _, _ in items)
        el = note.Note(pitches[0]) if len(pitches) == 1 else chord.Chord(pitches)
        el.duration = duration.Duration(dur)
        el.volume.velocity = int(max(v for _, _, v in items) * 127)
        part.insert(s, el)
    return part


def _respell(part: stream.Stream, k: key.Key):
    """MIDI에서 온 명시적 내추럴을 지우고, 플랫 조에서는 샵 표기를 플랫으로 바꾼다."""
    for n in part.recurse().notes:
        for p in n.pitches:
            if p.accidental is not None and p.accidental.name == "natural":
                p.accidental = None
    if k.sharps >= 0:
        return
    for p in part.recurse().getElementsByClass(note.Note):
        if p.pitch.accidental and p.pitch.accidental.name == "sharp":
            p.pitch = p.pitch.getEnharmonic()
    for c in part.recurse().getElementsByClass(chord.Chord):
        for p in c.pitches:
            if p.accidental and p.accidental.name == "sharp":
                p.getEnharmonic(inPlace=True)


def build_score(notes: List[NoteEvent], spec: InstrumentSpec, bpm: float, offset_s: float,
                time_sig: str = "4/4", divisions: int = 4, title: str = "",
                key_name: Optional[str] = None) -> stream.Score:
    qnotes = _quantize(notes, bpm, offset_s, divisions)
    ts_bar = meter.TimeSignature(time_sig).barDuration.quarterLength
    total = max((e for _, e, _, _ in qnotes), default=ts_bar)
    total = ((total // ts_bar) + 1) * ts_bar

    if spec.staff == "grand":
        hi = [n for n in qnotes if n[2] >= SPLIT_POINT]
        lo = [n for n in qnotes if n[2] < SPLIT_POINT]
        PS = stream.PartStaff
        staves = [(_to_chord_stream(hi, spec.mono, spec.max_poly, 0, PS), clef.TrebleClef()),
                  (_to_chord_stream(lo, spec.mono, spec.max_poly, 0, PS), clef.BassClef())]
    else:
        c = clef.BassClef() if spec.staff == "bass" else clef.TrebleClef()
        staves = [(_to_chord_stream(qnotes, spec.mono, spec.max_poly, spec.written_shift), c)]

    if key_name:
        k = key.Key(key_name)
    else:  # 원곡 조성을 모르면 음표로 추정 (실음 기준)
        probe = stream.Stream()
        for s, e, p, _ in qnotes:
            probe.insert(s, note.Note(p, quarterLength=e - s))
        try:
            k = probe.analyze("key") if qnotes else key.Key("C")
        except Exception:
            k = key.Key("C")

    score = stream.Score()
    score.metadata = metadata.Metadata(title=title or "Transcription", composer="stem2score")
    parts = []
    for idx, (part, cl) in enumerate(staves):
        inst = getattr(instrument, spec.m21_instrument)()
        if spec.written_shift:
            inst.transposition = interval.Interval(-spec.written_shift)  # 연주 시 옥타브 아래로 소리남
            part.atSoundingPitch = False
        part.insert(0, inst)
        part.insert(0, cl)
        part.insert(0, key.KeySignature(k.sharps))
        part.insert(0, meter.TimeSignature(time_sig))
        if idx == 0:
            part.insert(0, tempo.MetronomeMark(number=round(bpm)))
        part.makeRests(refStreamOrTimeRange=[0.0, total], fillGaps=True, inPlace=True)
        _respell(part, k)
        part.makeMeasures(inPlace=True)
        part.makeTies(inPlace=True)
        part.makeBeams(inPlace=True)
        part.makeAccidentals(cautionaryPitchClass=False, inPlace=True)
        parts.append(part)
        score.insert(0, part)
    if spec.staff == "grand":
        score.insert(0, layout.StaffGroup(parts, symbol="brace", barTogether=True))
    return score


def write_musicxml(score: stream.Score, path: Path) -> Path:
    score.write("musicxml", fp=str(path))
    return path


def render_svg_pages(musicxml_path: Path, page_width: int = 2100, scale: int = 40) -> List[str]:
    import verovio

    tk = verovio.toolkit()
    tk.setOptions({
        "pageWidth": page_width,
        "pageHeight": 2970,
        "scale": scale,
        "adjustPageHeight": True,
        "breaks": "auto",
        "footer": "none",
    })
    if not tk.loadFile(str(musicxml_path)):
        raise RuntimeError("Verovio가 MusicXML을 읽지 못했습니다.")
    return [tk.renderToSVG(i) for i in range(1, tk.getPageCount() + 1)]
