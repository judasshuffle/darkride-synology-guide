#!/usr/bin/env python3
"""Download one official server release, verify its SHA-256, and safely extract it."""
import argparse
import hashlib
import json
import os
import posixpath
import re
import tarfile
import urllib.request
from pathlib import Path

REPO = 'caitlynmeeks/darkride-interface'

def request(url):
    return urllib.request.Request(url, headers={'User-Agent': 'darkride-synology-build-guide'})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('version')
    args = parser.parse_args()
    if not re.fullmatch(r'\d+\.\d+\.\d+(?:\.\d+)?-beta', args.version):
        parser.error('Use an exact published beta version, for example 1.1.5-beta')
    root = Path(__file__).resolve().parent
    if (root/'server.AppDir').exists():
        raise RuntimeError('server.AppDir already exists. Use a fresh build directory for each release.')
    metadata_url = 'https://api.github.com/repos/%s/releases/tags/v%s' % (REPO, args.version)
    with urllib.request.urlopen(request(metadata_url), timeout=60) as response:
        release = json.load(response)
    if release.get('draft') or release.get('tag_name') != 'v'+args.version:
        raise RuntimeError('Unexpected release metadata')
    name = 'darkride-server-linux-x64-%s.tar.gz' % args.version
    assets = [a for a in release.get('assets', []) if a.get('name') == name]
    if len(assets) != 1:
        raise RuntimeError('Official Linux x64 archive is missing or ambiguous')
    asset = assets[0]
    expected = asset.get('digest') or ''
    if not re.fullmatch(r'sha256:[0-9a-fA-F]{64}', expected):
        raise RuntimeError('No published SHA-256 digest is available; refusing an unverified build')
    url = 'https://github.com/%s/releases/download/v%s/%s' % (REPO,args.version,name)
    if asset.get('browser_download_url') != url:
        raise RuntimeError('Unexpected download URL')
    archive = root/name
    partial = root/(name+'.partial')
    if not archive.exists():
        with urllib.request.urlopen(request(url), timeout=120) as source, partial.open('xb') as target:
            while True:
                block = source.read(1024*1024)
                if not block:
                    break
                target.write(block)
        os.replace(partial, archive)
    digest = hashlib.sha256()
    with archive.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            digest.update(block)
    if 'sha256:'+digest.hexdigest() != expected.lower():
        raise RuntimeError('Archive SHA-256 mismatch; do not build this archive')
    with tarfile.open(archive,'r:gz') as bundle:
        members = bundle.getmembers()
        links = set()
        paths = set()
        for member in members:
            path = posixpath.normpath(member.name)
            if (member.name.startswith('/') or path in paths or
                    not (path == 'server.AppDir' or path.startswith('server.AppDir/')) or
                    not (member.isfile() or member.isdir() or member.issym())):
                raise RuntimeError('Unexpected or unsafe archive entry: '+member.name)
            paths.add(path)
            if member.issym():
                destination = posixpath.normpath(posixpath.join(posixpath.dirname(path),member.linkname))
                if member.linkname.startswith('/') or not destination.startswith('server.AppDir/'):
                    raise RuntimeError('Unsafe symlink: '+member.name)
                links.add(path)
        for member in members:
            parts = posixpath.normpath(member.name).split('/')
            if any('/'.join(parts[:i]) in links for i in range(1,len(parts))):
                raise RuntimeError('Archive path traverses a symlink')
        bundle.extractall(root,members=members)
    for executable in ('domain-server','assignment-client'):
        if not (root/'server.AppDir'/executable).is_file():
            raise RuntimeError('Required server executable is missing')
    provenance = {'version':args.version,'download_url':url,'archive':name,'sha256':digest.hexdigest()}
    (root/'release-provenance.json').write_text(json.dumps(provenance,indent=2)+'\n')
    print('Verified and extracted', name)
    print('SHA-256', digest.hexdigest())

if __name__ == '__main__':
    main()
