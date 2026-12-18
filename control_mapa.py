import os,pathlib,subprocess,threading,time
P=pathlib.Path(__file__).resolve().parent
UNIT='phantom3-mapa-local.service'
LOCK=threading.RLock()
PAUSE=P/'.pausa-manual'
mode='paused' if PAUSE.exists() else 'auto'
misses=0
def run(*a):
    return subprocess.run(['systemctl','--user',*a],capture_output=True,timeout=8,text=True,check=False)
def usb():
    return any(x.exists() for x in pathlib.Path('/dev/disk/by-label').glob('DJI*FLY*LOG'))
def running():
    return run('is-active','--quiet',UNIT).returncode==0
def start():
    return subprocess.run(['systemd-run','--user','--collect','--quiet','--unit='+UNIT,'--property=UMask=0077','/usr/bin/python3','-u',str(P/'extraer.py')],capture_output=True,timeout=10).returncode==0
def apply(action):
    global mode
    with LOCK:
        if action=='pause':
            mode='paused'
            PAUSE.touch()
            if running():run('stop',UNIT)
            return True
        PAUSE.unlink(missing_ok=True)
        if not usb():
            mode='waiting';return True
        if running():run('stop',UNIT)
        ok=start()
        mode='auto' if ok else 'waiting'
        return ok
def watch():
    global mode,misses
    was_working=False
    while True:
        try:
            from json import loads
            reading=not loads((P/'estado.json').read_text()).get('done',False)
            with LOCK:
                connected=usb()
                misses=0 if connected else misses+1
                if reading and running():was_working=True
                if misses>=2 and (reading or was_working or mode=='paused') and mode!='waiting':
                    if running():run('stop',UNIT)
                    mode='paused' if mode=='paused' else 'waiting'
                elif connected and mode=='waiting':
                    if not running() and start():mode='auto'
                if not reading and connected and mode=='auto':was_working=False
        except (OSError,ValueError,subprocess.SubprocessError):pass
        time.sleep(3)
