#!/usr/bin/env python3
# Copyright 2026 fishku (original contributions)
# SPDX-License-Identifier: Apache-2.0
# Scope and third-party exceptions: see RIGHTS-AND-PROVENANCE.md.
"""Build the pinned GNU MN103 core and offline harness locally (no network).

For a fresh checkout, supply --archive with the upstream tar.gz named in
EMULATOR.md. Subsequent builds reuse the source tree and build dependencies.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'toolchains/mn103-gnu-src'
BUILD = ROOT / 'toolchains/mn103-gnu-build'
REVISION = '87ffb882e0f4d73401a0746177ffabb8e8bbe4ac'
GIT_TREE = '059d50a3cc76bd13dc10f21023863674e6da515c'
ARCHIVE_SHA256 = 'a5e7cd02f844bb2873c25e0ac8e9a5b50a72c3e8e6570a6b7821d2e4c21178ad'
CONFIGURE = ['--target=mn10300-elf', '--disable-gdb', '--disable-gdbserver',
             '--disable-binutils', '--disable-gas', '--disable-ld', '--disable-gprof',
             '--disable-gprofng', '--disable-nls', '--disable-werror',
             '--without-debuginfod', '--enable-sim', '--disable-sim-hardware']


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def git_tree(directory):
    """Hash the extracted Git entries without an index, filters or ignore rules."""
    def object_id(kind, data):
        header = kind + b' ' + str(len(data)).encode() + b'\0'
        return hashlib.sha1(header + data).digest()

    def tree(path):
        entries = []
        for child in path.iterdir():
            name = os.fsencode(child.name)
            mode = child.lstat().st_mode
            order = name
            if stat.S_ISDIR(mode):
                order += b'/'
                tag, oid = b'40000', tree(child)
            elif stat.S_ISLNK(mode):
                tag, oid = b'120000', object_id(b'blob', os.readlink(os.fsencode(child)))
            elif stat.S_ISREG(mode):
                tag = b'100755' if mode & stat.S_IXUSR else b'100644'
                oid = object_id(b'blob', child.read_bytes())
            else:
                raise ValueError(f'Unsupported source entry: {child}')
            entries.append((order, tag + b' ' + name + b'\0' + oid))
        return object_id(b'tree', b''.join(data for _, data in sorted(entries)))

    return tree(directory).hex()


def extract_source(archive_path, destination):
    """Publish a fresh tree only after checking its identity, before patching."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink() or destination.exists() and any(destination.iterdir()):
        raise ValueError('Use an empty source directory for a fresh extraction')
    with TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / 'source'
        staged.mkdir()
        with archive_path.open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            stream.seek(0)
            with tarfile.open(fileobj=stream) as archive:
                archive.extractall(staged, filter='data')
        tree = git_tree(staged)
        if tree != GIT_TREE:
            raise ValueError(f'Unexpected source Git tree {tree}, expected {GIT_TREE}')
        source = dict(revision=REVISION, git_tree=tree, archive_sha256=digest)
        (staged / '.penf-source.json').write_text(json.dumps(source, indent=2) + '\n')
        staged.rename(destination)


def verified_source(source):
    # Builds prepared before the tree pin recorded only the original archive.
    digest = source.get('archive_sha256')
    if 'git_tree' not in source:
        return source.get('revision') == REVISION and digest == ARCHIVE_SHA256
    return (source.get('revision') == REVISION and source['git_tree'] == GIT_TREE
            and isinstance(digest, str) and len(digest) == 64
            and all(c in '0123456789abcdef' for c in digest))


def run(args, log, cwd=BUILD):
    print('Running:', ' '.join(map(str, args)), flush=True)
    with log.open('w') as out:
        proc = subprocess.run(args, cwd=cwd, stdout=out, stderr=subprocess.STDOUT)
    if proc.returncode:
        print('\n'.join(log.read_text(errors='replace').splitlines()[-35:]))
        raise SystemExit(f'Build failed; see {log}')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', type=Path)
    p.add_argument('--jobs', type=int, default=4)
    args = p.parse_args()
    if not (SRC / '.penf-source.json').is_file():
        if not args.archive:
            p.error('A fresh build requires --archive for the pinned upstream revision')
        try:
            extract_source(args.archive, SRC)
        except (ValueError, tarfile.TarError, OSError) as exc:
            p.error(str(exc))
    source = json.loads((SRC / '.penf-source.json').read_text())
    if not verified_source(source):
        p.error('Unexpected source provenance')
    subprocess.run([sys.executable, str(ROOT / 'tools/prepare_mn103_sim.py')], check=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    if not (BUILD / 'Makefile').is_file():
        run([str(SRC / 'configure'), *CONFIGURE], BUILD / 'configure.log')
    run(['make', f'-j{args.jobs}', 'all-sim', 'MAKEINFO=true'], BUILD / 'build.log')
    # Reuse exactly the simulator's include paths and dependency/link settings.
    makefile = BUILD / 'sim/penf-harness.mk'
    makefile.write_text('''mn10300/penf_runner.o: ../../../tools/mn103_runner.c
\t$(COMPILE) -c -o $@ $<

../penf-mn103: mn10300/penf_runner.o mn10300/libsim.a $(SIM_COMMON_LIBS)
\t$(LINK) mn10300/penf_runner.o mn10300/libsim.a $(SIM_COMMON_LIBS) $(LIBS)
''')
    run(['make', '-f', 'Makefile', '-f', makefile.name, '../penf-mn103', 'V=1'],
        BUILD / 'harness-build.log', BUILD / 'sim')
    files = ['tools/mn103_runner.c', 'tools/prepare_mn103_sim.py', 'tools/mn103_strict.patch',
             'toolchains/mn103-gnu-src/sim/mn10300/interp.c',
             'toolchains/mn103-gnu-src/sim/mn10300/mn10300.igen',
             'toolchains/mn103-gnu-build/penf-mn103']
    (BUILD / 'penf-build.json').write_text(json.dumps({'upstream': source, 'configure': CONFIGURE,
                                                    'sha256': {p: sha(ROOT / p) for p in files}}, indent=2)+'\n')
    print('Built:', BUILD / 'penf-mn103')


if __name__ == '__main__':
    main()
