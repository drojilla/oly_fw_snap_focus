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
import re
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
MODULES_SHA256 = '027e6d534c7051610cb19059a26daa5102ed2cd3c0baf75eb3a139aadf84ad9d'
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


def regenerate_modules(path, symbols):
    """Reproduce sim/common/local.mk from global text definitions in nm -g output."""
    # Mach-O adds one leading underscore. Ignore archive headings and references
    # (including the old modules.o's own undefined installer symbols).
    definitions = re.findall(r'\bT[ \t]+_?(sim_install_[A-Za-z0-9_]+)[ \t]*$',
                             symbols, re.MULTILINE)
    names = sorted(set(definitions))
    content = '\n'.join([
        '/* Do not modify this file.  */',
        '/* It is created automatically by the Makefile.  */',
        '#include "libiberty.h"',
        '#include "sim-module.h"',
        *(f'extern MODULE_INIT_FN {name};' for name in names),
        'MODULE_INSTALL_FN * const sim_modules_detected[] = {',
        *(f'  {name},' for name in names),
        '};',
        'const int sim_modules_detected_len = ARRAY_SIZE (sim_modules_detected);',
        '',
    ]).encode('ascii')
    if hashlib.sha256(content).hexdigest() != MODULES_SHA256:
        raise ValueError(f'Unexpected MN10300 module definitions: {names}')
    changed = not path.exists() or path.read_bytes() != content
    if changed:
        path.write_bytes(content)
    return names, changed


def build_harness(source):
    """Rebuild the module registry and link using the configured simulator flags."""
    sim = BUILD / 'sim'
    makefile = sim / 'penf-harness.mk'
    makefile.write_text('''PENF_LIBS = mn10300/libsim.a $(SIM_COMMON_LIBS)

.PHONY: penf-archives
penf-archives:
\t@printf '%s\\n' $(filter %.a %.la,$(PENF_LIBS)) > penf-archives.txt

mn10300/penf_runner.o: ../../../tools/mn103_runner.c
\t$(COMPILE) -c -o $@ $<

../penf-mn103: mn10300/penf_runner.o $(PENF_LIBS)
\t$(LINK) mn10300/penf_runner.o $(PENF_LIBS) $(LIBS)
''')
    make = ['make', '-f', 'Makefile', '-f', makefile.name]
    run([*make, 'penf-archives'], BUILD / 'archives.log', sim)
    archives = []
    for line in (sim / 'penf-archives.txt').read_text().splitlines():
        path = Path(line)
        # The pinned static build keeps libtool's .la archives under .libs.
        if path.suffix == '.la':
            path = path.parent / '.libs' / path.with_suffix('.a').name
        archives.append(str(path))
    symbols = subprocess.check_output(['nm', '-g', *archives], cwd=sim, text=True)
    modules = sim / 'mn10300/modules.c'
    names, changed = regenerate_modules(modules, symbols)
    if changed:
        # Force modules.o, libsim.a and the final link even on coarse timestamps.
        make.extend(['-W', 'mn10300/modules.c'])
    run([*make, '../penf-mn103', 'V=1'], BUILD / 'harness-build.log', sim)
    if sha(modules) != MODULES_SHA256:
        raise ValueError('MN10300 modules.c changed during the harness build')
    files = ['tools/build_mn103_emulator.py', 'tools/mn103_runner.c',
             'tools/prepare_mn103_sim.py', 'tools/mn103_strict.patch',
             'toolchains/mn103-gnu-src/sim/mn10300/interp.c',
             'toolchains/mn103-gnu-src/sim/mn10300/mn10300.igen',
             'toolchains/mn103-gnu-build/sim/mn10300/modules.c',
             'toolchains/mn103-gnu-build/penf-mn103']
    record = {
        'upstream': source, 'configure': CONFIGURE,
        'local_build_adjustment': 'Regenerated modules.c from defined sim_install_* symbols '
                                  'in the linked archives before linking the harness.',
        'module_archives': archives, 'module_installers': names,
        'sha256': {p: sha(ROOT / p) for p in files},
    }
    (BUILD / 'penf-build.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Built:', BUILD / 'penf-mn103')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive', type=Path)
    p.add_argument('--jobs', type=int, default=2)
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
    build_harness(source)


if __name__ == '__main__':
    main()
