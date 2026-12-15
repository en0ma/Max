import unittest
from types import SimpleNamespace
from host.cinema4d.command_adapter import CommandContract,command_handler

class CommandTests(unittest.TestCase):
    def test_reviewed_dispatch_and_readback(self):
        doc={"count":0}
        api=SimpleNamespace(documents=SimpleNamespace(GetActiveDocument=lambda:doc),
            GetCommandName=lambda i:"Reviewed",IsCommandEnabled=lambda i:True,
            CallCommand=lambda i:doc.update(count=doc["count"]+1) is None)
        c=CommandContract(123,"Reviewed",lambda d,a:not a,lambda d,a:d["count"],
            lambda d,a,before,after:after==before+1,lambda d,a,after:{"count":after})
        h=command_handler(api,doc,c)
        self.assertFalse(h.validate({"command_id":4}))
        self.assertTrue(h.validate({}))
        self.assertEqual(h.execute({}),{"count":1})
        api.GetCommandName=lambda i:"Other"
        self.assertFalse(h.validate({}))
        with self.assertRaises(RuntimeError): h.execute({})
        self.assertEqual(doc["count"],1)
        api.GetCommandName=lambda i:"Reviewed"
        api.CallCommand=lambda i:True
        with self.assertRaises(RuntimeError): h.execute({})
if __name__=="__main__": unittest.main()
