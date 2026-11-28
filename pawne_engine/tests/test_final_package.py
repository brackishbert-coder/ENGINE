"""Test CLI gate, engine availability and reproducible render without media inputs."""
import argparse
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from pawne_engine.cli import checked_path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

class TestFinalPackage(unittest.TestCase):
    def test_ascii_accepts_regular_filename_and_period(self):
        self.assertEqual(checked_path('demo.1.mp4'), Path('demo.1.mp4'))
    def test_unicode_filename_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError): checked_path('doodl\u00e9.mp4')
    def test_unicode_extension_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError): checked_path('demo.m\u04404')
    def test_unicode_period_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError): checked_path('demo\uff0emp4')
    def test_check_runs_without_assets(self):
        proc=subprocess.run([sys.executable,'-m','pawne_engine.cli','--check'],
                             capture_output=True,text=True,cwd=ROOT)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertIn('READY',proc.stdout)
    def test_missing_content_fails_clearly(self):
        with tempfile.TemporaryDirectory() as d:
            proc=subprocess.run([sys.executable,'-m','pawne_engine.cli',
                     '--director-script',str(Path(d)/'none.py'),'--output',str(Path(d)/'x.mp4')],
                     capture_output=True,text=True,cwd=ROOT)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn('not found',proc.stderr)
    def test_nonascii_cli_fails_before_file_access(self):
        proc=subprocess.run([sys.executable,'-m','pawne_engine.cli',
                             '--director-script','non\u00e9.py','--output','x.mp4'],
                             capture_output=True,text=True,cwd=ROOT)
        self.assertNotEqual(proc.returncode,0)
        self.assertIn('7-bit ASCII',proc.stderr)

if __name__ == '__main__': unittest.main()
