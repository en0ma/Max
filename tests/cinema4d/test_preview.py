import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
import zlib
from host.cinema4d.preview import png_receipt, png_bytes_receipt, MAX_PNG_BYTES

def chunk(tag,data):
    return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
def png(w,h):
    data=b"".join(b"\0"+bytes([row%256,0,0])*w for row in range(h))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(data))+chunk(b"IEND",b"")

class PreviewReceiptTests(unittest.TestCase):
    def test_inline_png_bounds(self):
        raw=png(128,96)
        self.assertEqual(png_bytes_receipt(raw,128,96)["sha256"],hashlib.sha256(raw).hexdigest())
        for bad in (raw[:-1],raw+b"x",b"x"*(MAX_PNG_BYTES+1)):
            with self.assertRaises(ValueError): png_bytes_receipt(bad,128,96)
    def test_fresh_png_receipt_and_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"preview.png"
            raw=png(128,96)
            p.write_bytes(raw)
            self.assertEqual(png_receipt(p,128,96),{"width":128,"height":96,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
            with self.assertRaises(ValueError): png_receipt(p,96,128)
            for bad in (raw[:-1],raw+b"extra",raw[:25]+bytes([raw[25]^1])+raw[26:],b"\x89PNG\r\n\x1a\n"):
                p.write_bytes(bad)
                with self.assertRaises(ValueError): png_receipt(p,128,96)
if __name__=="__main__": unittest.main()
