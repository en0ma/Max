"""Owner-thread job lifecycle control plane, separate from creative MCP tools.

A trusted embedding binds an authenticated principal, permissions and source
editor. This module does not authenticate a network connection itself.
No caller-selected paths, principal, permissions, or native objects.
"""
from host.cinema4d.agent_jobs import encoded

class JobControl:
    def __init__(self,service,editor):
        service.check();editor.check()
        self.service=service;self.editor=editor
    def _check(self):
        self.service.check();self.editor.check()
    def create(self,stages):
        self._check()
        return self.status(self.service.create(self.editor,stages))
    def status(self,job_id):
        self._check();data=self.service.load(job_id)
        return {"job_id":job_id,"cursor":data["cursor"],"total_stages":len(data["stages"]),
                "status":data["status"],"result_count":len(data["results"])}
    def _cursor(self,job_id,expected_cursor):
        data=self.status(job_id)
        if type(expected_cursor) is not int or expected_cursor!=data["cursor"]:
            return {**data,"outcome":"cursor_conflict"}
        return None
    def advance(self,job_id,expected_cursor):
        conflict=self._cursor(job_id,expected_cursor)
        if conflict is not None:return conflict
        self.service.advance(job_id)
        return {**self.status(job_id),"outcome":"advanced"}
    def recover(self,job_id,expected_cursor):
        conflict=self._cursor(job_id,expected_cursor)
        if conflict is not None:return conflict
        self.service.recover(job_id)
        return {**self.status(job_id),"outcome":"recovered"}
    def cancel(self,job_id,expected_cursor):
        conflict=self._cursor(job_id,expected_cursor)
        if conflict is not None:return conflict
        self.service.cancel(job_id)
        return {**self.status(job_id),"outcome":"canceled"}
    def preview(self,job_id,result_id,frame):
        self._check()
        from host.cinema4d.job_artifacts import published_preview
        return published_preview(self.service,job_id,result_id,frame)
    def result(self,job_id,result_id):
        self._check();data=self.service.load(job_id)
        if type(result_id) is not str or result_id not in data["results"]:
            raise ValueError("unknown published job result")
        result={"job_id":job_id,"result_id":result_id,"value":data["results"][result_id]}
        if len(encoded(result))>2*1024*1024:raise ValueError("job result response limit")
        return result

def register(server,control):
    """Register separately from the four creative tools on a trusted server."""
    @server.tool()
    async def create_job(stages:list[list[dict]])->dict:
        return control.create(stages)
    @server.tool()
    async def job_status(job_id:str)->dict:
        return control.status(job_id)
    @server.tool()
    async def advance_job(job_id:str,expected_cursor:int)->dict:
        return control.advance(job_id,expected_cursor)
    @server.tool()
    async def recover_job(job_id:str,expected_cursor:int)->dict:
        return control.recover(job_id,expected_cursor)
    @server.tool()
    async def cancel_job(job_id:str,expected_cursor:int)->dict:
        return control.cancel(job_id,expected_cursor)
    @server.tool()
    async def job_result(job_id:str,result_id:str)->dict:
        return control.result(job_id,result_id)
    @server.tool()
    async def job_preview(job_id:str,result_id:str,frame:int)->dict:
        return control.preview(job_id,result_id,frame)
