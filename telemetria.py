#!/usr/bin/env python3
"""Build a compact read-only telemetry index (one sample/s) for the local viewer."""
import argparse,csv,json,math,os,pathlib,re,struct,subprocess,time
import extraer
P=pathlib.Path(__file__).resolve().parent
DEST=P/'Telemetría'

FIELDS={
 "vel":"IMU_ATTI(0):velH:C","vertical":"IMU_ATTI(0):velD",
 "pitch":"IMU_ATTI(0):pitch:C","roll":"IMU_ATTI(0):roll:C","yaw":"IMU_ATTI(0):yaw:C",
 "pct":"Battery(0):battery%","volt":"Battery(0):totalVolts","temp":"Battery(0):Temp","amp":"Battery(0):current",
 "c1":"Battery(0):cellVolts1","c2":"Battery(0):cellVolts2","c3":"Battery(0):cellVolts3","c4":"Battery(0):cellVolts4",
 "forward":"RC:Elevator","side":"RC:Aileron","turn":"RC:Rudder","throttle":"RC:Throttle","alt":"osd_data:relativeHeight"
}
def number(value):
    try:
        x=float(value)
        return round(x,3) if math.isfinite(x) else None
    except (ValueError,TypeError):
        return None
def event_desc(s):
    if re.search(r'ACT\.Takeoff',s,re.I):return "Despegue registrado"
    if re.search(r'\[M\.\s*Start\]',s,re.I):return "Arranque de motores"
    if re.search(r'\[M\.\s*Stop\]',s,re.I):return "Parada de motores"
    if re.search(r'go[ _-]?home|return[ _-]?to[ _-]?home',s,re.I):return "Evento de retorno"
    if re.search(r'low[ _-]?voltage|low[ _-]?battery',s,re.I):return "Aviso de batería"
    return None
def save(name,series,events,source,signature=None,*,directory=DEST):
    uniq=[]
    for t,label in sorted(events):
        if not any(label==old[1] and t-old[0]<1 for old in uniq[-5:]):uniq.append([round(t,1),label])
    extraer.atomic(directory/(name+'.json'),json.dumps({"rows":series,"events":uniq,"source":source,"signature":signature},ensure_ascii=False,separators=(',',':')))
