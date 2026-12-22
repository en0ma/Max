"""Terminate a controller at actual file publication boundaries, without an SDK."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from capability_registry.external import rows
from host.cinema4d.external_checkpoint import publish
from host.cinema4d.native_jobs import NativeJob

IDENTITY = ("a"*64, "2027000", "b"*64)


def stage(job, digit):
    def execute(calls, results, prior):
        nonce = digit*32
        directory = job.workspace/("omni-"+nonce)
        directory.mkdir()
        source = prior/"external-result.c4d" if prior else job.root/"source.c4d"
        (directory/"external-input.c4d").write_bytes(source.read_bytes())
        (directory/"external-result.c4d").write_bytes(b"scene "+digit.encode())
        publish(directory, IDENTITY, nonce, 2)
        return directory, IDENTITY, {calls[0]["key"]: digit}
    return execute


def interrupt(root, boundary):
    job = NativeJob(root/"job", root/"work")
    rename = Path.rename
    write = Path.write_bytes

    def stop_at_publish(path, target):
        if path.name == boundary:
            write(path, path.read_bytes()[:5])
            os._exit(73)
        result = rename(path, target)
        if boundary == "committed" and target == job.record_path(1):
            os._exit(73)
        return result

    def stop_at_save(path, data):
        if path.name == boundary:
            write(path, data[:3])
            os._exit(73)
        return write(path, data)

    with patch.object(Path, "rename", stop_at_publish), patch.object(Path, "write_bytes", stop_at_save):
        job.advance(1, stage(job, "2"))


class InterruptionTests(unittest.TestCase):
    def create(self, root):
        (root/"work").mkdir()
        source = root/"original.c4d"
        source.write_bytes(b"original")
        ident = next(r["id"] for r in rows() if r["method"] == "first_object")
        plan = [[dict(key=k, capability_id=ident, arguments={})] for k in ("one", "two")]
        job = NativeJob.create(root/"job", root/"work", plan, source=source)
        job.advance(0, stage(job, "1"))
        return job

    def test_abrupt_process_exit(self):
        for boundary in ("stage-1.pending.tmp", "external-result.c4d", "artifact.json.tmp",
                         "checkpoint.json.tmp", "stage-1.json.tmp", "committed"):
            with self.subTest(boundary=boundary), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                job = self.create(root)
                child = subprocess.run([sys.executable, "-m", "tests.cinema4d.test_job_interruptions",
                                        tmp, boundary], cwd=Path(__file__).resolve().parents[2], timeout=60)
                self.assertEqual(child.returncode, 73)
                resumed = NativeJob(job.root, job.workspace)
                status = resumed.status()
                with self.assertRaises(ValueError):
                    resumed.advance(1, lambda *_: self.fail("automatic replay"))
                if boundary == "committed":
                    self.assertTrue(status["complete"])
                    self.assertEqual(status["results"]["two"], "2")
                    with self.assertRaises(ValueError):
                        resumed.recover(1)
                else:
                    self.assertTrue(status["uncertain"])
                    self.assertEqual(status["results"], {"one": "1"})
                    self.assertEqual(status["checkpoint"], "omni-"+"1"*32)
                    resumed.recover(1)
                    files = list(job.root.glob("abandoned-1-*"))
                    self.assertEqual(len(files), 2 if boundary == "stage-1.json.tmp" else 1)
                    final = resumed.advance(1, stage(resumed, "3"))
                    self.assertTrue(final["complete"])
                    self.assertEqual(final["results"]["two"], "3")
                self.assertEqual((root/"original.c4d").read_bytes(), b"original")
                self.assertEqual((job.root/"source.c4d").read_bytes(), b"original")

    def test_invalid_partial_records_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = self.create(Path(tmp))
            marker = job.pending_path(1).with_suffix(".pending.tmp")
            result = job.record_path(1).with_suffix(".json.tmp")
            marker.write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                job.recover(1)
            marker.write_bytes(b"")
            result.write_bytes(b"{}")
            with self.assertRaises(ValueError):
                job.recover(1)
            marker.unlink()
            with self.assertRaises(ValueError):
                job.recover(1)
            self.assertEqual(result.read_bytes(), b"{}")


if __name__ == "__main__":
    interrupt(Path(sys.argv[1]), sys.argv[2])
