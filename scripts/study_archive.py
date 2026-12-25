#!/usr/bin/env python3
"""Retain local study evidence without replacing originals. See docs/research/README.md."""

import argparse
from collections import Counter
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

_IS_WINDOWS = sys.platform == 'win32'
_LIBC = None if _IS_WINDOWS else ctypes.CDLL(None, use_errno=True)
_META = '.study-archive'
_BLOCK = 1024 * 1024
_UNSUPPORTED = {errno.EXDEV, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP,
                errno.ENOTTY, errno.EINVAL}


def _clone(source, staged):
    """Request a real copy-on-write clone. Never infer sharing from copy speed."""
    if sys.platform == 'darwin':
        clone = getattr(_LIBC, 'fclonefileat', None)
        if clone is None:
            return False
        # Absolute target, AT_FDCWD, CLONE_NOOWNERCOPY. Do not copy source ACLs.
        if clone(source.fileno(), -2, os.fsencode(staged), 0x0002):
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
    elif sys.platform.startswith('linux'):
        import fcntl
        with staged.open('xb') as out:
            fcntl.ioctl(out, getattr(fcntl, 'FICLONE', 0x40049409), source.fileno())
    else:
        return False
    return True


def _stage(source, staged):
    try:
        if _clone(source, staged):
            return 'cloned'
    except OSError as error:
        if error.errno not in _UNSUPPORTED:
            raise
        staged.unlink(missing_ok=True)
    source.seek(0)
    with staged.open('xb') as out:
        shutil.copyfileobj(source, out, _BLOCK)
    return 'copied'


def _publish(staged, target):
    """Rename exclusively where supported, otherwise link only the private staging inode."""
    if _IS_WINDOWS:
        # Windows os.rename() calls MoveFileExW without MOVEFILE_REPLACE_EXISTING (atomic, no-replace).
        os.rename(staged, target)
        return
    if sys.platform == 'darwin':
        result = _LIBC.renamex_np(os.fsencode(staged), os.fsencode(target), 4)  # RENAME_EXCL
    elif sys.platform.startswith('linux') and hasattr(_LIBC, 'renameat2'):
        result = _LIBC.renameat2(-100, os.fsencode(staged), -100, os.fsencode(target), 1)  # RENAME_NOREPLACE
    else:
        result = None
    if result == 0:
        return
    code = ctypes.get_errno()
    if result is not None and code not in _UNSUPPORTED:
        raise OSError(code, os.strerror(code), target)
    os.link(staged, target)
    staged.unlink()


def _stamp(info):
    if _IS_WINDOWS:
        # Windows lstat() reports creation time in st_ctime_ns while fstat() reports change time.
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns)
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _check_unchanged(path, info):
    if _stamp(info) != _stamp(path.lstat()):
        raise ValueError(f'File changed during archival: {path}')


def _open(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f'Expected a regular file: {path}')
    flags = (
        os.O_RDONLY
        | getattr(os, 'O_BINARY', 0)
        | getattr(os, 'O_NOFOLLOW', 0)
        | getattr(os, 'O_NONBLOCK', 0)
    )
    stream = os.fdopen(os.open(path, flags), 'rb')
    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
        stream.close()
        raise ValueError(f'File type changed: {path}')
    return stream


def _check_acl(path):
    if sys.platform == 'darwin':
        # macOS may inherit grants from the destination even with mode 0600.
        _LIBC.acl_get_file.restype = ctypes.c_void_p
        acl = _LIBC.acl_get_file(os.fsencode(path), 0x100)  # ACL_TYPE_EXTENDED
        if acl:
            _LIBC.acl_free(ctypes.c_void_p(acl))
            raise ValueError(f'Choose a private location without extended ACLs: {path}')
        if ctypes.get_errno() not in (errno.ENOENT, errno.ENOTSUP):
            raise OSError(ctypes.get_errno(), 'Cannot check archive permissions', path)


def _private(fd, path):
    info = os.fstat(fd)
    if info.st_nlink != 1 or (not _IS_WINDOWS and info.st_uid != os.geteuid()):
        raise ValueError(f'Expected an independent owner-controlled archive file: {path}')
    _check_acl(path)
    if not _IS_WINDOWS and (info.st_mode & 0o7077):
        raise ValueError(f'Archive file needs owner-only permissions (found {stat.S_IMODE(info.st_mode):04o}): {path}')


