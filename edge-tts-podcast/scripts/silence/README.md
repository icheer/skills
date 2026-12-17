# Silence MP3 Files

This directory should contain the following silence MP3 files for use during audio concatenation:

| File | Duration | Use case |
|------|----------|----------|
| `250ms.mp3` | 250 milliseconds | Fast-paced dialogue, minimal pause |
| `500ms.mp3` | 500 milliseconds | Standard between-speaker pause (default) |
| `750ms.mp3` | 750 milliseconds | Relaxed pacing |
| `1000ms.mp3` | 1000 milliseconds | Long pause, topic transitions |

## Regenerating the files

Keep the bundled pauses in the direct backend's 48 kHz, 96 kbps mono format.
For the Worker's 24 kHz, 48 kbps mono output, `concat.py` substitutes one
silent frame per original frame. Both formats use 24 ms frames, so the actual
pause duration and subtitle timestamps stay aligned.

Run this in the silence directory only when regenerating the assets. Normal
synthesis and concatenation use the Python standard library.

```bash
for ms in 250 500 750 1000; do
  ffmpeg -f lavfi -i anullsrc=r=48000:cl=mono -t "${ms}ms" \
    -c:a libmp3lame -b:a 96k -write_xing 0 -id3v2_version 0 "${ms}ms.mp3"
done
```

If the selected file is missing, `concat.py` warns and joins the clips without pauses.
