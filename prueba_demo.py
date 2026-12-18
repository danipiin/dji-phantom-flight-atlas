import json,pathlib,shutil,subprocess,sys,tempfile,unittest
from urllib.error import HTTPError
from urllib.request import urlopen,Request

class DemoIntegration(unittest.TestCase):
    def test_demo_cannot_see_local_data_or_write_files(self):
        src=pathlib.Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            for name in ('extraer.py','demo.py','visor.html'):
                shutil.copyfile(src/name,root/name)
            # If the server accidentally serves the working copy's telemetry, fail.
            (root/'estado.json').write_text('{"status":"DO NOT SERVE"}')
            (root/'Telemetría').mkdir()
            (root/'Telemetría'/'FLY999.json').write_text('{"sensitive":"DO NOT SERVE"}')
            before=sorted(p.relative_to(root) for p in root.rglob('*'))
            with subprocess.Popen([sys.executable,'-B',str(root/'extraer.py'),'--demo'],
                                  stdout=subprocess.PIPE,text=True,cwd=root) as p:
                try:
                    url=p.stdout.readline().strip()
                    self.assertTrue(url.startswith('http://127.0.0.1:'))
                    with urlopen(url+'estado.json',timeout=3) as st:
                        state=json.load(st)
                    self.assertIn('simulados',state['status']); self.assertEqual(len(state['routes']),3)
                    with urlopen(url+'telemetria/FLY001.json',timeout=3) as t:
                        self.assertEqual(json.load(t)['source'],'Simulación')
                    with self.assertRaises(HTTPError) as err:
                        urlopen(url+'telemetria/FLY999.json',timeout=3)
                    self.assertEqual(err.exception.code,404)
                    err.exception.close()
                    with self.assertRaises(HTTPError) as err:
                        urlopen(Request(url+'resume',method='POST'),timeout=3)
                    self.assertEqual(err.exception.code,403)
                    err.exception.close()
                finally:
                    p.terminate()
            self.assertEqual(before,sorted(p.relative_to(root) for p in root.rglob('*')))
if __name__=='__main__':unittest.main()
