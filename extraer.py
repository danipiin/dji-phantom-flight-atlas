#!/usr/bin/env python3
"""Read Phantom 3 .DAT flight coordinates newest first; no writes to the DJI volume."""
import argparse,csv,functools,hmac,http.server,json,math,os,pathlib,re,secrets,struct,threading,time
P=pathlib.Path(__file__).resolve().parent
DATA=P
OUT=DATA/'Registros GPS'
SIG=re.compile(rb'\x55.{2}\x2a\x0c',re.S)
BLOCK=1<<20
def packets(f):
    end=f.seek(0,2)
    while end:
        start=max(0,end-BLOCK)
        f.seek(start)
        b=f.read(end-start+256)
        starts=[m.start() for m in SIG.finditer(b,0,min(len(b),end-start+4)) if m.start()<end-start]
        for j in reversed(starts):
            if j+54>=len(b): continue
            n=b[j+1]
            if n<54 or j+n>=len(b) or b[j+n]!=85: continue
            t=struct.unpack_from('<I',b,j+6)[0]
            key=t&255
            if t>600*86400:continue
            d=bytes(x^key for x in b[j+10:j+54])
            lo,la,h=struct.unpack_from('<ddh',d)
            motor=struct.unpack_from('<h',d,42)[0]/10
            if not (0<=motor<3276.8 and math.isfinite(lo) and math.isfinite(la)
                    and abs(la)<=math.pi/2 and abs(lo)<=math.pi and (abs(la)+abs(lo)>1e-7)):continue
            yield t,motor,round(math.degrees(la),8),round(math.degrees(lo),8),h/10
        yield -(end-start)
        end=start
def atomic(p,s):
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(s,encoding='utf-8')
    for attempt in range(6):
        try:
            tmp.replace(p)
            return
        except PermissionError:
            if os.name!='nt' or attempt==5:raise
            time.sleep(.025 * (attempt+1))
def make_routes(chunks):
    groups=[]; part=[]; tags=[]; last=None; name=''
    def flush():
        nonlocal part,tags
        if not part:return
        # A map alone cannot prove takeoff; use height/elapsed motor evidence.
        lengths=[abs(part[i][2]-part[i-1][2])+abs(part[i][3]-part[i-1][3]) for i in range(1,len(part))]
        dt=(part[0][0]-part[-1][0])/600
        airborne=max(x[4] for x in part)>1.2 or min(x[4] for x in part)<-1.2 or sum(lengths)>.00014
        if dt>=2 and airborne:
            groups.append({'id':tags[0]+'-'+str(round(part[0][0]/600)), 'logs':' / '.join(tags),
                'seconds':round(dt),'points':[[x[2],x[3],x[4],round(x[0]/600,1)] for x in reversed(part)]})
        part=[]; tags=[]
    for name,rows in chunks:
        for x in rows:
            if last:
                dt=(last[0]-x[0])/600; dm=last[1]-x[1]
                if dt<=0 or dt>3.5 or dm<0 or abs(dt-dm)>0.8:
                    flush()
                elif dm<0.25 and dt>=.7:
                    flush(); last=x; continue
            if not tags or tags[-1]!=name:tags.append(name)
            part.append(x); last=x
    flush()
    return groups
def flight_files(src):
    return sorted(((int(m[1]),p) for p in src.iterdir()
        if (m:=re.fullmatch(r'FLY([0-9]+)\.DAT',p.name,re.I)) and p.is_file()),reverse=True)
