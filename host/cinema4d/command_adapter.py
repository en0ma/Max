"""General reviewed Cinema command adapter for the owner-thread dispatcher.

The installed command catalog is trusted embedding configuration. Remote
arguments never select a numeric command, sub-ID, arbitrary callback or doc.
The caller must supply independent precondition/readback functions.
"""
from dataclasses import dataclass
from threading import get_ident
from capability_registry.dispatcher import Handler

@dataclass(frozen=True)
class CommandContract:
    command_id:int
    expected_name:str
    validate:object
    snapshot:object
    verify:object
    result:object

def command_handler(c4d,document,contract):
    if (not isinstance(contract,CommandContract) or type(contract.command_id) is not int or
        contract.command_id<=0 or not contract.expected_name or
        not all(callable(x) for x in (contract.validate,contract.snapshot,contract.verify,contract.result))):
        raise ValueError("invalid reviewed command contract")
    owner=get_ident()
    def active():
        return (get_ident()==owner and c4d.documents.GetActiveDocument()==document and
                c4d.GetCommandName(contract.command_id)==contract.expected_name and
                bool(c4d.IsCommandEnabled(contract.command_id)))
    def validate(args):
        return active() and contract.validate(document,args)
    def execute(args):
        if not active() or not contract.validate(document,args): raise RuntimeError("command context changed")
        before=contract.snapshot(document,args)
        if not c4d.CallCommand(contract.command_id): raise RuntimeError("command execution uncertain")
        if c4d.documents.GetActiveDocument()!=document: raise RuntimeError("command changed active document")
        after=contract.snapshot(document,args)
        if not contract.verify(document,args,before,after): raise RuntimeError("command postcondition failed")
        return contract.result(document,args,after)
    # The independent verifier runs inside execute so the receipt cannot be
    # replayed or substituted by the transport. Dispatcher still checks JSON.
    return Handler(validate,execute,lambda args,result:True)
