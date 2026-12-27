# Overview film generator

Builds the overview film of rpi-audio: 1 min 43 s, 1920x1080, 25 fps, with music and no voice. It shows what the box
does, its display being used, how to build one, and what was measured; the last part is one example host, the Akai Force.

Every frame is drawn from this repository. The gear and the cables are drawings, and the rig on the display is made up.
The display itself is not imitated: `screens.py` plays the project's own interface (`bridge/rpi-audio-ui`) with a script
of touches, against the sample rigs of `tools/ui-demo.py` and `tools/ui-shots.py`, and the film shows the 128x64 bitmaps
that the real renderer sends to the OLED. The knob on the picture turns with the same touches. When the interface
changes, build the film again and its screens change too.

## Rebuild

```sh
sudo apt install ffmpeg python3-pil python3-numpy fonts-dejavu-core
python3 tools/video/make-overview.py                  # all the files, in out/video/ (several minutes on 8 cores)
python3 tools/video/make-overview.py --still 12.5 40  # PNGs of those seconds, handy while editing a scene
python3 tools/video/make-overview.py --sheet 2        # a contact sheet with a picture every two seconds
python3 tools/video/make-overview.py --reuse          # encode again from the last master, without drawing
python3 tools/video/make-overview.py --site DIR       # also copies the files to DIR as overview.mp4, overview.webm...
```

| File in `out/video/` | What it is |
|---|---|
| `rpi-audio-overview.mp4` | 1080p, H.264 Main profile at level 4.0, AAC |
| `rpi-audio-overview-small.mp4` | 720p for phones, H.264 Main profile at level 3.1, AAC |
| `rpi-audio-overview.webm` | 720p, VP9 and Opus, for browsers without H.264 |
| `rpi-audio-overview.jpg` | The poster, 1920x1080; `--poster S` picks its second |
| `rpi-audio-overview.vtt` | Captions in English, as WebVTT: they say what the film shows |
| `master.mkv`, `music.wav` | What the others are made from |

The MP4s avoid the High profile and use at most three reference frames, because a High profile file froze after its first
frame in WebKit on Linux. `out/` is ignored by git: the film is not committed here.

## Files

- `make-overview.py`: one function per scene, `s_xxx(canvas, t)`, where `t` is the seconds since the scene started.
  `SCENES` lists them with their length in bars of the music, and `SAID` has the captions. Also the encoding and the
  command line.
- `screens.py`: the display. `Session` runs a list of touches (`cw`, `ccw`, `push`, `back`) and keeps the picture, the
  knob and the state of the rig at each moment. `wall()` has the twelve screens that are shown together.
- `draw.py`: the drawing kit. A canvas with transforms and opacity, cables with the signal moving inside, the front panel
  and the gear, in the colours of the web pages (`tools/manual/*.css`).
- `music.py`: the music, at 100 BPM, with a fixed random seed. The knob's clicks are heard on their beat, and the music
  goes dull while the rig in the film is muted.

## Editing

- Everything happens on the beat (0.6 s, 15 frames). Change a scene's length in `SCENES` and how full its music is in
  `FULL`: the start times, the music and the captions follow.
- Every claim has to match `README.md` and `docs/`. The figures come from "Performance" in the README.
- Keep the film generic: what belongs to one host goes only in `s_force`, near the end.
- Small letters do not survive a phone. Keep labels at 40 px or more, and look at a frame 390 px wide.

The letters are Titillium Web, under the SIL Open Font License 1.1 (`tools/hosts/akai-force-panel/fonts/OFL.txt`). The
terminal uses DejaVu Sans Mono, from the system.
