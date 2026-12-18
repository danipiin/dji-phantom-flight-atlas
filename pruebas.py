import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import extraer
class Export(unittest.TestCase):
    def test_resume_newest_first_and_skip_completed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); src=root/'src'; src.mkdir(); out=root/'out'; out.mkdir()
            for n in (10,9,8): (src/f'FLY{n}.DAT').write_bytes(b'x')
            seen=[]
            def packet(f):
                seen.append(Path(f.name).stem)
                yield (600,1.,1.,1.,2.)
            with patch.object(extraer,'DATA',root),patch.object(extraer,'OUT',out),patch.object(extraer,'packets',packet):
                extraer.exporter(src)
                self.assertEqual(seen,['FLY10','FLY9','FLY8'])
                (src/'FLY11.DAT').write_bytes(b'x')
                (out/'FLY8.json').unlink();seen.clear()
                extraer.exporter(src)
                self.assertEqual(seen,['FLY11','FLY8'])
    def test_stationary_ground_is_not_drawn(self):
        rows=[(600*i,0.,1.,1.,0.) for i in range(10,0,-1)]
        self.assertEqual(extraer.make_routes([('FLY001',rows)]),[])
if __name__=='__main__':unittest.main()
