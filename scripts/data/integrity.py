"""Read-only verification, bounded staging, and physical inventory. No label conversions."""
from acquire import *
import tarfile, zipfile, gzip, stat, re, collections
from pathlib import PureWindowsPath
from PIL import Image

CAP=28_000_000_000
MAX_FILES=100000
IMAGE={'.png','.jpg','.jpeg','.bmp','.tif','.tiff','.webp'}
VIDEO={'.mp4','.avi','.mov','.mkv','.m4v'}
BLOCKED={'.exe','.com','.scr','.ps1','.bat','.cmd','.msi','.lnk','.vbs','.js','.dll','.pif','.url','.hta','.reg','.sys','.jar','.sh','.py'}

def safe(name, seen):
    check(name and '\\' not in name and not name.startswith('/'),'Invalid path')
    parts=name.rstrip('/').split('/')
    check(all(p and p not in ('.','..') and p==p.rstrip(' .') and not PureWindowsPath(p).is_reserved()
              and not re.search(r'[\x00-\x1f:*?"<>|]',p) for p in parts),'Unsafe archive path')
    check(Path(name).suffix.lower() not in BLOCKED,'Executable entry')
    key='/'.join(parts).casefold()
    check(key not in seen,'Conflicting archive entry')
    seen.add(key)
    check(len(seen)<=MAX_FILES,'Excessive entry count')
    return '/'.join(parts)

def manifest(k):
    return DATA/'manifests'/(k+'.archive.json')

def index(k,path):
    members=[]
    seen=set()
    total=0
    countries=collections.Counter()
    def add(name,n):
        nonlocal total
        total+=n
        check(0<=n<=4_000_000_000 and total<=CAP,'Expansion limit')
        parts=Path(name).parts
        country=next((s for s in parts if s in ['India','Czech','Japan']),None)
        if k=='RDD20':
            countries[country or 'other']+=1
        members.append(dict(name=name,size=n,extract=(k!='RDD20' or country in ['India',None])))
    if k=='RDD20':
        # Iterate every member. Drain gzip through EOF for its CRC and length trailer.
        with gzip.open(path,'rb') as gz, tarfile.open(fileobj=gz,mode='r:') as tf:
            for m in tf:
                check(m.isfile() or m.isdir(),'Special tar entry')
                check(not m.issparse() and m.offset_data+m.size<CAP,'Sparse or excessive tar entry')
                if m.name in ('.','./') and m.isdir():
                    continue
                name=safe(m.name.removeprefix('./'),seen)
                if m.isfile():
                    add(name,m.size)
            while gz.read(MB):
                check(gz.tell()<=CAP,'Excessive gzip stream')
        check(countries['India']>0,'Missing India partition')
    else:
        with zipfile.ZipFile(path) as z:
            for m in z.infolist():
                check(m.orig_filename==m.filename and not (m.flag_bits&1),'Encrypted or altered path')
                name=safe(m.filename,seen)
                mode=stat.S_IFMT(m.external_attr>>16)
                check(mode in (0,stat.S_IFREG,stat.S_IFDIR),'Non-regular ZIP entry')
                check(m.file_size<=max(1,m.compress_size)*1000,'Implausible expansion ratio')
                if not m.is_dir():
                    add(name,m.file_size)
            check(z.testzip() is None,'CRC failure')
    check(members and total<=max(1,path.stat().st_size)*80,'Expansion or empty archive')
    atomic(manifest(k),members)
    return dict(entries=len(members),expanded_bytes=total,selected_bytes=sum(m['size'] for m in members if m['extract']),
                country_files=dict(countries),invalid_entries=0,integrity='gzip CRC and tar traversal' if k=='RDD20' else 'ZIP CRC all entries')