def exporter(src):
    files=flight_files(src)
    total=sum(p.stat().st_size for _,p in files)
    chunks=[]; errors=[]; done=0
    def publish(msg,finished=False,inflight=0,record=None,number=0,length=0,points=0,processed=0):
        routes=make_routes(chunks)
        state={'status':msg, 'done':finished,'routes':routes,'errors':errors,
               'percent':round(100*(done+inflight)/total,1) if total else 0,
               'records':{'processed':processed,'total':len(files)}}
        if record:
            state['current']={'name':record,'number':number,'points':points,
                              'percent':round(100*inflight/length,1) if length else 0}
        atomic(DATA/'estado.json',json.dumps(state,separators=(',',':'),ensure_ascii=False))
    if not files:
        publish('No encontré archivos FLY en esa unidad.',True);return
    publish(f'{len(files)} registros detectados. Leyendo del más reciente al más antiguo…')
    for idx,(_,p) in enumerate(files,1):
        blockcount=0; length=p.stat().st_size; points=0
        gps=[]; chunks.append((p.stem,gps))
        cache=OUT/(p.stem+'.json'); table=OUT/(p.stem+'.csv'); tmp=table.with_suffix('.csv.parcial')
        sig=[length,p.stat().st_mtime_ns]
        try:
            if cache.exists() and table.exists():
                c=json.loads(cache.read_text(encoding='utf-8'))
                if c.get('version')==1 and c.get('file')==sig:
                    gps.extend(c['samples']); done+=length
                    publish(f'{p.stem} · ya extraído',processed=idx);continue
            publish(f'Leyendo {p.stem}…',record=p.stem,number=idx,length=length,processed=idx-1)
            with p.open('rb') as binary,tmp.open('w',newline='',encoding='utf-8') as stream:
                w=csv.writer(stream); w.writerow(['segundos_sesion','motor_acumulado_s','latitud','longitud','altura_relativa_m'])
                last=None; last_second=None; started=0.; points=0
                for item in packets(binary):
                    if isinstance(item,int):
                        blockcount-=item; now=time.monotonic()
                        if now-started>=1.5:
                            publish(f'Leyendo {p.stem}…',inflight=blockcount,record=p.stem,number=idx,length=length,points=points,processed=idx-1)
                            started=now
                        continue
                    t,m,la,lo,h=item
                    if last is not None and t>=last:continue
                    last=t; points+=1; w.writerow((t/600,m,la,lo,h))
                    if t//600!=last_second: gps.append(item);last_second=t//600
                stream.flush(); os.fsync(stream.fileno())
            tmp.replace(table)
            atomic(cache,json.dumps({'version':1,'file':sig,'samples':gps},separators=(',',':')))
        except (OSError,ValueError,TypeError) as e:
            errors.append(f'{p.stem}: {e}')
        done+=length
        publish(f'{p.stem} · lectura terminada',processed=idx)
    publish(f'Extracción completada: {len(files)-len(errors)} de {len(files)} registros.',True,processed=len(files))
def mount_existing():
    if os.name=='nt':
        from windows_atlas import find_log_volume
        return find_log_volume()
    import subprocess
    data=json.loads(subprocess.check_output(['lsblk','-J','-o','LABEL,MOUNTPOINTS,RO'],text=True))
    def visit(ds):
        for d in ds:
            if d.get('label')=='DJI FLY LOG':
                m=next((x for x in d.get('mountpoints',[]) if x),None)
                if m:return pathlib.Path(m)
            p=visit(d.get('children',[]))
            if p:return p
    return visit(data['blockdevices'])
