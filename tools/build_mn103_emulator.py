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
ENGINE_SHA256 = '12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267'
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


def run(args, log, cwd=None):
    print('Running:', ' '.join(map(str, args)), flush=True)
    with log.open('w') as out:
        proc = subprocess.run(args, cwd=cwd or log.parent, stdout=out, stderr=subprocess.STDOUT)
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


def check_destination(engine, overwrite_verified):
    if not overwrite_verified and engine.is_file() and sha(engine) == ENGINE_SHA256:
        raise ValueError(f'Refusing to replace the verified engine at {engine}. '
                         'Choose another --build-dir or explicitly pass --overwrite-verified.')


def link_harness(build, target):
    """Rebuild the module registry and link using the configured simulator flags."""
    sim = build / 'sim'
    runner = os.path.relpath(ROOT / 'tools/mn103_runner.c', sim).replace(' ', r'\ ')
    makefile = sim / 'penf-harness.mk'
    makefile.write_text(f'''PENF_LIBS = mn10300/libsim.a $(SIM_COMMON_LIBS)

.PHONY: penf-archives
penf-archives:
\t@printf '%s\\n' $(filter %.a %.la,$(PENF_LIBS)) > penf-archives.txt

# Keep the registry from nm. Suppress the implicit stamp-modules source scan.
mn10300/modules.c: ;

mn10300/penf_runner.o: {runner}
\t$(COMPILE) -c -o $@ "$<"

{target}: mn10300/penf_runner.o $(PENF_LIBS)
\t$(LINK) mn10300/penf_runner.o $(PENF_LIBS) $(LIBS)
''')
    make = ['make', '-f', 'Makefile', '-f', makefile.name]
    run([*make, 'penf-archives'], build / 'archives.log', sim)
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
    run([*make, target, 'V=1'], build / 'harness-build.log', sim)
    return archives, names


def build_harness(source, build=None, *, overwrite_verified=False):
    """Keep the installed executable and manifest intact until verification passes."""
    if build is None:
        build = BUILD
    engine = build / 'penf-mn103'
    modules = build / 'sim/mn10300/modules.c'
    with TemporaryDirectory(dir=build, prefix='penf-link-') as tmp:
        staged = Path(tmp) / engine.name
        archives, names = link_harness(build, os.path.relpath(staged, build / 'sim'))
        if sha(modules) != MODULES_SHA256:
            raise ValueError('MN10300 modules.c changed during the harness build')
        files = [ROOT / 'tools/build_mn103_emulator.py', ROOT / 'tools/mn103_runner.c',
                 ROOT / 'tools/prepare_mn103_sim.py', ROOT / 'tools/mn103_strict.patch',
                 SRC / 'sim/mn10300/interp.c', SRC / 'sim/mn10300/mn10300.igen']
        hashes = {os.path.relpath(path, ROOT): sha(path) for path in files}
        hashes[os.path.relpath(modules, ROOT)] = MODULES_SHA256
        hashes[os.path.relpath(engine, ROOT)] = sha(staged)
        record = {
            'upstream': source, 'configure': CONFIGURE,
            'local_build_adjustment': 'Regenerated modules.c from defined sim_install_* symbols '
                                      'in the linked archives before linking the harness.',
            'module_archives': archives, 'module_installers': names, 'sha256': hashes,
        }
        manifest = Path(tmp) / 'penf-build.json'
        manifest.write_text(json.dumps(record, indent=2) + '\n')
        check_destination(engine, overwrite_verified)
        staged.replace(engine)
        manifest.replace(build / manifest.name)
    print('Built:', engine)


def build_emulator(args):
    build = args.build_dir.absolute()
    check_destination(build / 'penf-mn103', args.overwrite_verified)
    if not (SRC / '.penf-source.json').is_file():
        if not args.archive:
            raise ValueError('A fresh build requires --archive for the pinned upstream revision')
        extract_source(args.archive, SRC)
    source = json.loads((SRC / '.penf-source.json').read_text())
    if not verified_source(source):
        raise ValueError('Unexpected source provenance')
    subprocess.run([sys.executable, str(ROOT / 'tools/prepare_mn103_sim.py')], check=True)
    build.mkdir(parents=True, exist_ok=True)
    if not (build / 'Makefile').is_file():
        run([str(SRC / 'configure'), *CONFIGURE], build / 'configure.log')
    run(['make', f'-j{args.jobs}', 'all-sim', 'MAKEINFO=true'], build / 'build.log')
    build_harness(source, build, overwrite_verified=args.overwrite_verified)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('--archive', type=Path)
    p.add_argument('--jobs', type=int, default=2)
    p.add_argument('--build-dir', type=Path, default=BUILD,
                   help='Build and install directory (default: %(default)s)')
    p.add_argument('--overwrite-verified', action='store_true',
                   help='Allow replacement of the SHA-256 pinned research executable')
    try:
        build_emulator(p.parse_args())
    except (ValueError, tarfile.TarError, OSError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
