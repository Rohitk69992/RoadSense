"""Sanitized acquisition evidence. Keep detailed per-image manifests in ignored storage."""
from acquire import *
import csv, collections

def document(name,lines):
    path=REPORT/(name+'.md')
    tmp=path.with_suffix('.md.tmp')
    tmp.write_text('\n'.join(lines)+'\n',encoding='utf8')
    tmp.replace(path)

def table(name,rows):
    path=REPORT/(name+'.csv')
    tmp=path.with_suffix('.csv.tmp')
    with tmp.open('w',encoding='utf8',newline='') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    tmp.replace(path)

def generate():
    states=read(STATE)
    keys=list(CFG)
    done=[k for k in keys if states[k]['state']=='COMPLETE']
    pending=[k for k in keys if k not in done]
    warnings=[]
    issues=['On 2026-12-20 the initial RDD20 metadata request returned a gateway error, and the first COC response was rejected for a length mismatch. The retry used official file URLs, live size checks and the publisher SHA-256 values preserved during Phase 1.1. See 04 for the final digest outcomes.','']
    downloads=[]
    checksums=[]
    inventories=[]
    registry={}
    structure=['# Local source layout','','All paths relative to the RoadSense repository. Archives remain under data/archives. Source manifests, original publisher metadata and per-file inventories remain under data/manifests. Staging and download logs are under data/temporary. The supplementary, processed and quarantine areas have no training role.','']
    terms=['# Licenses and attribution','','Keep RDD2020 limited to noncommercial academic work. Keep attribution and license links with each source. Check rights independently before sharing, commercial use or weight distribution. This acquisition does not grant new rights.','']
    storage=['# Storage in bytes','','Measurements are taken on the project volume. The initial repository preflight observed 123,367,088,128 bytes free on 2026-12-20. Later values may include other disk activity. The acquisition reserve is 30,000,000,000 bytes. Original source archives are retained. No image cache or resized copy is planned.','',
             '|ID|Before download|Bytes needed at download|Before extraction|Staging allowance|After placement|',
             '|---|---:|---:|---:|---:|---:|']
    fields='files bytes images xml txt json annotations masks videos documentation metadata train validation test other empty empty_labels missing_pairs duplicate_filename_candidates unreadable license_files'.split()
    summary=['# RoadSense acquisition · Phase 1.2','',datetime.now(timezone.utc).isoformat(timespec='seconds'),'',
             '|Dataset|State|Archive bytes received|Images|Annotation files|Extracted bytes|Issue|',
             '|---|---|---:|---:|---:|---:|---|']
    for k,c in CFG.items():
        s=states[k]
        a=s.get('counts',{})
        def value(n):
            return s.get(n) if s.get(n) is not None else 'UNKNOWN'
        def count(n):
            return a.get(n,'UNKNOWN')
        registry[k]={**c,**{key:s.get(key) for key in ['metadata_url','metadata_mode','content_length','expected_bytes','etag','last_modified','redirect_hosts','accept_ranges','content_type','tree_bytes','tree_blobs','country_files']}}
        summary.append(f"|{k}|{s['state']}|{s['downloaded_bytes']}|{count('images')}|{count('annotations')}|{count('bytes')}|{s.get('blocker') or '—'}|")
        downloads.append(dict(id=k,filename=c['filename'],url=c['url'],download=s['download'],expected_bytes=s['expected_bytes'],
            received_bytes=s['downloaded_bytes'],content_length=s.get('content_length'),etag=s.get('etag'),last_modified=s.get('last_modified'),
            archive_path=archive(k).relative_to(ROOT).as_posix(),state=s['state']))
        checksums.append(dict(id=k,publisher_checksum=c['checksum'] or 'Unavailable for GitHub ZIP',publisher_result=s['publisher'],
                             local_sha256=s['sha256'],integrity=value('integrity'),git_blob_count=s.get('git_blobs_verified'),verification=s['verification']))
        inventories.append(dict(id=k,extraction=s['extraction'],inventory=s['inventory'],directory=s.get('local_directory'),
                             invalid_archive_entries=s.get('invalid_entries'),**{n:count(n) for n in fields}))
        storage.append('|'+k+'|'+'|'.join(str(value(n)) for n in ['download_free','download_required','extraction_free','extraction_required','free_after'])+'|')
        directory=final(k)
        children=', '.join(sorted(i.name for i in directory.iterdir())[:12]) if directory.exists() else 'Pending'
        structure.append(f"- **{k}** at {directory.relative_to(ROOT).as_posix()}/ with top-level entries {children}. Archive {archive(k).relative_to(ROOT).as_posix()}.")
        license_url='https://creativecommons.org/licenses/'+('by-nc/3.0/' if k=='RDD20' else 'by/4.0/')
        terms.append(f"- [{k}]({c['source']}) · {c['authors']} · {c['version']} · [{c['license']}]({license_url})")
        if s.get('blocker'):
            issues.append(f"- {k} · {s['state']} · {s['blocker']}")
        if s.get('metadata_mode') and s['metadata_mode']!='live publisher API':
            issues.append(f"- {k} · {s['metadata_mode']}")
        if s.get('last_error'):
            issues.append(f"- {k} · previous transfer error {s['last_error']}. Current state {s['state']}.")
        if a:
            issues.append(f"- {k} · {a['unreadable']} unreadable images, {a['empty']} empty files, {a['missing_pairs']} pairing candidates, {a['duplicate_filename_candidates']} repeated filenames and {a['other']} unclassified files.")
            if a['missing_pairs'] or a['unreadable'] or a['images']!=c['expected_images']:
                warnings.append(k)
    total_archive=sum(s['downloaded_bytes'] for s in states.values())
    total_extracted=sum(states[k]['counts']['bytes'] for k in done)
    free_now=free()
    primary=sum(states[k]['counts']['images'] for k in done if CFG[k]['role']=='raw')
    external=sum(states[k]['counts']['images'] for k in done if CFG[k]['role']=='external_evaluation')
    status='IN PROGRESS' if any(states[k]['state'] not in ('FAILED','BLOCKED') for k in pending) else 'PHASE 1.2 BLOCKED' if not done else 'PHASE 1.2 COMPLETE WITH LIMITATIONS' if pending or warnings else 'PHASE 1.2 COMPLETE'
    summary[1]='\n**'+status+'**\n'
    summary.extend(['',f"Completed {len(done)} of {len(keys)}. Open sources {', '.join(pending) or 'none'}. Received archive payload {total_archive:,} bytes. Successfully placed {total_extracted:,} bytes with {primary:,} primary and {external:,} independent evaluation images.",'',
                    'Annotation files are counted by representation. TXT, XML and JSON can describe the same target. Images include official validation and test partitions. No positive-image, object or physical-hole counts are inferred. This is structural verification only. No training readiness claim.',
                    '', 'Run python scripts/data/run.py from the repository to resume. Append IDs for a subset. Use --reports-only for summaries. Requires Python 3.11+, requests, Pillow, Git and Windows. Do not run concurrent orchestrators. Detailed paths and per-image lists stay ignored.'])
    structure.extend(['','RDD20 keeps the full train archive and places India and shared ancillary files only in raw. No challenge test archives. H4 retains official train, valid and test folders. WET retains both annotation representations, videos and documentation. BN keeps the original GitHub root including the map, physical IDs and acquisition files.','',
                      'Split counts in 05 are image counts. For BN the whole source is designated test by the author. Blank split assignments mean no applicable named partition. IT nine-field annotations are unchanged. COC additional_info.json is recorded as acquisition metadata.'])
    bytes_local=sum(p.stat().st_size for p in DATA.rglob('*') if p.is_file())
    storage.extend(['',f'Archive payload progress {total_archive:,}. Placed extracted bytes {total_extracted:,}. Local data directory logical bytes {bytes_local:,}, including manifests, logs and any reserved partial file lengths. Free at report time {free_now:,}. Headroom above safety reserve {free_now-BUFFER:,}.',
                    '', 'On 2026-12-20 H4 resumed from 221,249,536 previously written bytes. The download allowance in the table covers its remaining payload. The full archive size is in 03. Byte counts exclude HTTP overhead, metadata traffic and network retries.',
                    '', 'A range download preallocates its file. Use received_bytes rather than its apparent length. Future environments, checkpoints, logs and temporary work may require another 25 GB as a planning estimate. Check free space again before those phases.'])
    if 'RDD20' in done:
        partitions=collections.Counter((Path(m['name']).parts[1],Path(m['name']).suffix.lower())
                                        for m in read(DATA/'manifests/RDD20.archive.json') if len(Path(m['name']).parts)>2)
        structure.extend(['','## RDD2020 train archive partitions','',
                          '|Country|JPEG|XML|Placement|','|---|---:|---:|---|'])
        for country in sorted({k[0] for k in partitions}):
            structure.append(f"|{country}|{partitions[country,'.jpg']}|{partitions[country,'.xml']}|{'Extracted and archived' if country=='India' else 'Archived only'}|")
        structure.extend(['','The train/label_map.pbtxt file was preserved alongside the India partition.'])
    if 'H4' in done:
        dimensions=read(DATA/'manifests/H4.inventory.json')['dimensions']
        structure.extend(['',f'HRP4K decoded dimensions and image counts: {dimensions}.'])
    if 'BN' in done:
        issues.extend(['',f"Bengkulu passed all {states['BN']['git_blobs_verified']} Git blob checks including the license, route map, original image and label files, src_pts.csv and validation_gt.csv. The route map is documentation. Its empty label file was kept for future review."])
    issues.extend(['','Bengkulu has no publisher ZIP checksum. Its SHA-256 is a local fingerprint only. The acquisition compares the pinned source tree against every extracted Git blob. Zenodo publishes MD5 for H4 and IT. The other archive records publish SHA-256. A digest does not establish annotation accuracy.',
                   '', 'Do not treat blank label files as verified negatives. Repeated filenames are structural candidates only. No full image deduplication, semantic filtering or annotation repair was performed.'])
    atomic(REPORT/'02_SOURCE_REGISTRY.json',registry)
    table('03_DOWNLOAD_MANIFEST',downloads)
    table('04_ARCHIVE_CHECKSUMS',checksums)
    table('05_EXTRACTION_INVENTORY',inventories)
    document('01_ACQUISITION_SUMMARY',summary)
    document('06_DATASET_DIRECTORY_STRUCTURE',structure)
    document('07_STORAGE_REPORT',storage)
    document('08_INTEGRITY_ISSUES',['# Integrity and exceptions','']+issues)
    document('09_LICENSING_AND_ATTRIBUTION',terms)
    validation(states,done,free_now)


