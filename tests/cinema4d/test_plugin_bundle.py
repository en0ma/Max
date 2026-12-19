import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from host.cinema4d.plugin_bundle import digest, package, verify


class PluginBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.module = self.root / 'plugins'
        (self.module / 'omnibridge/res').mkdir(parents=True)
        (self.module / 'omnibridge/omnibridge_probe.xdl64').write_bytes(b'plugin')
        (self.module / 'omnibridge/res/strings.str').write_bytes(b'resources')
        self.archive = self.root / 'sdk.zip'
        self.archive.write_bytes(b'exact SDK')
        self.sdk = digest(self.archive)
        self.catalog = self.root / 'catalog.json'
        self.catalog.write_text(json.dumps({'sdk_archive_sha256': self.sdk}))
        self.bundle = self.root / 'bundle'
        # Minimal SDK fixture: only replace contract discovery, while hashes,
        # file copying, revision, version and module checks run normally.
        def load(path, archive=None):
            data = json.loads(Path(path).read_text())
            if archive and digest(archive) != data['sdk_archive_sha256']:
                raise ValueError('SDK mismatch')
            return data
        self.loader = patch('capability_registry.scene_catalog.load_manifest', side_effect=load)
        self.loader.start()
        self.addCleanup(self.loader.stop)

    def pack(self):
        return package(self.module, self.catalog, self.bundle, sdk_sha256=self.sdk,
                       source_sha='a' * 40, host_version='2027.1.1')

    def test_resources_and_exact_build_identity(self):
        metadata = self.pack()
        self.assertIn('omnibridge/res/strings.str', metadata['module_files'])
        self.assertEqual(verify(self.bundle, archive=self.archive, host_version='2027.1.1',
                                source_sha='a' * 40), metadata)
        for args in ({'host_version': '2026'}, {'source_sha': 'b' * 40}):
            with self.assertRaises(ValueError):
                verify(self.bundle, **args)
        self.archive.write_bytes(b'other SDK')
        with self.assertRaises(ValueError):
            verify(self.bundle, archive=self.archive)

    def test_modified_missing_and_extra_module_files(self):
        self.pack()
        resource = self.bundle / 'module/omnibridge/res/strings.str'
        resource.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            verify(self.bundle)
        resource.unlink()
        with self.assertRaises(ValueError):
            verify(self.bundle)
        resource.write_bytes(b'resources')
        (resource.parent / 'unexpected.dll').write_bytes(b'extra')
        with self.assertRaises(ValueError):
            verify(self.bundle)

    def test_catalog_and_duplicate_binary(self):
        self.pack()
        (self.bundle / 'scene-catalog.json').write_text('{}')
        with self.assertRaises(ValueError):
            verify(self.bundle)
        (self.module / 'omnibridge/omnibridge_probe_debug.xdl64').write_bytes(b'debug')
        with self.assertRaises(ValueError):
            package(self.module, self.catalog, self.root / 'second',
                    sdk_sha256=self.sdk, source_sha='a' * 40, host_version='2027')

    def test_existing_output_preserved(self):
        self.pack()
        before = (self.bundle / 'plugin-metadata.json').read_bytes()
        with self.assertRaises(FileExistsError):
            self.pack()
        self.assertEqual((self.bundle / 'plugin-metadata.json').read_bytes(), before)

    def test_current_reviewed_catalog_is_required_even_with_valid_hash(self):
        self.loader.stop()
        from capability_registry.scene_catalog import contracts
        catalog = dict(schema_version=1, evidence='scene_reviewed_contracts_sdk_syntax',
                       sdk_archive_sha256=self.sdk, runtime_enabled=False,
                       capabilities=[dict(row, syntax_symbols_observed=True if row['native_symbols'] else None)
                                     for row in contracts()])
        self.catalog.write_text(json.dumps(catalog))
        self.pack()
        verify(self.bundle, archive=self.archive)
        catalog['capabilities'].pop()
        path = self.bundle / 'scene-catalog.json'
        path.write_text(json.dumps(catalog))
        metadata_path = self.bundle / 'plugin-metadata.json'
        metadata = json.loads(metadata_path.read_text())
        metadata['catalog_sha256'] = digest(path)
        metadata_path.write_text(json.dumps(metadata))
        with self.assertRaises(ValueError):
            verify(self.bundle)
