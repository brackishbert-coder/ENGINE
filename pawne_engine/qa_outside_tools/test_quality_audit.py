"""Independent decoder compatibility tests (FFmpeg/ffprobe for QA only)."""
import shutil
import tempfile
import unittest
from pathlib import Path
from quality_audit import audit

class QualityTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'independent FFmpeg QA binaries unavailable')
    def test_native_director_mp4_decodes_and_seeks(self):
        from example_director import build_director, tone
        from director_bridge import render_director_mp4
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/'generated_quality_test.mp4'
            render_director_mp4(build_director(),source,fps=12,width=720,height=480,pcm_provider=tone)
            result=audit(source,Path(tmp)/'report.json')
        self.assertTrue(result['pass'],result['failed_checks'])
        self.assertEqual((result['video']['resolution']),[720,480])
        self.assertEqual(result['video']['frames_declared'],23)

if __name__=='__main__': unittest.main()