def verify(k):
    c=CFG[k]
    target=archive(k)
    part=target.with_suffix(target.suffix+'.part')
    path=target if target.is_file() else part
    s=read(STATE)[k]
    if path==target and s['verification']=='PASS' and s['downloaded_bytes']==path.stat().st_size and s['mtime_ns']==path.stat().st_mtime_ns and manifest(k).exists():
        return
    size=path.stat().st_size
    sha=hashlib.sha256()
    md5=hashlib.md5(usedforsecurity=False)
    update(k,verification='CHECKING',last_action='Archive received',next_action='Validate archive')
    try:
        check(size>0 and (not s['expected_bytes'] or size==s['expected_bytes']),'Length mismatch')
        with path.open('rb') as f:
            check(f.read(4).startswith(b'\x1f\x8b' if k=='RDD20' else b'PK\x03\x04'),'Bad signature')
            f.seek(0)
            while block:=f.read(4*MB):
                sha.update(block)
                md5.update(block)
        update(k,sha256=sha.hexdigest(),md5=md5.hexdigest())
        digest=c['checksum']
        if digest:
            ok=digest in [sha.hexdigest(),'md5:'+md5.hexdigest()]
            update(k,publisher='PASS' if ok else 'FAIL')
            check(ok,'Publisher checksum mismatch')
        else:
            update(k,publisher='No archive checksum, compare Git blobs')
        result=index(k,path)
    except (ValueError,zipfile.BadZipFile,tarfile.TarError,gzip.BadGzipFile,EOFError):
        if path==part:
            quarantine(part)
            if part.with_suffix('.ranges.tmp').exists():
                quarantine(part.with_suffix('.ranges.tmp'))
        update(k,verification='FAIL',invalid_entries=None)
        raise
    if path!=target:
        path.rename(target)
        part.with_suffix('.ranges.tmp').unlink(missing_ok=True)
    update(k,state='VERIFIED',verification='PASS',mtime_ns=target.stat().st_mtime_ns,
           last_action='Checked length, digest, archive structure, integrity and paths',
           next_action='Extract to staging',blocker=None,**result)

def extract(k,stage,members):
    expected={r['name']:r['size'] for r in members if r['extract']}
    # Each completed member is atomically promoted inside staging. Re-check existing files on resume.
    have={f.relative_to(stage).as_posix():f.stat().st_size for f in stage.rglob('*') if f.is_file()}
    check(all(n in expected and expected[n]==size for n,size in have.items()),'Unexpected staged content')
    required=sum(size+4096 for n,size in expected.items() if n not in have)
    space(k,required,'extraction')
    update(k,state='EXTRACTING',extraction='EXTRACTING',next_action='Verify staged files')
    scratch=DATA/'temporary'/(k+'.member.tmp')
    if scratch.exists():
        quarantine(scratch)
    def put(n,src):
        dest=stage/n
        check(dest.resolve().is_relative_to(stage.resolve()),'Escaping stage')
        dest.parent.mkdir(exist_ok=True,parents=True)
        if n in have:
            with dest.open('rb') as f:
                while block:=src.read(MB):
                    check(block==f.read(len(block)),'Staged content changed')
            return
        count=0
        with scratch.open('xb') as dst:
            while block:=src.read(MB):
                count+=len(block)
                check(count<=expected[n],'Member too large')
                dst.write(block)
        check(count==expected[n],'Member truncated')
        scratch.rename(dest)
        have[n]=count
        if len(have)%500==0:
            update(k,staged_files=len(have))
            space(k,sum(expected.values())-sum(have.values()),'remaining')
    if k=='RDD20':
        with tarfile.open(archive(k),'r:gz') as tf:
            for item in tf:
                name=item.name.removeprefix('./')
                if name in expected:
                    with tf.extractfile(item) as src:
                        put(name,src)
    else:
        with zipfile.ZipFile(archive(k)) as z:
            for name in expected:
                with z.open(name) as src:
                    put(name,src)
    check(expected==have,'Stage incomplete')
    update(k,state='EXTRACTED',extraction='STAGED',staged_files=len(have),last_action='Extracted unchanged members',next_action='Inventory staging')