def csv_index(f):
    series=[]; seen=set(); offset=None
    with f.open(newline='') as h:
        for r in csv.DictReader(h):
            tick=number(r.get('Clock:Tick#'))
            if tick is None:continue
            if offset is None:
                ot=number(r.get('Clock:offsetTime'))
                if ot is not None:offset=tick/600-ot
            if tick//600 in seen:continue
            x={k:v for k,col in FIELDS.items() if (v:=number(r.get(col))) is not None}
            if 'vertical' in x:x['vertical']=-x['vertical']
            state=r.get('osd_data:flyCState')
            if state not in ('','null',None):x['mode']=state
            if x:
                seen.add(tick//600);x['t']=round(tick/600,2);series.append(x)
    events=[];log=f.with_suffix('.log.txt')
    if log.exists() and offset is not None:
        for l in log.read_text(errors='replace').splitlines():
            m=re.match(r'\s*(-?[0-9.]+)\s*:',l)
            label=event_desc(l)
            if m and label:events.append((float(m[1])+offset,label))
    save(f.stem,series,events,"DatCon")
def dat_index(p,*,directory=DEST):
    series=[];events=[];last=-1; sig=[p.stat().st_size,p.stat().st_mtime_ns]
    tag=p.stem.upper()
    dest=directory/(tag+'.json')
    try:
        old=json.loads(dest.read_text(encoding='utf-8'))
        if old.get('source')=='DatCon' or old.get('signature')==sig:return
    except (FileNotFoundError,ValueError):pass
    marker=re.compile(rb'\x55(?:.{2}(?:\x2a\x0c|\x44\x11|\x98\x00)|.{4}\x80)',re.S)
    batt={}; rc={}
    with p.open('rb') as f:
        carry=b''
        while bit:=f.read(2<<20):
            b=carry+bit; end=len(b)-256
            for m in marker.finditer(b,0,max(0,end+5)):
                j=m.start()
                if j>=end:break
                k=b[j+1]
                if k<12 or b[j+k]!=85:continue
                t=struct.unpack_from('<I',b,j+6)[0]
                if t>600*86400:continue
                if b[j+3:j+5]==b'\x2a\x0c' and k>=54 and t//600>last:
                    d=bytes(y^(t&255) for y in b[j+10:j+54])
                    h,vx,vy,vz,pitch,roll,yaw=struct.unpack_from('<7h',d,16)
                    motor=struct.unpack_from('<h',d,42)[0]/10
                    if not (0<=motor<3276.8 and max(abs(vx),abs(vy),abs(vz))<=1000 and max(abs(pitch),abs(roll),abs(yaw))<=1800):continue
                    last=t//600
                    series.append(dict(t=round(t/600,2),alt=h/10,vel=round(math.hypot(vx,vy)/10,2),vertical=-vz/10,pitch=pitch/10,roll=roll/10,yaw=yaw/10,mode=str(d[30]&127)))
                elif b[j+3:j+6]==b'\x44\x11\x00' and k==57 and t//600 not in batt:
                    d=bytes(y^(t&255) for y in b[j+10:j+k])
                    vol,cur=struct.unpack_from('<hh',d,6); cells=struct.unpack_from('<4H',d,18)
                    if 8000<=vol<=18000 and d[11]<=100 and all(1000<=x<=4600 for x in cells):
                        batt[t//600]={'pct':d[11],'volt':vol/1000,'amp':-cur/1000,'temp':d[12],**{f'c{i+1}':v/1000 for i,v in enumerate(cells)}}
                elif b[j+3:j+6]==b'\x98\x00\x00' and k==55 and t//600 not in rc:
                    d=bytes(y^(t&255) for y in b[j+10:j+k])
                    controls=struct.unpack_from('<4h',d,4)
                    if max(map(abs,controls))<=4096:rc[t//600]=dict(zip(('side','forward','throttle','turn'),controls))
                elif b[j+5]==128:
                    d=bytes(y^(t&255) for y in b[j+10:j+k]).decode('ascii','ignore')
                    if label:=event_desc(d):events.append((t/600,label))
            carry=b[max(0,end):]
    for row in series:
        t=int(row['t'])
        row.update(batt.get(t,batt.get(t-1,{})))
        row.update(rc.get(t,{}))
    save(tag,series,events,"Telemetría del chasis",sig,directory=directory)
def after_primary():
    # Keep USB bandwidth available for the user's live GPS view.
    state=P/'estado.json'
    while True:
        try:
            if json.loads(state.read_text()).get('done'):break
        except (FileNotFoundError,ValueError):pass
        time.sleep(20)
    time.sleep(4)
    src=extraer.mount_existing(); own=None
    if not src:
        for path in pathlib.Path('/dev/disk/by-label').glob('DJI*FLY*LOG'):
            dev=path.resolve()
            info=subprocess.run(['udevadm','info','-q','property','-n',str(dev)],capture_output=True,text=True).stdout
            if 'ID_VENDOR_ID=fff1' not in info or 'ID_MODEL_ID=0009' not in info:continue
            q=subprocess.run(['udisksctl','mount','-b',str(dev),'-o','ro','--no-user-interaction'],capture_output=True,timeout=15)
            if q.returncode==0:own=dev;src=extraer.mount_existing()
            break
    if not src:
        print('No hay dron conectado; quedan disponibles los registros locales.',flush=True);return
    try:
        files=sorted((p for p in src.iterdir() if re.fullmatch(r'FLY[0-9]+\.DAT',p.name,re.I)), key=lambda p:int(p.stem[3:]),reverse=True)
        for f in files:
            try:dat_index(f);print(f.stem,'telemetría preparada',flush=True)
            except (OSError,ValueError,IndexError) as e: print(f.stem,str(e),flush=True)
    finally:
        if own:subprocess.run(['udisksctl','unmount','-b',str(own),'--no-user-interaction'],capture_output=True,timeout=15)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--usb-despues',action='store_true'); a.add_argument('--local',type=pathlib.Path)
    a.add_argument('--datcon',type=pathlib.Path,help='Carpeta opcional con CSV previamente exportados por DatCon')
    o=a.parse_args(); DEST.mkdir(exist_ok=True)
    if o.datcon:
        for f in sorted(o.datcon.glob('FLY*.csv')):csv_index(f)
    if o.local:dat_index(o.local)
    if o.usb_despues:after_primary()
