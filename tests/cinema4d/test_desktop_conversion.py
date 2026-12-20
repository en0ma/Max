"""Real MCP stdio tests against a synthetic conversion owner."""
import asyncio
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from tests.cinema4d.desktop_conversion_fixture import ConversionFixture
from host.cinema4d import desktop_mcp as desktop


class DesktopConversionTests(unittest.TestCase):
    def check(self, fault=None):
        import mcp
        actual = mcp.StdioServerParameters
        with tempfile.TemporaryDirectory() as tmp:
            fixture = ConversionFixture(tmp)
            if fault:
                setattr(fixture, fault, True)
            thread = threading.Thread(target=fixture.run)
            thread.start()
            def parameters(**kwargs):
                script = 'from host.cinema4d import desktop_mcp as d; d.checkout_revision=lambda:"'+('1'*40)+'"; d.main()'
                kwargs['args'] = ['-c', script, *kwargs['args'][2:]]
                return actual(**kwargs)
            args = SimpleNamespace(session=fixture.directory, bundle=fixture.bundle,
                                   archive=fixture.archive, startup_timeout=5, command='conversion-smoke')
            try:
                with patch.object(mcp, 'StdioServerParameters', parameters):
                    if fault:
                        with self.assertRaises(ExceptionGroup):
                            asyncio.run(desktop.smoke(args))
                        self.assertNotIn('save_copy', fixture.calls)
                    else:
                        report = asyncio.run(desktop.smoke(args))
                        self.assertTrue(report['verified'])
                        self.assertTrue(report['source_preservation_verified'])
                        self.assertTrue(report['result_hierarchies_verified'])
                        self.assertTrue(report['detached_release_verified'])
                        self.assertTrue(report['native_save_reload_verified'])
                        self.assertFalse(report['undo_redo_verified'])
                        self.assertEqual(report['conversions']['MCOMMAND_CURRENTSTATETOOBJECT']['nodes'], 3)
                        self.assertEqual(len(report['conversions']), 4)
                        self.assertEqual(len(fixture.objects), 14)
                        self.assertFalse(fixture.detached)
                        self.assertEqual(fixture.calls.count('modeling_command'), 5)
                        self.assertEqual(fixture.calls.count('free_object'), 1)
                        self.assertLess(len(fixture.calls), 1000)
                thread.join(timeout=5)
                self.assertFalse(thread.is_alive())
                self.assertIsNone(fixture.error)
                self.assertTrue((fixture.directory/'desktop.closed').is_file())
            finally:
                fixture.stop.set();thread.join(timeout=5)

    def test_all_conversions_hierarchy_transfer_and_disposal(self):self.check()
    def test_source_mutation_prevents_publication(self):self.check('mutate_source')
    def test_result_wrong_parent_prevents_publication(self):self.check('corrupt_hierarchy')
    def test_wrong_split_corners_prevent_publication(self):self.check('corrupt_split')