def _read(path, *, private_digest=None):
    """Hash bounded chunks from a stable regular file."""
    with _open(path) as stream:
        info = os.fstat(stream.fileno())
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(_BLOCK), b''):
            digest.update(block)
        _check_unchanged(path, info)
        checksum = digest.hexdigest()
        if checksum == private_digest:
            _private(stream.fileno(), path)
    return info, checksum


def _archive_root(path):
    if path.is_symlink() or '..' in path.parts:
        raise ValueError(f'Choose a real archive directory: {path}')
    root = path.resolve()
    for parent in (root, *root.parents):
        if (parent / '.git').exists() and parent / '.data' not in (root, *root.parents):
            raise ValueError('Use an external archive or the ignored .data directory for private research')
    return root


def _directory(path, *, create=True):
    """Create missing ancestors privately. Never modify a shared parent."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        if not create:
            return
        if not path.parent.exists():
            _directory(path.parent)
        path.mkdir(mode=0o700, exist_ok=True)
        info = path.lstat()
        if not _IS_WINDOWS and (info.st_mode & 0o077):
            raise ValueError(f'Cannot create a private directory: {path}')
    if stat.S_ISREG(info.st_mode):
        raise NotADirectoryError(str(path))
    if not stat.S_ISDIR(info.st_mode) or (not _IS_WINDOWS and (info.st_uid != os.geteuid() or info.st_mode & 0o022)):
        raise ValueError(f'Expected an owner-controlled directory, not a link or shared location: {path}')
    _check_acl(path)


def _parents(root, relative, *, create=True):
    for parent in reversed(relative.parents):
        _directory(root / parent, create=create)


def _existing(path, source_info, digest):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if stat.S_ISDIR(info.st_mode):
        return 'directory'
    if os.path.samestat(info, source_info):
        raise ValueError(f'Archive aliases the source: {path}')
    if info.st_nlink != 1 or (not _IS_WINDOWS and info.st_uid != os.geteuid()):
        raise ValueError(f'Unsafe existing archive file: {path}')
    return _read(path, private_digest=digest)[1]


def _retain(source, root, relative, peers):
    """Keep the first version at its original name and all others by path and digest."""
    info, digest = _read(source)
    target = root / relative
    try:
        _parents(root, relative)
        existing = _existing(target, info, digest)
    except NotADirectoryError:
        existing = 'blocked'
    if existing is not None and existing != digest:
        key = hashlib.sha256(os.fsencode(relative) + bytes.fromhex(digest)).hexdigest()
        version = Path(_META, 'versions', key, relative)
        _parents(root, version)
        target = root / version
        existing = _existing(target, info, digest)
        if existing is not None and existing != digest:
            raise ValueError(f'Conflicting bytes at version path: {target}')

    method = 'reused'
    if existing is None:
        # A verified destination peer can be cloned even if the source is on another volume.
        with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
            staged = Path(scratch) / 'payload'
            with _open(peers.get(digest, source)) as stream:
                method = _stage(stream, staged)
            staged.chmod(0o600)
            actual, checksum = _read(staged, private_digest=digest)
            if actual.st_size != info.st_size or checksum != digest:
                raise ValueError(f'Archive verification failed: {source}')
            _check_unchanged(source, info)
            _publish(staged, target)
    else:
        _check_unchanged(source, info)
    peers[digest] = target
    return {'path': str(target.relative_to(root)), 'bytes': info.st_size, 'sha256': digest}, method


def archive_file(source, target):
    """Retain one fixed recipe input or stop before a catalog can name the wrong bytes."""
    target = Path(target).absolute()
    if target.name in ('', '..', '.git', _META):
        raise ValueError(f'Expected an archive filename: {target}')
    record, _ = _retain(Path(source), _archive_root(target.parent), Path(target.name), {})
    if record['path'] != target.name:
        raise FileExistsError(f'{target} differs. Incoming evidence retained at {target.parent / record["path"]}')
    return record


def _inventory(root, selections):
    entries = {}

    def visit(relative):
        if relative in entries:
            return
        if '.git' in relative.parts or relative.parts[:1] == (_META,):
            raise ValueError(f'Reserved archive path: {relative}')
        path = root / relative
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            entries[relative] = (_stamp(info), True)
            for child in path.iterdir():
                visit(relative / child.name)
        elif stat.S_ISREG(info.st_mode):
            entries[relative] = (_stamp(info), False)
        else:
            raise ValueError(f'Cannot archive links or special files: {path}')

    for name in selections:
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError(f'Expected a path relative to the study root: {name}')
        for parent in relative.parents:
            if (root / parent).is_symlink():
                raise ValueError(f'Linked input directory: {parent}')
        visit(relative)
    return entries


def _preview(destination, entries):
    """Inspect names and sizes only. An occupied file may still be reusable by digest."""
    files, conflicts = {}, []
    for path, (stamp, directory) in sorted(entries.items()):
        if not directory:
            files[str(path)] = stamp[2]  # st_size from the source inventory
        try:
            _parents(destination, path, create=False)
            if directory:
                _directory(destination / path, create=False)
            else:
                (destination / path).lstat()
                conflicts.append(str(path))
        except FileNotFoundError:
            continue
        except NotADirectoryError:
            conflicts.append(str(path))
    return {'dryRun': True, 'files': files, 'totalBytes': sum(files.values()), 'possibleConflicts': conflicts}


def archive_tree(source, destination, selections, *, dry_run=False):
    """Retain selected trees and seal an immutable inventory only after verification."""
    source, destination = (Path(path).expanduser().absolute() for path in (source, destination))
    if source.is_symlink():
        raise ValueError('Choose a real source directory')
    source, destination = source.resolve(strict=True), _archive_root(destination)
    if not source.is_dir():
        raise ValueError('Select a source directory and relative study paths')
    if source == destination or source in destination.parents or destination in source.parents:
        raise ValueError('Source and archive roots must be disjoint')
    entries = _inventory(source, selections)
    if not entries:
        raise ValueError('No paths selected')
    if dry_run:
        return _preview(destination, entries)
    peers, records, counts = {}, {}, Counter()
    for path, (_, directory) in sorted(entries.items()):
        if directory:
            try:
                _parents(destination, path)
                _directory(destination / path)
            except NotADirectoryError:
                pass  # Each descendant will use its version path.
            continue
        record, method = _retain(source / path, destination, path, peers)
        records[str(path)] = record
        counts[method] += 1
        if record['path'] != str(path):
            counts['conflicts'] += 1
    if entries != _inventory(source, selections):
        raise ValueError('Study changed during archival. Stop writers and rerun.')

    # Omit methods and timestamps so repeating the same snapshot also reuses its receipt.
    directories = sorted(str(path) for path, (_, directory) in entries.items() if directory and path.parts)
    receipt = {'sourceRoot': str(source), 'files': records, 'directories': directories, 'status': 'verified'}
    payload = (json.dumps(receipt, sort_keys=True) + '\n').encode()
    digest = hashlib.sha256(payload).hexdigest()
    name = digest + '.json'
    relative = Path(_META, 'receipts', name)
    _parents(destination, relative)
    target = destination / relative
    if not target.exists():
        with tempfile.TemporaryDirectory(dir=target.parent) as scratch:
            staged = Path(scratch) / name
            staged.write_bytes(payload)
            staged.chmod(0o600)
            if _read(staged, private_digest=digest)[1] != digest:
                raise ValueError('Receipt verification failed')
            _publish(staged, target)
    elif _read(target, private_digest=digest)[1] != digest:
        raise ValueError(f'Invalid existing receipt: {target}')
    return {**counts, 'files': len(records), 'receipt': str(relative)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true',
                        help='list selected files, bytes and possible path conflicts without hashing or writing')
    parser.add_argument('source_root')
    parser.add_argument('archive_root')
    parser.add_argument('paths', nargs='+', help='relative files or directories, or . for the entire study')
    args = parser.parse_args()
    try:
        print(json.dumps(archive_tree(args.source_root, args.archive_root, args.paths, dry_run=args.dry_run)))
    except (OSError, ValueError) as error:
        parser.exit(1, f'Archive incomplete: {error}\n')


if __name__ == '__main__':
    main()