def main():
    global DATA, OUT
    os.umask(0o077)
    ap=argparse.ArgumentParser()
    ap.add_argument('--origen',type=pathlib.Path)
    ap.add_argument('--enlace',default='Abrir mapa.url')
    ap.add_argument('--ver',action='store_true',help='Abre el mapa guardado sin leer el dron')
    ap.add_argument('--control',action='store_true')
    ap.add_argument('--demo',action='store_true',help='Abre tres vuelos simulados sin leer ni escribir registros locales')
    ap.add_argument('--abrir',action='store_true',help='Abre el visor en el navegador predeterminado')
    a=ap.parse_args()
    if os.name=='nt' and a.control:
        ap.error('--control requiere los servicios de Linux')
    if os.name=='nt' and not a.demo:
        import sys
        from windows_atlas import data_dir
        if sys.version_info < (3, 11):
            ap.error('El modo Windows requiere Python 3.11 o posterior')
        DATA=data_dir().resolve()
        OUT=DATA/'Registros GPS'
    if a.demo and (a.control or a.ver or a.origen):
        ap.error('--demo no se combina con --control, --ver o --origen')
    if a.demo:
        from demo import fixtures
        demo_state,demo_telemetry=fixtures()
    elif os.name!='nt':
        OUT.mkdir(exist_ok=True)
    if a.control: import control_mapa
    token=secrets.token_urlsafe(24)
    html=P/'visor.html'
    class Serve(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            if not a.control or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}' or self.headers.get('Origin')!=f'http://127.0.0.1:{self.server.server_port}':
                self.send_error(403);return
            root,sep,action=self.path[1:].partition('/')
            if not hmac.compare_digest(root,token) or not sep or action not in ('pause','resume'):
                self.send_error(404);return
            ok=control_mapa.apply(action)
            self.send_response(204 if ok else 503); self.end_headers()
        def do_GET(self):
            if self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}':
                self.send_error(403);return
            root,sep,asset=self.path.partition('?')[0][1:].partition('/')
            if not hmac.compare_digest(root,token) or not sep or (asset not in ('','estado.json') and not re.fullmatch(r'telemetria/FLY[0-9]+\.json',asset)):
                self.send_error(404);return
            if not asset: body=html.read_bytes()
            elif a.demo:
                if asset=='estado.json':
                    d=demo_state
                else:
                    d=demo_telemetry.get(pathlib.PurePosixPath(asset).stem)
                    if d is None:self.send_error(404);return
                body=json.dumps(d,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
            else:
                p=DATA/'estado.json'
                if asset.startswith('telemetria/'):
                    p=DATA/'Telemetría'/asset.split('/')[-1]
                    if not p.exists():self.send_error(404);return
                    body=p.read_bytes()
                else:
                    d=json.loads(p.read_bytes()) if p.exists() else {'status':'Esperando datos','routes':[]}
                    if a.control:
                        d['control']=control_mapa.mode
                        previews=P/'rutas-locales.json'
                        if previews.exists():
                            tagged={name for route in d['routes'] for name in route['logs'].split(' / ')}
                            d['routes']+= [r for r in json.loads(previews.read_bytes()) if not tagged.intersection(r['logs'].split(' / '))]
                            # Keep native newest-first order within each file.
                            d['routes'].sort(key=lambda r:max(int(x[3:]) for x in r['logs'].split(' / ')),reverse=True)
                    body=json.dumps(d,ensure_ascii=False,separators=(',',':')).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type','application/json; charset=utf-8' if asset else 'text/html; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src https://www.ign.es; base-uri 'none'; frame-ancestors 'none'")
            self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def log_message(self,*a):pass
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),Serve)
    url=f'http://127.0.0.1:{srv.server_port}/{token}/'
    src=None
    lock=None
    if os.name=='nt' and not a.demo:
        import msvcrt
        try:
            src=(a.origen or (None if a.ver else mount_existing()))
            if a.origen and not a.origen.is_dir():
                ap.error('--origen debe indicar una carpeta o unidad existente')
            if src and DATA.is_relative_to(src.resolve()):
                ap.error('La carpeta de datos no puede estar dentro de la unidad o carpeta de origen')
            OUT.mkdir(parents=True,exist_ok=True)
            lock=(DATA/'atlas.lock').open('a+b')
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as e:
            ap.error(f'No se pudo acceder al origen o abrir los datos locales. ¿Hay otra ventana de Atlas activa? {e}')
    if not a.demo:
        target=DATA/a.enlace
        if os.name=='nt' and target.parent.resolve()!=DATA:
            ap.error('--enlace solo admite un nombre de archivo en Windows')
        atomic(target,'[InternetShortcut]\nURL='+url+'\n')
    print(url,flush=True)
    if a.abrir:
        import webbrowser
        threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
    if not (a.ver or a.demo):
        if os.name!='nt':
            src=a.origen or mount_existing()
        own_dev=None
        if os.name!='nt' and not src and not a.origen:
            import subprocess
            for dev in pathlib.Path('/dev/disk/by-label').glob('DJI*FLY*LOG'):
                device=dev.resolve()
                props=subprocess.run(['udevadm','info','-q','property','-n',str(device)],capture_output=True,text=True).stdout
                if 'ID_VENDOR_ID=fff1' not in props or 'ID_MODEL_ID=0009' not in props:
                    continue
                try:
                    subprocess.run(['udisksctl','mount','-b',str(device),'-o','ro','--no-user-interaction'],check=True,timeout=12,capture_output=True)
                    own_dev=device;src=mount_existing()
                except (OSError,subprocess.SubprocessError):pass
                break
        def work():
            try:
                if not src or not src.is_dir():
                    atomic(DATA/'estado.json',json.dumps({'status':'No se detectó DJI FLY LOG. Conecta el dron en modo de datos de vuelo y vuelve a abrir el extractor.','routes':[],'done':True}))
                    return
                exporter(src)
                if os.name=='nt':
                    from telemetria import dat_index
                    dest=DATA/'Telemetría'
                    dest.mkdir(exist_ok=True)
                    for _,record in flight_files(src):
                        try:dat_index(record,directory=dest)
                        except (OSError,ValueError,IndexError) as e:
                            print(f'{record.name} · telemetría no disponible: {e}',flush=True)
            except Exception as e:
                atomic(DATA/'estado.json',json.dumps({'status':f'La extracción se interrumpió: {e}','routes':[],'done':True}))
            finally:
                if own_dev:
                    import subprocess
                    subprocess.run(['udisksctl','unmount','-b',str(own_dev),'--no-user-interaction'],capture_output=True,timeout=15)
        threading.Thread(target=work,daemon=True).start()
    if a.control:threading.Thread(target=control_mapa.watch,daemon=True).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        srv.server_close()
        if lock:lock.close()
if __name__=='__main__':main()
