import os
from pathlib import Path
import unittest
from unittest.mock import patch

import windows_atlas


class WindowsAtlasTest(unittest.TestCase):
    def test_selects_unique_dji_drive(self):
        roots = ['C:\\', 'D:\\', 'E:\\']
        labels = dict(zip(roots, ('Windows', 'DJI FLY LOG ', '')))
        self.assertEqual(windows_atlas.select_volume(roots, labels.get), Path(roots[1]))
        self.assertIsNone(windows_atlas.select_volume(roots, lambda _: 'DJI FLY LOG'))

    def test_native_apis(self):
        if os.name != 'nt':
            self.skipTest('Win32 only')
        roots, label = windows_atlas.drives_and_label()
        system = os.environ.get('SystemDrive', 'C:') + '\\'
        self.assertIn(system.upper(), [root.upper() for root in roots])
        self.assertTrue(label(system) is not None)

    def test_matching_label_ignores_missing_drive(self):
        self.assertIsNone(windows_atlas.select_volume(['E:\\'], lambda _: None))

    def test_data_directory_is_separate(self):
        with patch.dict(os.environ, {'LOCALAPPDATA': str(Path.home() / 'test app data')}):
            self.assertEqual(windows_atlas.data_dir(), Path.home() / 'test app data' / 'Phantom Flight Atlas')

    @unittest.skipUnless(os.name == 'nt', 'Windows integration')
    def test_extract_from_volume_path_without_source_writes(self):
        import json
        import math
        import struct
        import subprocess
        import sys
        import tempfile
        import time
        from urllib.error import HTTPError
        from urllib.request import urlopen

        def packet(t):
            body = bytearray(44)
            struct.pack_into('<ddh',body,0,math.radians(3),math.radians(4),20)
            struct.pack_into('<h',body,42,t//60)
            return b'\x55\x36\x00\x2a\x0c\x00' + struct.pack('<I',t) + bytes(v ^ (t & 255) for v in body)

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = root / 'logs sin escritura'
            source.mkdir()
            original = b''.join(packet(t) for t in (600,1200,1800,2400)) + b'\x55' + bytes(512)
            logs = source / 'FLY001.DAT'
            logs.write_bytes(original)
            data = root / 'app data'
            env = dict(os.environ, LOCALAPPDATA=str(data))
            script = Path(__file__).with_name('extraer.py')
            with subprocess.Popen([sys.executable,'-B',str(script),'--origen',str(source)],
                                  stdout=subprocess.PIPE, text=True, env=env) as proc:
                try:
                    url = proc.stdout.readline().strip()
                    self.assertTrue(url.startswith('http://127.0.0.1:'))
                    deadline = time.monotonic() + 8
                    while time.monotonic() < deadline:
                        try:
                            with urlopen(url+'telemetria/FLY001.json',timeout=2) as res:
                                self.assertTrue(json.load(res)['rows'])
                            break
                        except HTTPError as exc:
                            self.assertEqual(exc.code,404)
                            exc.close()
                            time.sleep(.05)
                    else:
                        self.fail('No se generó telemetría')
                    with urlopen(url+'estado.json',timeout=2) as res:
                        state = json.load(res)
                    self.assertTrue(state['done'])
                    self.assertTrue(state['routes'])
                    self.assertEqual(state['percent'],100)
                    self.assertTrue((data / 'Phantom Flight Atlas' / 'Registros GPS' / 'FLY001.csv').is_file())
                    self.assertEqual(list(source.iterdir()),[logs])
                    self.assertEqual(logs.read_bytes(),original)
                finally:
                    proc.terminate()
