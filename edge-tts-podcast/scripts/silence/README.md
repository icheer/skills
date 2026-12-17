# Silence MP3 files

`concat.py` selects the directory matching the first voice clip. Keep each
episode at a single sample rate. Both the audio and the subtitles use the
same pause file.

| Directory | Format |
| --- | --- |
| `24000/` | 24 kHz mono, 48 kbps |
| `48000/` | 48 kHz mono, 96 kbps |

## Regenerating the assets

Run the following from this directory only when replacing the bundled files.
FFmpeg is only needed for this maintenance step. The filenames correspond to
the four CLI presets. Fixed frame counts keep the pauses as close as possible
to those presets without adding encoder padding.

```bash
for rate in 24000 48000; do
  mkdir -p "$rate"
  for ms in 250 500 750 1000; do
    case "$ms" in
      250) frames=10 ;;
      500) frames=21 ;;
      750) frames=31 ;;
      1000) frames=42 ;;
    esac
    ffmpeg -f lavfi -i "anullsrc=r=$rate:cl=mono" -frames:a "$frames" \
      -c:a libmp3lame -b:a "$((rate * 2))" -write_xing 0 -id3v2_version 0 \
      "$rate/${ms}ms.mp3"
  done
done
```
