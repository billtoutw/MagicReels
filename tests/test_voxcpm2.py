import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
import wave

from magicreels.voxcpm2 import SAMPLE_RATE, main


class VoxCPM2Tests(TestCase):
    def test_main_plans_without_runtime_and_preserves_pcm_with_gap(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            script, plan = root / "script.txt", root / "segments.json"
            displays = ["先確認口白。也聽整體語氣。", "接著預覽。"]
            original = "\n".join(displays).encode("utf-8")
            script.write_bytes(original)
            plan.write_text(json.dumps(displays), encoding="utf-8")
            args = ["magicreels-voxcpm2", "--script", str(script), "--segments", str(plan)]
            preview = root / "plan"
            with patch("sys.argv", args + ["--out", str(preview), "--plan-only"]), \
                 patch("magicreels.voxcpm2.open_session") as loader:
                main()
                loader.assert_not_called()
            self.assertEqual((preview / "display-script.txt").read_bytes(), original)
            self.assertEqual(json.loads((preview / "generation-plan.json").read_text())["segments"], displays)

            pcm = b"\x00\x10" * (SAMPLE_RATE // 2)
            session = Mock()
            session.get.side_effect = [{"pcm": pcm, "sr": SAMPLE_RATE, "spoken": text} for text in displays]
            out = root / "voice"
            with patch("sys.argv", args + ["--out", str(out), "--voice", "id"]), \
                 patch("magicreels.voxcpm2.open_session", return_value=(session, {})) as loader:
                main()
                loader.assert_called_once_with("id", displays)
                session.stop.assert_called_once()
            with wave.open(str(out / "narration.wav"), "rb") as wav:
                self.assertEqual(wav.getparams()[:3], (1, 2, SAMPLE_RATE))
                self.assertEqual(wav.readframes(wav.getnframes()), pcm + bytes(2 * 7680) + pcm)
            manifest = json.loads((out / "audio-map.json").read_text())
            self.assertEqual([part["display"] for part in manifest["parts"]], displays)
            self.assertEqual(manifest["human_audition"], "pending")
            self.assertEqual((out / "synthesis-input.txt").read_text(), "\n\n".join(displays) + "\n")