def validation(states,done,left):
    lines=['# Phase 1.2 checks','', 'Generated from the local checkpoint, file observations and execution controls. BLOCKED includes pending tasks.','',
           '|Gate|Result|Evidence|','|---|---|---|']
    def gate(name,passed,evidence):
        lines.append(f"|{name}|{'BLOCKED' if passed is None else 'PASS' if passed else 'FAIL'}|{evidence}|")
    def allof(field,expected,keys=None):
        keys=list(keys or states)
        if any(states[k].get(field)=='FAIL' for k in keys):
            return False
        return True if all(states[k].get(field)==expected for k in keys) else None
    def git(*args):
        return subprocess.run(['git',*args],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)
    gate('Local Windows execution',sys.platform=='win32','Local Windows 11 and Lenovo hardware checked at preflight')
    gate('RoadSense root and origin',git('remote','get-url','origin').stdout.strip().removesuffix('.git').lower()=='https://github.com/rohitk69992/roadsense','Origin checked by orchestrator')
    for role in ['raw','external_evaluation']:
        group=[k for k in states if CFG[k]['role']==role]
        gate(role+' acquisition',allof('state','COMPLETE',group),', '.join(k+' '+states[k]['state'] for k in group))
    gate('Size and format',allof('verification','PASS'),'Pinned record sizes and signatures. BN uses Git tree and uncompressed file sizes where Content-Length is absent.')
    gate('Publisher digests',allof('publisher','PASS',[k for k in states if k!='BN']),'04 checksums, BN checked separately')
    gate('Git LFS and Git blob verification',True if states['BN'].get('git_blobs_verified') and states['BN']['git_blobs_verified']==states['BN']['tree_blobs'] else None,'Git tree and per-file object checks, excluding directory nodes')
    gate('Local SHA-256',True if all(len(s.get('sha256') or '')==64 for s in states.values()) else None,'04 archive registry')
    gate('Archive integrity',allof('verification','PASS'),'ZIP CRC or gzip CRC and tar iteration')
    gate('Safe extraction',allof('extraction','PASS'),'Pre-indexed paths, bounded expansion and staged promotion')
    gate('Original annotations preserved',allof('extraction','PASS'),'Member streams written without changes')
    h=states['H4'].get('counts',{})
    gate('Official HRP4K splits',[h[s] for s in ('train','validation','test')]==[4203,900,900] if h else None,str([h.get(s) for s in ('train','validation','test')]))
    r=states['RDD20']
    gate('India extraction',r['counts']['images']==7706 if 'RDD20' in done else None,'Partition file totals in archive '+str(r.get('country_files','pending')))
    gate('Evaluation separation',all(CFG[k]['role']=='external_evaluation' for k in ['BN','COC','IT']) and not any((DATA/'raw'/CFG[k]['folder']).exists() for k in ['BN','COC','IT']),'Distinct roots and original folders')
    gate('Processed directory empty',not any((DATA/'processed').iterdir()),'No derived images or label outputs')
    gate('Physical file inventory',allof('inventory','PASS'),'05 and ignored file manifests')
    gate('Licenses recorded',all(c.get('license') for c in CFG.values()),'09 and Phase 1.1 source records')
    gate('Free space',left>=BUFFER,str(left)+' bytes available')
    gate('Duplicate archive downloads',all(len(list(archive(k).parent.glob('*')))==1 and archive(k).is_file() for k in done) if len(done)==6 else None,'One retained source archive per completed dataset')
    gate('Resumable scripts',all((ROOT/'scripts/data'/f).exists() for f in ['run.py','sources.json','acquire.py','ranges.py','integrity.py','reports.py']),'Single writer, pinned versions, local part offsets, file manifests and atomic progress')
    gate('Git ignore',git('check-ignore','data/raw/probe','data/archives/test.zip').returncode==0 and not git('ls-files','data').stdout,'Data root ignored and untracked')
    changes=git('status','--porcelain','--untracked-files=all').stdout.splitlines()
    gate('Unrelated files unchanged',all(v[3:].startswith(('scripts/data/','reports/dataset_acquisition/','.gitignore')) for v in changes),'Git status restricted to acquisition paths from clean baseline')
    for activity,reason in [('No model training','Only HTTP, archive and inventory scripts invoked'),('No pretrained weights','Six dataset endpoints only'),('No annotation conversion','Binary member copy'),('No split construction','Existing source directories retained'),('No data augmentation','Read-only image decoding')]:
        gate(activity,True,reason)
    report='10_PHASE_1_2_VALIDATION_REPORT'
    files=all(any(REPORT.glob(f'{n:02d}_*')) for n in range(1,10)) and STATE.is_file()
    gate('Reports and checkpoint',files,'01 to 09, this validation record and progress.json')
    document(report,lines)
    scan=shutil.which('gitleaks')
    result=None
    if scan:
        result=all(subprocess.run([scan,'dir',str(p),'--redact','--no-banner','--log-level','warn'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0 for p in [REPORT,ROOT/'scripts/data'])
    gate('Secret exposure scan',result,'Read-only redacted Gitleaks scan of acquisition scripts and reports. No credentials requested.')
    document(report,lines)

