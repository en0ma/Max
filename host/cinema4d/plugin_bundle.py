"""Package and verify the complete native module for local acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def files(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('module directory required')
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError('bundle links are unsupported')
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path)
        elif not path.is_dir():
            raise ValueError('unsupported module entry')
    return result


def verify(bundle, *, archive=None, host_version=None, source_sha=None):
    bundle = Path(bundle)
    if bundle.is_symlink():
        raise ValueError('bundle directory link')
    metadata_path = bundle / 'plugin-metadata.json'
    catalog = bundle / 'scene-catalog.json'
    if metadata_path.is_symlink() or catalog.is_symlink():
        raise ValueError('bundle metadata link')
    metadata = json.loads(metadata_path.read_text(encoding='utf-8-sig'))
    if metadata.get('artifact_schema') != 2:
        raise ValueError('unsupported bundle schema; download a new artifact')
    if not re.fullmatch('[0-9a-f]{40}', str(metadata.get('source_sha', ''))):
        raise ValueError('bundle source revision')
    if source_sha is not None and source_sha != metadata['source_sha']:
        raise ValueError('checkout does not match artifact source revision')
    if not re.fullmatch('[0-9a-f]{64}', str(metadata.get('sdk_sha256', ''))):
        raise ValueError('bundle SDK fingerprint')
    if not isinstance(metadata.get('commandline_version'), str) or not metadata['commandline_version'].strip():
        raise ValueError('missing host version')
    if host_version is not None and host_version != metadata['commandline_version']:
        raise ValueError('Cinema 4D executable version does not match bundle')
    actual = files(bundle / 'module')
    if not actual or actual != metadata.get('module_files'):
        raise ValueError('module file inventory or hash mismatch')
    binaries = [path for path in actual if Path(path).match('omnibridge_probe*.xdl64')]
    if len(binaries) != 1 or metadata.get('module_binary') != binaries[0]:
        raise ValueError('unique native module required')
    if digest(catalog) != metadata.get('catalog_sha256'):
        raise ValueError('catalog hash mismatch')
    # Recheck the current checkout's reviewed contract, not just a JSON hash.
    from capability_registry.scene_catalog import load_manifest
    manifest = load_manifest(catalog, archive)
    if manifest['sdk_archive_sha256'] != metadata['sdk_sha256']:
        raise ValueError('catalog SDK does not match bundle')
    return metadata


def package(module, catalog, output, *, sdk_sha256, host_version, source_sha):
    module, catalog, output = Path(module), Path(catalog), Path(output)
    inventory = files(module)
    # Validate inputs before creating a destination that must remain new.
    binaries = [path for path in inventory if Path(path).match('omnibridge_probe*.xdl64')]
    if len(binaries) != 1:
        raise ValueError('unique native module required')
    from capability_registry.scene_catalog import load_manifest
    manifest = load_manifest(catalog)
    if manifest['sdk_archive_sha256'] != sdk_sha256.lower():
        raise ValueError('catalog SDK does not match build')
    if not re.fullmatch('[0-9a-f]{40}', source_sha) or not host_version.strip():
        raise ValueError('source revision and host version required')
    output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(module, output / 'module')
    shutil.copyfile(catalog, output / 'scene-catalog.json')
    metadata = dict(artifact_schema=2, source_sha=source_sha,
                    sdk_sha256=sdk_sha256.lower(), commandline_version=host_version,
                    module_binary=binaries[0], module_files=inventory,
                    catalog_sha256=digest(output / 'scene-catalog.json'))
    (output / 'plugin-metadata.json').write_text(json.dumps(metadata, indent=2) + '\n', encoding='utf-8')
    verify(output)
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    pack = sub.add_parser('package')
    for key in ('module', 'catalog', 'output', 'sdk-sha256', 'host-version', 'source-sha'):
        pack.add_argument('--' + key, required=True)
    check = sub.add_parser('verify')
    check.add_argument('--bundle', required=True)
    check.add_argument('--archive', required=True)
    check.add_argument('--host-version', required=True)
    check.add_argument('--source-sha', required=True)
    args = vars(parser.parse_args())
    action = args.pop('action')
    result = package(**args) if action == 'package' else verify(**args)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
