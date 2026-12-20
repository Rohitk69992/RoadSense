"""Run from project root with python scripts/data/run.py [H4 RDD20 WET COC IT BN]."""
from acquire import *
import msvcrt

def stage(k):
    download(k)
    from integrity import finish
    finish(k)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ids',nargs='*',help='One or more IDs. Default is all sources.')
    parser.add_argument('--reports-only',action='store_true')
    args=parser.parse_args()
    ids=args.ids or list(CFG)
    check(set(ids)<=set(CFG),'Unapproved dataset')
    (DATA/'temporary').mkdir(exist_ok=True,parents=True)
    with (DATA/'temporary/acquire.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        init()
        if not args.reports_only:
            for k in ids:
                try:
                    stage(k)
                except Exception as e:
                    failure(k,e)
        from reports import generate
        generate()
        return int(any(read(STATE)[k]['state']!='COMPLETE' for k in ids))

if __name__=='__main__':
    sys.exit(main())
