import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import extraer

class Progress(unittest.TestCase):
    def test_newest_first_and_independent_progress(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); src=root/'src'; src.mkdir(); out=root/'out'; out.mkdir()
            for n,size in ((152,10),(151,20),(153,40)):
                (src/f'FLY{n}.DAT').write_bytes(b'x'*size)
            seen=[]; states=[]
            def packet(f):
                seen.append(Path(f.name).stem)
                size=Path(f.name).stat().st_size
                for tick in (3000,2400,1800):
                    yield (tick,tick/600,1.,1.,2.)
                yield -(size//2)
                yield -(size-size//2)
            def capture(path,content):
                if path.name=='estado.json':
                    states.append(json.loads(content))
                else: path.write_text(content)
            with patch.object(extraer,'DATA',root),patch.object(extraer,'OUT',out),patch.object(extraer,'packets',packet),patch.object(extraer,'atomic',capture),patch.object(extraer.time,'monotonic',side_effect=range(3,100,3)):
                extraer.exporter(src)
            self.assertEqual(seen,['FLY153','FLY152','FLY151'])
            progress=next(s for s in states if s.get('current',{}).get('name')=='FLY153' and s['current']['percent']==50)
            self.assertEqual(progress['percent'],28.6)
            self.assertEqual(progress['current']['points'],3)
            self.assertEqual(progress['records'],{'processed':0,'total':3})
            self.assertTrue(progress['routes'],'route must be visible before the file has completed')
            self.assertEqual(states[-1]['percent'],100)
            self.assertEqual(states[-1]['records'],{'processed':3,'total':3})
            self.assertNotIn('current',states[-1])
if __name__=='__main__':unittest.main()
