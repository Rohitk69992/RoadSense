"""RoadSense Phase 1.2. Local, sequential and resumable."""
import json, hashlib, os, shutil, subprocess, sys, time, uuid, argparse
from datetime import datetime, timezone
from urllib.parse import urlsplit
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data'
REPORT = ROOT / 'reports/dataset_acquisition'
STATE = REPORT / 'progress.json'
BUFFER = 30_000_000_000
MB = 1024**2
# Cache only a successful official redirect in memory, never a signed URL on disk.
_redirects = {}

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

CFG = read(Path(__file__).with_name('sources.json'))

def atomic(p, value):
    tmp = p.with_suffix(p.suffix+'.tmp')
    with tmp.open('w', encoding='utf8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(p)

def check(ok, reason):
    if not ok:
        raise ValueError(reason)

def free():
    return shutil.disk_usage(DATA).free

def archive(k):
    c = CFG[k]
    return DATA/'archives'/c['folder']/c['filename']

def final(k):
    c = CFG[k]
    return DATA/c['role']/c['folder']

def init():
    check(sys.platform=='win32','Requires local Windows')
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
    check(Path(git('rev-parse','--show-toplevel')).resolve()==ROOT,'Wrong repository')
    check(git('remote','get-url','origin').removesuffix('.git').lower()=='https://github.com/rohitk69992/roadsense','Wrong remote')
    check(not git('ls-files','--','data'),'Data tracked in Git')
    for sub in ['archives','raw','external_evaluation','temporary','supplementary','manifests','quarantine','processed']:
        git('check-ignore','data/'+sub+'/probe')
        (DATA/sub).mkdir(parents=True,exist_ok=True)
    REPORT.mkdir(exist_ok=True,parents=True)
    state = read(STATE) if STATE.exists() else {}
    for k,c in CFG.items():
        archive(k).parent.mkdir(exist_ok=True)
        state.setdefault(k,dict(id=k,version=c['version'],url=c['url'],expected_bytes=c['size'],
            downloaded_bytes=0,state='PENDING',download='PENDING',verification='PENDING',
            publisher='PENDING',sha256=None,extraction='PENDING',inventory='PENDING',
            last_action='Preflight',blocker=None,next_action='Download',initial_free=free()))
    atomic(STATE,state)

def update(k, **fields):
    state=read(STATE)
    state[k].update(fields, updated=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    atomic(STATE,state)
    if 'state' in fields:
        print(k,fields['state'],fields.get('blocker') or '',flush=True)

def space(k,needed,action):
    left=free()
    update(k,**{action+'_free':left,action+'_required':needed})
    if left<BUFFER+needed:
        raise RuntimeError(f'{action} needs {BUFFER+needed-left} additional bytes, free {left}, planned {needed}, buffer {BUFFER}')

def quarantine(path):
    path.rename(DATA/'quarantine'/(path.name+'.'+uuid.uuid4().hex))

def request(url,method='GET',**headers):
    r=requests.request(method,_redirects.get(url,url),stream=True,timeout=(20,100),allow_redirects=True,
                       headers={'Accept-Encoding':'identity',**headers})
    check(all(urlsplit(h.url).scheme=='https' for h in [*r.history,r]),'Insecure redirect')
    if r.status_code in [401,403,429]:
        r.close()
        raise RuntimeError('Access restricted HTTP '+str(r.status_code))
    r.raise_for_status()
    if url.endswith('/file_downloaded'):
        if 'json' in r.headers.get('Content-Type','').lower():
            r.close()
            raise ConnectionError('Publisher returned a gateway response instead of a file')
        if (r.status_code in [200,206] and urlsplit(r.url).hostname==
                'prod-dcd-datasets-public-files-eu-west-1.s3.eu-west-1.amazonaws.com'
                and (method=='GET' or not urlsplit(r.url).query)):
            _redirects[url]=r.url
    return r

def metadata(k):
    c=CFG[k]
    if k=='BN':
        endpoint='https://api.github.com/repos/'+c['source'].split('github.com/')[1]+'/git/trees/'+c['version']+'?recursive=1'
    elif 'zenodo.org' in c['url']:
        endpoint=c['url'].split('/files/')[0]
    else:
        endpoint='https://data.mendeley.com/public-api/datasets/'+c['source'].split('/')[-2]+'/files?folder_id=root&version='+c['version']
    with request(endpoint) as r:
        meta=r.json()
    mode='live publisher API'
    if isinstance(meta,dict) and meta.get('error') in [500,502,503,504]:
        # Mendeley sometimes returns an upstream failure in an HTTP 200 response.
        cached=DATA/'manifests'/(k+'.phase11.json')
        if not cached.exists():
            raise ConnectionError('Publisher metadata temporarily unavailable')
        response=read(cached)
        check(response['url']==endpoint,'Wrong cached source')
        mode='Phase 1.1 publisher response, API error '+str(meta['error'])+', live file HEAD'
        meta=response['data']
    update(k,metadata_mode=mode)
    if k=='BN':
        check(not meta['truncated'] and meta['sha']==c['version'],'Incomplete Git tree')
        blobs={b['path']:b for b in meta['tree'] if b['type']=='blob'}
        check(all(b['type']=='tree' or b['mode']=='100644' for b in meta['tree']),'Unexpected Git mode')
        check(all(v['size']>1024 for n,v in blobs.items() if n.lower().endswith('.jpg')),'Possible LFS pointers')
        check('.gitattributes' not in blobs,'Inspect Git LFS attributes')
        update(k,tree_bytes=sum(v['size'] for v in blobs.values()),tree_blobs=len(blobs))
    elif 'zenodo.org' in c['url']:
        item=next(b for b in meta['files'] if b['key']==c['filename'])
        check(item['size']==c['size'] and item['checksum']==c['checksum'] and item['links']['self']==c['url'],'Zenodo metadata drift')
        check(meta['metadata']['version'].lower()==c['version'].lower(),'Release mismatch')
    else:
        item=next(b['content_details'] for b in meta if b['filename']==c['filename'])
        check(item['size']==c['size'] and item['sha256_hash']==c['checksum'] and item['download_url']==c['url'],'Mendeley metadata drift')
    atomic(DATA/'manifests'/(k+'.publisher.json'),meta)
    probe=request(c['url'],'HEAD')
    fallback=c['size'] and (int(probe.headers.get('Content-Length') or c['size'])!=c['size']
                            or 'json' in probe.headers.get('Content-Type','').lower())
    if fallback:
        probe.close()
        probe=request(c['url'],Range='bytes=0-3')
        if probe.status_code!=206 or probe.headers.get('Content-Range')!=f"bytes 0-3/{c['size']}":
            probe.close()
            raise ConnectionError('File metadata not available')
        mode=mode.replace('live file HEAD','file check')+' with Content-Range (HEAD inconsistent)'
    with probe as r:
        h=r.headers
        remote=int(h['Content-Range'].split('/')[-1]) if fallback else int(h.get('Content-Length') or 0) or None
        check(not c['size'] or not remote or remote==c['size'],'HEAD size differs from record')
        check('html' not in h.get('Content-Type','').lower(),'Unexpected HTML page')
        update(k,metadata_url=endpoint,metadata_mode=mode,content_length=remote,expected_bytes=c['size'] or remote,
               etag=h.get('ETag'),last_modified=h.get('Last-Modified'),
               content_type=h.get('Content-Type'),accept_ranges=h.get('Accept-Ranges'),
               redirect_hosts=[urlsplit(q.url).hostname for q in [*r.history,r]])

def transfer(k,part):
    c=CFG[k]
    info=read(STATE)[k]
    size=info['expected_bytes']
    limit=size or info['tree_bytes']+2*MB
    start=part.stat().st_size if part.exists() else 0
    identity=[c['url'],c['version'],c['checksum'],size]
    if part.exists() and (not start or info.get('identity')!=identity or start>limit):
        quarantine(part)
        start=0
    if start and start==size:
        return
    space(k,limit-start,'download')
    update(k,state='DOWNLOADING',download='DOWNLOADING',identity=identity,downloaded_bytes=start,
           next_action='Resume pinned transfer then check archive',blocker=None)
    headers={'Range':f'bytes={start}-'} if start else {}
    with request(c['url'],**headers) as r:
        check('html' not in r.headers.get('Content-Type','').lower(),'Unexpected HTML')
        check(r.headers.get('Content-Encoding','identity')=='identity','Unexpected HTTP encoding')
        if start and r.status_code==200:
            space(k,limit,'download')
            quarantine(part)
            start=0
        if r.status_code==206:
            cr=r.headers.get('Content-Range','')
            check(cr.startswith(f'bytes {start}-') and (not size or cr.endswith('/'+str(size))),'Wrong Content-Range')
        else:
            check(r.status_code==200,'Unexpected response')
        if size and r.headers.get('Content-Length'):
            check(int(r.headers['Content-Length'])==size-start,'GET length mismatch')
        pos=start
        begin=last=time.monotonic()
        with part.open('ab' if start else 'xb') as dest:
            for block in r.iter_content(MB):
                if not pos:
                    check(block.startswith(b'\x1f\x8b' if k=='RDD20' else b'PK\x03\x04'),'Wrong signature')
                check(pos+len(block)<=limit,'Oversized response')
                dest.write(block)
                pos+=len(block)
                elapsed=time.monotonic()
                if elapsed-last>12 or pos==size:
                    dest.flush()
                    rate=(pos-start)/max(elapsed-begin,0.01)
                    line=f'{k} {pos:,} bytes {rate/1e6:.2f} MB/s'
                    if size:
                        line+=f' {100*pos/size:.2f}% ETA {(size-pos)/max(rate,1):.0f}s'
                    print(line,flush=True)
                    update(k,downloaded_bytes=pos,rate_Bps=int(rate),last_action='Partial file flushed')
                    if free()<BUFFER+limit-pos:
                        space(k,limit-pos,'download')
                    last=elapsed
            dest.flush()
            os.fsync(dest.fileno())
        if size and pos!=size:
            raise ConnectionError('Incomplete response')

def download(k):
    from ranges import ranged
    path=archive(k)
    part=path.with_suffix(path.suffix+'.part')
    s=read(STATE)[k]
    if path.exists() and s['verification']=='PASS' and path.stat().st_size==s['downloaded_bytes'] and s.get('mtime_ns')==path.stat().st_mtime_ns:
        print(k,'unchanged archive',flush=True)
        return
    for attempt in range(4):
        try:
            metadata(k)
            if not path.exists():
                try:
                    segmented=ranged(k,part,sys.modules[__name__])
                except RuntimeError as e:
                    if str(e)!='Server stopped supporting ranges':
                        raise
                    quarantine(part)
                    quarantine(part.with_suffix('.ranges.tmp'))
                    segmented=False
                if not segmented:
                    check(not part.with_suffix('.ranges.tmp').exists(),'Range checkpoint requires a stable validator')
                    transfer(k,part)
            break
        except (requests.RequestException,ConnectionError) as e:
            _redirects.pop(CFG[k]['url'],None)
            update(k,downloaded_bytes=read(STATE)[k]['downloaded_bytes'] if part.with_suffix('.ranges.tmp').exists() else part.stat().st_size if part.exists() else 0,
                   last_error=type(e).__name__,attempt=attempt+1)
            if attempt==3:
                raise
            time.sleep(3*2**attempt)
    target=path if path.exists() else part
    update(k,state='DOWNLOADED',download='DOWNLOADED',downloaded_bytes=target.stat().st_size,
           next_action='Verify checksum and archive structure',last_action='Transfer complete')
    return target

def failure(k,e):
    msg=str(e) if type(e) in [ValueError,RuntimeError] else type(e).__name__
    if isinstance(e,requests.HTTPError):
        msg='HTTP '+str(e.response.status_code)
    update(k,state='BLOCKED' if isinstance(e,RuntimeError) else 'FAILED',
           blocker=msg[:180],next_action='Resolve issue and rerun selected source')
