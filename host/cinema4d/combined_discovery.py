"""One managed native document, one sequence and one canonical dispatch table."""
class CombinedDiscovery:
    def __init__(self,*sessions):
        if not sessions:raise ValueError("no native discovery providers")
        self.worker=sessions[0].worker
        self.namespace=self.worker.namespace
        self.scene=self
        self.providers={}
        self.rows={}
        self.sessions=sessions
        for session in sessions:
            if session.worker is not self.worker or session.namespace!=self.namespace:
                raise ValueError("different native document owners")
            for ident,row in session.rows.items():
                if ident in self.rows:raise ValueError("ambiguous native signature")
                self.rows[ident]=row
                self.providers[ident]=session
    @property
    def seq(self):return self.worker.sequence
    @property
    def discovery_writes_uncheckpointed(self):
        return any(getattr(s,"discovery_writes_uncheckpointed",False) for s in self.sessions)
    def reserve(self,count):
        for session in self.sessions:session.reserve(count)
    def prepare(self,ident,args):
        if ident not in self.providers:raise ValueError("unknown native signature")
        return self.providers[ident].prepare(ident,args)
    def invoke(self,ident,args):
        self.reserve(1)
        self.prepare(ident,args)
        return self.providers[ident].invoke(ident,args)
