import ctypes
import errno
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from host.cinema4d import receipt_reads,native_mcp,desktop_mcp,rpc_lab as rpc

class Process:
    def poll(self):return None

def denied(code=None):
    error=PermissionError(errno.EACCES,'synthetic locked receipt')
    if code is not None:error.winerror=code
    return error

class ReceiptReadTests(unittest.TestCase):
    def test_sharing_errors_have_a_short_grace_and_preserve_the_original_error(self):
        with patch.object(receipt_reads,'WINDOWS',True):
            for code in (None,32,33):
                clock=iter((10.,12.))
                reader=receipt_reads.ReceiptRead(clock=lambda:next(clock));error=denied(code)
                def locked():raise error
                self.assertIsNone(reader.attempt(locked))
                with self.assertRaises(PermissionError) as caught:reader.attempt(locked)
                self.assertIs(caught.exception,error)

    def test_explicit_access_denial_and_non_windows_errors_are_not_retried(self):
        for windows,code in ((True,5),(True,1314),(False,None),(False,32)):
            with patch.object(receipt_reads,'WINDOWS',windows):
                error=denied(code)
                def unreadable():raise error
                with self.assertRaises(PermissionError) as caught:receipt_reads.ReceiptRead().attempt(unreadable)
                self.assertIs(caught.exception,error)

    def test_receipt_retry_does_not_resubmit_a_native_operation(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/('omni-'+'a'*32);directory.mkdir()
            worker=native_mcp.NativeProcess(directory,Process(),timeout=1)
            request=rpc.scene_request(1,4,2)
            reply=rpc.RES.pack(rpc.MAGIC,1,0,1,2,0)
            target=directory/'1.response';target.write_bytes(reply)
            original=Path.open;attempts=[]
            def open_file(path,*args,**kwargs):
                if path==target and args==('rb',):
                    attempts.append(path)
                    if len(attempts)==1:raise denied()
                return original(path,*args,**kwargs)
            with patch.object(receipt_reads,'WINDOWS',True),patch.object(Path,'open',new=open_file):
                self.assertEqual(worker.execute(request),reply)
            self.assertEqual(len(attempts),2)
            self.assertEqual(worker.sequence,1)
            self.assertEqual([p.name for p in directory.glob('*.request')],['1.request'])
            self.assertFalse(worker.failed)

    def test_startup_and_desktop_read_waits_recover_after_a_sharing_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Reproduce distinct spellings of the same physical path on all
            # platforms; Windows may similarly resolve an 8.3 temp path.
            (Path(tmp)/'nested').mkdir()
            directory=desktop_mcp.prepare(Path(tmp)/'nested'/'..')
            native=native_mcp.NativeProcess(directory,Process(),timeout=1)
            desktop=desktop_mcp.DesktopWorker(directory,timeout=1)
            payload=('OBN1 '+native.nonce+' 2027101 0').encode()
            (directory/'ready').write_bytes(payload)
            original=Path.open
            for worker in (native,desktop):
                target=worker.directory/'ready'
                attempts=[]
                def open_file(path,*args,**kwargs):
                    if path==target and args==('rb',):
                        attempts.append(path)
                        if len(attempts)==1:raise denied(32)
                    return original(path,*args,**kwargs)
                with patch.object(receipt_reads,'WINDOWS',True),patch.object(Path,'open',new=open_file):
                    self.assertEqual(worker.wait('ready',128),payload)
                self.assertEqual(len(attempts),2)

    def test_retry_still_checks_bounds_process_liveness_and_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/('omni-'+'b'*32);directory.mkdir()
            (directory/'ready').write_bytes(b'too large')
            worker=native_mcp.NativeProcess(directory,Process(),timeout=.01)
            with self.assertRaises(RuntimeError):worker.wait('ready',1)
            original=Path.open
            def locked(path,*args,**kwargs):
                if path==directory/'ready':raise denied(33)
                return original(path,*args,**kwargs)
            with patch.object(receipt_reads,'WINDOWS',True),patch.object(Path,'open',new=locked):
                with self.assertRaises(TimeoutError):worker.wait('ready',128)
                worker.process=type('Stopped',(),{'poll':lambda self:1})()
                with self.assertRaisesRegex(RuntimeError,'process stopped'):worker.wait('ready',128)

    @unittest.skipUnless(os.name=='nt','actual Windows handle-sharing regression')
    def test_windows_locked_receipt_becomes_readable_without_changing_permissions(self):
        from ctypes import wintypes
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.CreateFileW.argtypes=[wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,ctypes.c_void_p,
                                   wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE]
        kernel.CreateFileW.restype=wintypes.HANDLE
        kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle.restype=wintypes.BOOL
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/('omni-'+'c'*32);directory.mkdir()
            target=directory/'ready';target.write_bytes(('OBN1 '+'c'*32+' 2027101 0').encode())
            handle=kernel.CreateFileW(str(target),0x80000000,0,None,3,0x80,None)
            self.assertNotEqual(handle,ctypes.c_void_p(-1).value)
            released=threading.Event()
            def unlock():
                released.wait(2);kernel.CloseHandle(handle)
            thread=threading.Thread(target=unlock);thread.start()
            original=Path.open;denials=[]
            def open_file(path,*args,**kwargs):
                try:return original(path,*args,**kwargs)
                except PermissionError:
                    if path==target:
                        denials.append(path);released.set()
                    raise
            try:
                worker=native_mcp.NativeProcess(directory,Process(),timeout=1)
                with patch.object(Path,'open',new=open_file):
                    self.assertEqual(worker.ready(),'2027101')
                self.assertTrue(denials)
                self.assertEqual(worker.sequence,0)
            finally:released.set();thread.join(timeout=2)

if __name__=='__main__':unittest.main()
