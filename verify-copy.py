#!/usr/bin/env python3
"""Read-only comparison of a stopped source and a separate backup or restore."""
import argparse
import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

def acl(path, operation):
    tool = '/usr/syno/bin/synoacltool'
    if not os.path.isfile(tool):
        raise RuntimeError('Synology ACL tool is unavailable; ACL verification is incomplete')
    result = subprocess.run([tool,operation,str(path)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    out = result.stdout.decode().strip()
    err = result.stderr.decode().strip()
    if result.returncode == 0 and not err:
        return out
    expected = {'-get':"(synoacltool.c, 596)It's Linux mode",'-getace':"(synoacltool.c, 638)It's Linux mode"}
    if result.returncode == 255 and not err and out == expected.get(operation):
        return 'LINUX_MODE'
    raise RuntimeError('Could not verify Synology ACL state for '+str(path))

def manifest(root):
    entries = {}
    inodes = {}
    def walk_error(error):
        raise error
    for current,dirs,files in os.walk(root,followlinks=False,onerror=walk_error):
        paths = [Path(current)] + [Path(current)/name for name in files+dirs
                                 if not (Path(current)/name).is_dir() or (Path(current)/name).is_symlink()]
        for path in paths:
            info = path.lstat()
            relative = str(path.relative_to(root))
            value = {'mode':info.st_mode,'uid':info.st_uid,'gid':info.st_gid,
                     'xattrs':{name:hashlib.sha256(os.getxattr(path,name,follow_symlinks=False)).hexdigest()
                               for name in os.listxattr(path,follow_symlinks=False)}}
            if stat.S_ISREG(info.st_mode):
                digest = hashlib.sha256()
                with path.open('rb') as stream:
                    for block in iter(lambda:stream.read(1024*1024),b''):
                        digest.update(block)
                value.update(sha256=digest.hexdigest(),size=info.st_size,mtime_ns=info.st_mtime_ns)
                inodes.setdefault((info.st_dev,info.st_ino),[]).append(relative)
            elif stat.S_ISLNK(info.st_mode):
                value['target'] = os.readlink(path)
            elif not stat.S_ISDIR(info.st_mode):
                raise RuntimeError('Unexpected special file: '+relative)
            # Symlink permissions are covered by lstat and no-follow xattrs above.
            if not stat.S_ISLNK(info.st_mode):
                value['synology_acl'] = acl(path,'-get')
                value['synology_acl_entries'] = acl(path,'-getace')
                value['synology_acl_archive'] = acl(path,'-get-archive')
            entries[relative] = value
    for group in inodes.values():
        if len(group)>1:
            for relative in group:
                entries[relative]['hardlinks'] = sorted(group)
    return entries

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('copy',type=Path)
    args = parser.parse_args()
    source = args.source.resolve()
    target = args.copy.resolve()
    if not source.is_dir() or not target.is_dir():
        parser.error('Both directories must already exist')
    if source == target or source in target.parents or target in source.parents:
        parser.error('Compare disjoint directories')
    left,right = manifest(source),manifest(target)
    differences = [name for name in sorted(set(left)|set(right)) if left.get(name)!=right.get(name)]
    print(json.dumps({'match':not differences,'source_paths':len(left),'copy_paths':len(right),
                      'different_paths':differences[:30]},indent=2))
    if differences:
        raise SystemExit(1)
    print('PASS: contents, ownership, modes, timestamps, links, xattrs and Synology ACLs match')

if __name__ == '__main__':
    main()
