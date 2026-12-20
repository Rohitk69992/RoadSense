"""Bounded HTTP ranges for a single large archive, one local part file."""
import concurrent.futures, os, re, threading, time
import requests

def ranged(k, part, core):
    info=core.read(core.STATE)[k]
    c=core.CFG[k]
    size=c['size']
    side=part.with_suffix('.ranges.tmp')
    identity=[c['url'],c['version'],c['checksum'],size]
    marker=info.get('etag')
    if not marker or marker.startswith('W/'):
        marker=info.get('last_modified')
    if not marker or not size or size<1_000_000_000:
        return False
    resume=side.exists()
    if resume:
        m=core.read(side)
        if m['identity']!=identity or m['marker']!=marker or not part.exists() or part.stat().st_size!=size:
            if part.exists():
                core.quarantine(part)
            core.quarantine(side)
            resume=False
    if not resume:
        if part.exists() and info.get('identity')!=identity:
            core.quarantine(part)
        start=part.stat().st_size if part.exists() else 0
        if start>=size or size-start<64*core.MB:
            return False
        core.space(k,size-start,'download')
        # Check range and If-Range support before allocating a sparse work file.
        with core.request(c['url'],Range=f'bytes={start}-{start}',**{'If-Range':marker}) as r:
            if r.status_code==200:
                return False
            core.check(r.status_code==206 and r.headers.get('Content-Range')==f'bytes {start}-{start}/{size}','Probe mismatch')
        points=[start+(size-start)*i//4 for i in range(5)]
        m=dict(marker=marker,identity=identity,ranges=[[a,b] for a,b in zip(points,points[1:])],prefix=start)
        core.atomic(side,m)
        with part.open('r+b' if start else 'wb') as f:
            f.truncate(size)
    ranges=m['ranges']
    def downloaded():
        return size-sum(b-a for a,b in ranges)
    begun=last=time.monotonic()
    baseline=downloaded()
    core.space(k,0 if part.stat().st_size==size else size-baseline,'resume')
    core.update(k,state='DOWNLOADING',identity=identity,download='DOWNLOADING',
                downloaded_bytes=baseline,blocker=None,next_action='Resume ranges from sidecar and verify')
    lock=threading.Lock()
    stop=threading.Event()
    def checkpoint():
        nonlocal last
        last=time.monotonic()
        pos=downloaded()
        rate=(pos-baseline)/max(0.001,last-begun)
        core.atomic(side,m)
        core.update(k,downloaded_bytes=pos,rate_Bps=int(rate),last_action='Range offsets saved')
        print(f'{k} {pos:,} bytes {100*pos/size:.2f}% {rate/1e6:.2f} MB/s ETA {(size-pos)/max(1,rate):.0f}s',flush=True)
        if core.free()<core.BUFFER:
            core.space(k,0,'resume')
    def worker(i):
        for attempt in range(4):
            a,b=ranges[i]
            if a==b or stop.is_set():
                return
            try:
                with core.request(c['url'],Range=f'bytes={a}-{b-1}',**{'If-Range':marker}) as r:
                    if r.status_code==200:
                        raise RuntimeError('Server stopped supporting ranges')
                    core.check(r.status_code==206 and r.headers.get('Content-Range')==f'bytes {a}-{b-1}/{size}','Range mismatch')
                    core.check('html' not in r.headers.get('Content-Type','').lower(),'HTML response')
                    core.check(r.headers.get('Content-Encoding','identity')=='identity','Unexpected content encoding')
                    with part.open('r+b',buffering=0) as f:
                        f.seek(a)
                        for block in r.iter_content(core.MB):
                            if stop.is_set():
                                return
                            if not a:
                                core.check(block.startswith(b'PK\x03\x04' if k!='RDD20' else b'\x1f\x8b'),'Signature mismatch')
                            core.check(a+len(block)<=b and f.write(block)==len(block),'Short or oversized write')
                            a+=len(block)
                            with lock:
                                ranges[i][0]=a
                                if time.monotonic()-last>15:
                                    checkpoint()
                        os.fsync(f.fileno())
                if a!=b:
                    raise ConnectionError('Truncated range')
                return
            except (requests.RequestException,ConnectionError):
                if attempt==3:
                    raise
                stop.wait(5*2**attempt)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        futures=[pool.submit(worker,i) for i in range(4)]
        try:
            for f in concurrent.futures.as_completed(futures):
                f.result()
        finally:
            stop.set()
            for f in futures:
                concurrent.futures.wait([f])
            checkpoint()
    core.check(downloaded()==size,'Range gap')
    return True
