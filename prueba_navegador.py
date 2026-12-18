import pathlib
import shutil
import subprocess
import tempfile
import unittest

CHECK = r"""
function need(condition, message) { if (!condition) throw new Error(message); }
function frame(bytes, start, tick, altitude) {
  const size=54, v=new DataView(bytes.buffer);
  bytes[start]=0x55;bytes[start+1]=size;bytes[start+3]=0x2a;bytes[start+4]=0x0c;
  v.setUint32(start+6,tick,true);
  const x=new Uint8Array(44),p=new DataView(x.buffer);
  p.setFloat64(0,0.12,true);p.setFloat64(8,0.34+tick/1000000000,true);
  p.setInt16(16,altitude*10,true);p.setInt16(42,Math.round(tick/60),true);
  for(let i=0;i<44;i++)bytes[start+10+i]=x[i]^(tick&255);
  bytes[start+size]=0x55;
}
async function main(){
  const source=new Uint8Array(840);
  frame(source,20,600,0);frame(source,96,1200,2);frame(source,240,1800,3);
  frame(source,490,2400,4);frame(source,700,3000,6);
  const f={name:'FLY153.DAT',size:source.length,slice(a,b){return {async arrayBuffer(){return source.slice(a,b).buffer;}};}};
  const known=AtlasDAT.newestFirst([{name:'FLY151.DAT'},f,{name:'FLY152.dat'},{name:'Other.txt'}]);
  need(known.map(v=>v.name.toUpperCase()).join('/')==='FLY153.DAT/FLY152.DAT/FLY151.DAT','numerical descending filter');
  let pts=[], progress=[];
  for await(const b of AtlasDAT.reverseDAT(f,{blockSize:256})) {pts.push(...b.samples);progress.push(b.consumed);}
  need(pts.map(p=>p.t).join(',')==='5,4,3,2,1','reverse block boundary without loss');
  need(progress[0]<progress.at(-1)&&progress.at(-1)===source.length,'independent byte increments');
  const r=AtlasDAT.trajectories([{name:'FLY153',points:pts}]);
  need(r.length===1&&r[0].points[0].t===1&&r[0].points.at(-1).t===5,'track drawn in forward order');
  need(AtlasDAT.trajectories([{name:'FLY153',points:pts.map(p=>({...p,motor:0,alt:0,lat:12,lon:12}))}]).length===0,'no ground track');
  let reads=0;
  for await(const b of AtlasDAT.reverseDAT(f,{blockSize:256,cancelled:()=>reads>0})) reads++;
  need(reads===1,'cancelled read stops before requesting next block');
}
main().catch(e=>{ if(typeof process !== 'undefined'){console.error(e);process.exitCode=1;}else{logError(e);imports.system.exit(1);}});
"""

class BrowserDAT(unittest.TestCase):
    def test_reverse_read_and_progress(self):
        interpreter=shutil.which('node') or shutil.which('gjs')
        if not interpreter:
            self.skipTest('Node.js or GJS required')
        root=pathlib.Path(__file__).parent
        with tempfile.TemporaryDirectory() as d:
            js=pathlib.Path(d)/'test.js'
            js.write_text((root/'experimental'/'lector.js').read_text() + CHECK)
            subprocess.run([interpreter,str(js)],timeout=10,check=True)
    def test_serial_permission_has_no_io(self):
        interpreter=shutil.which('node') or shutil.which('gjs')
        if not interpreter:
            self.skipTest('Node.js or GJS required')
        root=pathlib.Path(__file__).parent
        js=(root/'experimental'/'serie.js').read_text() + r"""
async function verify(){
  let requests=0, opens=0;
  const p={getInfo:()=>({usbVendorId:0xfff0,usbProductId:8}),open(){opens++;throw Error('no I/O');}};
  const api={
    async requestPort({filters}) {
      requests++;
      if(filters.length!==1||filters[0].usbVendorId!==0xfff0||filters[0].usbProductId!==8)throw Error('filter');
      return p;
    },
    async getPorts(){return [{getInfo:()=>({usbVendorId:1,usbProductId:2})},p];}
  };
  if((await AtlasSerial.existing(api)).usbId!=='fff0:0008'||requests!==0)throw Error('passive enumeration');
  if((await AtlasSerial.request(api)).status!=='granted'||requests!==1||opens!==0)throw Error('permission only');
  if((await AtlasSerial.request({requestPort:async()=>({getInfo:()=>({usbVendorId:1,usbProductId:2})})})).status!=='wrong-device')throw Error('unexpected port');
  if((await AtlasSerial.request({requestPort:async()=>{throw {name:'NotFoundError'};}})).status!=='not-selected')throw Error('cancel');
}
verify().catch(e=>{ if(typeof process !== 'undefined'){console.error(e);process.exitCode=1;}else{logError(e);imports.system.exit(1);}});
"""
        with tempfile.TemporaryDirectory() as d:
            script=pathlib.Path(d)/'serial.js'
            script.write_text(js,encoding='utf-8')
            subprocess.run([interpreter,str(script)],timeout=10,check=True)

if __name__=='__main__':unittest.main()