def count(k,stage,members):
    counts=collections.Counter(dict(files=0,bytes=0,images=0,xml=0,txt=0,json=0,masks=0,
        videos=0,documentation=0,other=0,empty=0,train=0,validation=0,test=0,unreadable=0,
        missing_pairs=0,duplicate_filename_candidates=0,empty_labels=0,license_files=0,metadata=0))
    names=collections.Counter()
    images=set()
    labels={ext:set() for ext in ('.xml','.txt')}
    errors=[]
    files=[]
    blobs={}
    coco=set()
    layout=collections.Counter()
    expected={r['name']:r['size'] for r in members if r['extract']}
    if k=='BN':
        blobs={b['path']:b for b in read(DATA/'manifests/BN.publisher.json')['tree'] if b['type']=='blob'}
    for path in stage.rglob('*'):
        if not path.is_file():
            continue
        rel=path.relative_to(stage)
        name=rel.as_posix()
        size=path.stat().st_size
        check(expected.pop(name,None)==size,'Member inventory mismatch')
        if k=='BN':
            entry=blobs.pop('/'.join(rel.parts[1:]),None)
            check(entry and entry['size']==size,'Git blob size or name mismatch')
            with path.open('rb') as f:
                git_hash=hashlib.sha1(f'blob {size}\0'.encode(),usedforsecurity=False)
                while block:=f.read(MB):
                    check(not block.startswith(b'version https://git-lfs.github.com/spec/v1'),'LFS pointer')
                    git_hash.update(block)
            check(entry['sha']==git_hash.hexdigest(),'Git blob checksum mismatch')
        counts['files']+=1
        counts['bytes']+=size
        counts['empty']+=not size
        names[path.name.casefold()]+=1
        ext=path.suffix.lower()
        low=path.name.lower()
        parts=[p.lower() for p in rel.parts[:-1]]
        split=next((s for s in parts if s in ['train','test','val','valid','validation']),'')
        if split in ['val','valid']:
            split='validation'
        token=(split,path.stem.casefold())
        if ext in IMAGE:
            if k=='BN' and 'images' not in parts:
                kind='documentation'
            elif any('mask' in p for p in parts):
                kind='masks'
            else:
                kind='images'
                images.add(token)
                if split:
                    counts[split]+=1
                if k=='BN':
                    counts['test']+=1
            try:
                with Image.open(path) as im:
                    im.load()
                    if kind=='images':
                        layout[str(im.size)]+=1
            except (OSError,ValueError,Image.DecompressionBombError):
                counts['unreadable']+=1
                errors.append('Unreadable image '+name)
        elif low.startswith(('license','copyright','attribution','notice')):
            kind='license_files'
        elif low.startswith(('readme','classes.')) or ext in ['.md','.pdf']:
            kind='documentation'
        elif ext in labels:
            kind=ext[1:]
            labels[ext].add(token)
            counts['empty_labels']+=not size
        elif ext=='.json':
            kind='json'
            payload=read(path)
            if isinstance(payload,dict) and 'images' in payload and 'annotations' in payload:
                coco.update(Path(i['file_name']).stem.casefold() for i in payload['images'])
            elif low=='additional_info.json':
                kind='metadata'
        elif ext in VIDEO:
            kind='videos'
        elif ext in ['.csv','.yml','.yaml','.pbtxt']:
            kind='metadata'
        else:
            kind='other'
        counts[kind]+=1
        files.append(dict(path=name,bytes=size,kind=kind,split=split))
    check(not expected and not blobs,'Missing files')
    counts['duplicate_filename_candidates']=sum(v-1 for v in names.values() if v>1)
    if k=='COC':
        counts['missing_pairs']=len({t[1] for t in images}^coco)
    else:
        for ext in (['.xml','.txt'] if k=='WET' else ['.xml'] if k=='RDD20' else ['.txt']):
            counts['missing_pairs']+=len(images^labels[ext])
    if k=='H4':
        check([counts[s] for s in ('train','validation','test')]==[4203,900,900],'H4 split mismatch')
    counts['annotations']=counts['txt']+counts['xml']+counts['json']
    atomic(DATA/'manifests'/(k+'.inventory.json'),dict(counts=counts,dimensions=layout,issues=errors,files=files))
    update(k,state='INVENTORIED',inventory='PASS',counts=counts,dimensions_count=len(layout),
           last_action='Inventoried and decoded source images',next_action='Confirm final placement')
    check(counts['images']==CFG[k]['expected_images'],'Image count differs from reference')
    check(not counts['unreadable'],'Unreadable images, inspect staging')
    check(not counts['missing_pairs'],'Pairing discrepancies, inspect staging')
    if k=='BN':
        update(k,git_blobs_verified=counts['files'])

def finish(k):
    verify(k)
    s=read(STATE)[k]
    dest=final(k)
    entries=read(manifest(k))
    if dest.exists():
        inv=DATA/'manifests'/(k+'.inventory.json')
        check(inv.exists() and s.get('source_sha')==s['sha256'],'Existing destination has no matching inventory')
        stored=read(inv)['files']
        check({p.relative_to(dest).as_posix():p.stat().st_size for p in dest.rglob('*') if p.is_file()}==
              {v['path']:v['bytes'] for v in stored},'Final inventory changed')
        if s['state']=='COMPLETE':
            print(k,'unchanged extracted inventory',flush=True)
            return
    else:
        stage=DATA/'temporary'/(k+'-'+s['sha256'][:16])
        stage.mkdir(exist_ok=True)
        check(not stage.is_symlink() and stage.resolve().parent==(DATA/'temporary').resolve(),'Unsafe stage')
        extract(k,stage,entries)
        count(k,stage,entries)
        update(k,source_sha=s['sha256'])
        stage.rename(dest)
    update(k,state='COMPLETE',extraction='PASS',inventory='PASS',blocker=None,
           last_action='Verified and promoted original files',next_action='Stop at Phase 1.2',free_after=free(),
           local_directory=dest.relative_to(ROOT).as_posix())
    atomic(DATA/'manifests'/(k+'.json'),read(STATE)[k])

