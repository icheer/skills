"""Offline regression tests. Run with python -B -m unittest discover edge-tts-podcast/evals."""
import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from xml.etree import ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import concat
import tts

XIAO = "zh-CN-XiaoxiaoNeural"
YUN = "zh-CN-YunxiNeural"
HEADER = "done\tvoice_id\tcontent\tspeed\tpitch"
NS = {"s": "http://www.w3.org/2001/10/synthesis", "m": "http://www.w3.org/2001/mstts"}


class VoiceTests(unittest.TestCase):
    def test_suffixes(self):
        for suffix, style, degree in [
            ("", "general", 1), ("__general__0.8", "general", 1),
            ("__cheerful", "cheerful", 1), ("__cheerful__0.9", "cheerful", .9),
            ("__chat-casual__0.01", "chat-casual", .01), ("__excited__2", "excited", 2)
        ]:
            with self.subTest(suffix=suffix):
                self.assertEqual(tts.parse_voice({"voice_id": XIAO + suffix}), (XIAO, style, degree))

    def test_invalid_suffixes(self):
        for suffix in ["__", "____1", "__0.9", "__开心", "__sad__", "__sad__1__2",
                       "__sad__NaN", "__sad__0", "__sad__-1", "__sad__Infinity",
                       "__sad__2.5", "__sad__开心", '__sad" role="Girl']:
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                tts.parse_voice({"voice_id": XIAO + suffix})

    def test_full_id_required_for_special_styles(self):
        unknown = "en-GB-LibbyNeural"
        self.assertEqual(tts.parse_voice({"voice_id": unknown}), (unknown, "general", 1))
        for voice in (unknown, "zh-CN-sichuan-YunxiNeural"):
            with self.assertRaises(ValueError):
                tts.parse_voice({"voice_id": voice + "__cheerful"})

    def test_ssml_escaping_and_pauses(self):
        text = 'A & B < C <break time="0.5s"/><break/><break time="oops"/><other/>'
        root = ET.fromstring(tts.build_ssml(text, 'en-US-A"B', "0", "0"))
        self.assertEqual(root.get("{http://www.w3.org/XML/1998/namespace}lang"), "en-US")
        voice = root.find("s:voice", NS)
        self.assertEqual(voice.get("name"), 'en-US-A"B')
        self.assertIsNone(voice.find("m:express-as", NS))
        prosody = voice.find("s:prosody", NS)
        self.assertEqual(len(prosody), 2)
        self.assertEqual(prosody[0].get("time"), "0.5s")
        self.assertEqual("".join(prosody.itertext()), 'A & B < C <break time="oops"/><other/>')
        self.assertTrue(any('<break time="0.5s"/>' in c for c in tts.chunk_text("字"*299 + text)))

    def test_all_chunks_and_401_retry_keep_expression(self):
        expired = HTTPError("https://example.org", 401, "expired", {}, None)
        with patch.object(tts, "_ms_get_endpoint", side_effect=[
            {"r": "region", "t": "old"}, {"r": "region", "t": "new"}
        ]) as auth, patch.object(tts.urllib.request, "urlopen", side_effect=[
            expired, io.BytesIO(b"one"), io.BytesIO(b"two")
        ]) as send:
            audio = tts.direct_synthesize("长" * 450, XIAO, 1.1, .9, "cheerful", .9)
        self.assertEqual(audio, b"onetwo")
        auth.assert_called_with(force=True)
        requests = [args[0] for args, _ in send.call_args_list]
        self.assertEqual([r.get_header("Authorization") for r in requests], ["old", "new", "new"])
        self.assertEqual(requests[0].data, requests[1].data)
        for req in requests:
            root = ET.fromstring(req.data)
            self.assertEqual(root.get("{http://www.w3.org/XML/1998/namespace}lang"), "zh-CN")
            expr = root.find("s:voice/m:express-as", NS)
            self.assertEqual(expr.attrib, {"style": "cheerful", "styledegree": "0.9"})
            self.assertEqual(expr.find("s:prosody", NS).attrib, {"rate": "10%", "pitch": "-10%"})


class ScriptTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.csv = self.work / "lines.csv"
        self.output = io.StringIO()
        quiet = redirect_stdout(self.output)
        quiet.__enter__()
        self.addCleanup(quiet.__exit__, None, None, None)

    def write(self, data, header=HEADER):
        self.csv.write_text(header + "\n" + data + "\n", encoding="utf-8")

    def test_preflight_before_first_request(self):
        self.write(f"0\t{XIAO}\t第一句\n0\t{YUN}__excited\t第二句\n0\t{XIAO}__sad__nan\t第三句")
        with patch.object(tts, "call_tts") as synth, self.assertRaises(SystemExit):
            tts.process_lines(self.work, "", "")
        synth.assert_not_called()
        log = self.output.getvalue()
        self.assertIn("第 3 行", log)
        self.assertIn("第 4 行", log)
        self.assertIn("cheerful", log)

    def test_legacy_headers_roundtrip(self):
        for header in ("done\tvoice_id\tcontent", HEADER):
            self.write(f"0\t{YUN}\t你好", header)
            with patch.object(tts, "direct_synthesize", return_value=b"audio") as synth:
                tts.process_lines(self.work, "", "")
            synth.assert_called_once_with("你好", YUN, 1., 1., style="general", style_degree=1.)
            self.assertEqual(self.csv.read_text(encoding="utf-8").splitlines()[0], header)

    def test_proxy_roundtrip_and_resume(self):
        self.write(f"1\t{YUN}\t开场\n0\t{XIAO}__cheerful__0.9\t好消息\t1.1\t0.95")
        with patch.object(tts.urllib.request, "urlopen", return_value=io.BytesIO(b"audio")) as send:
            for _ in range(2):
                tts.process_lines(self.work, "https://example.org", "test")
        send.assert_called_once()
        req = send.call_args[0][0]
        self.assertEqual(req.full_url, "https://example.org/v1/audio/speech")
        self.assertEqual(req.get_header("Authorization"), "Bearer test")
        payload = json.loads(req.data)
        for key, val in dict(voice=XIAO, input="好消息", speed=1.1, pitch=.95,
                             style="cheerful", style_degree=.9, stream=False).items():
            self.assertEqual(payload[key], val)
        row = tts.read_csv(self.work)[1]
        self.assertEqual(row["voice_id"], XIAO + "__cheerful__0.9")
        self.assertEqual(list(row), HEADER.split("\t"))
        self.assertEqual(row["done"], "1")

    def test_webui_import_and_export(self):
        self.write(f"0\t{XIAO}__cheerful\t你好")
        original = self.csv.read_bytes()
        tts.export_webui(self.work)
        self.assertEqual(original, self.csv.read_bytes())
        with (self.work / "lines.webui.csv").open(encoding="utf-8") as f:
            row = next(csv.DictReader(f, delimiter="\t"))
        self.assertEqual(row["voice_id"], XIAO)
        self.assertEqual(tts.parse_voice(row), (XIAO, "cheerful", 1))
        self.write(f"0\t{YUN}\t啊？\t\t\t来宾\tchat\t0.8\t250\t原值",
                   HEADER + "\tspeaker\tstyle\tstyle_degree\tpause_ms\tcustom")
        before = tts.read_csv(self.work)[0]
        with patch.object(tts, "direct_synthesize", return_value=b"audio") as synth:
            tts.process_lines(self.work, "", "")
        synth.assert_called_once_with("啊？", YUN, 1., 1., style="chat", style_degree=.8)
        self.assertEqual(tts.read_csv(self.work)[0], dict(before, done="1"))
        self.assertEqual(tts.parse_voice(dict(before, voice_id=YUN+"__sad")), (YUN, "sad", 1))

    def test_retake_failure_then_resume(self):
        self.write(f"1\t{XIAO}\t一\n1\t{XIAO}__excited__0.8\t二")
        voices = self.work / "voices"
        voices.mkdir()
        for n in (1, 2):
            (voices / f"{n}.mp3").write_bytes(b"old")
        with patch.object(tts, "direct_synthesize", return_value=b""), \
                patch.object(tts.time, "sleep"), self.assertRaises(SystemExit):
            tts.process_lines(self.work, "", "", target_line=2)
        self.assertEqual((voices / "2.mp3").read_bytes(), b"old")
        self.assertEqual([r["done"] for r in tts.read_csv(self.work)], ["1", "0"])
        with patch.object(tts, "direct_synthesize", return_value=b"new") as synth:
            tts.process_lines(self.work, "", "")
        synth.assert_called_once_with("二", XIAO, 1., 1., style="excited", style_degree=.8)
        self.assertEqual((voices / "1.mp3").read_bytes(), b"old")
        self.assertEqual((voices / "2.mp3").read_bytes(), b"new")

    def test_transcript_and_subtitles(self):
        self.write(f'0\t{XIAO}\t你好\n0\t{XIAO}__gentle\t先<break time="250ms"/>听听')
        audio = (SCRIPTS / "silence/48000/250ms.mp3").read_bytes()
        with patch.object(tts, "direct_synthesize", return_value=audio):
            tts.process_lines(self.work, "", "", delay=0)
        with patch.object(sys, "argv", ["concat.py", str(self.work)]):
            concat.main()
        for name in ("transcript.md", "podcast.srt", "podcast_splitted.srt"):
            text = (self.work / name).read_text(encoding="utf-8")
            self.assertIn("先听听", text)
            self.assertNotIn("__gentle", text)
            self.assertNotIn("<break", text)
            self.assertEqual(text.count(XIAO), int(name.endswith(".md")))

    def test_bundled_pauses_and_subtitle_timing(self):
        self.write(f"1\t{XIAO}\t一\n1\t{YUN}\t二")
        voices = self.work / "voices"
        voices.mkdir()
        for rate, header, size in [(24000, "ff f3 64 c4", 144), (48000, "ff fb 74 c4", 288)]:
            audio = (bytes.fromhex(header) + bytes(size - 4)) * 10
            (voices / "1.mp3").write_bytes(b"ID3\x04" + bytes(6) + audio)
            (voices / "2.mp3").write_bytes(audio)
            for preset, seconds in [(0, 0), (250, .240), (500, .504), (750, .744), (1000, 1.008)]:
                with self.subTest(rate=rate, preset=preset):
                    pause = b""
                    if preset:
                        path = SCRIPTS / "silence" / str(rate) / f"{preset}ms.mp3"
                        pause = path.read_bytes()
                        self.assertEqual({r for _, r in concat._mp3_frames(path)}, {rate})
                        self.assertAlmostEqual(concat.get_mp3_duration(path)[0], seconds)
                    args = ["concat.py", str(self.work), "--silence", str(preset)]
                    with patch.object(sys, "argv", args):
                        concat.main()
                    self.assertEqual((self.work / "podcast.mp3").read_bytes(), audio + pause + audio)
                    start = concat.format_srt_timestamp(.240 + seconds)
                    end = concat.format_srt_timestamp(.480 + seconds)
                    for filename in ("podcast.srt", "podcast_splitted.srt"):
                        self.assertIn(f"{start} --> {end}", (self.work / filename).read_text(encoding="utf-8"))

    def test_no_mismatched_pause_for_unknown_or_unsupported_rate(self):
        voice = self.work / "1.mp3"
        for data in (b"invalid", bytes.fromhex("ff fb 70 c4") + bytes(309)):
            voice.write_bytes(data)
            self.assertIsNone(concat.find_silence_file(500, voice))

    def test_failed_audio_replacement_preserves_old_take(self):
        output = self.work / "1.mp3"
        output.write_bytes(b"old")
        with patch.object(tts, "direct_synthesize", return_value=b"new"), \
                patch.object(tts.os, "replace", side_effect=OSError("write failure")):
            self.assertFalse(tts.call_tts("", "", XIAO, "替换", 1, 1, output, max_retries=1))
        self.assertEqual(output.read_bytes(), b"old")
        self.assertEqual(list(self.work.iterdir()), [output])


if __name__ == "__main__":
    unittest.main()
