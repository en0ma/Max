"""Authenticated loopback transport for isolated managed scenes.

Trusted owner code issues one-use credentials; workers exchange bytes only.
The embedding pumps on the host owner thread. No automatic retries.
"""
from concurrent.futures import Future
import hmac
import queue
import secrets
import socket
import struct
import threading
from host.cinema4d import rpc_lab as rpc

class SessionBroker:
    def __init__(self,manager,*,capacity=8,timeout=15):
        manager._check()
        if type(capacity) is not int or not 1<=capacity<=8 or not 1<=timeout<=120:
            raise ValueError("invalid broker limits")
        self.manager=manager; self.capacity=capacity; self.timeout=timeout
        self.lock=threading.Lock(); self.stop=threading.Event()
        self.grants={}; self.leased=set(); self.clients=set(); self.workers=set()
        self.pending=queue.Queue(capacity)
        self.listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1",0)); self.listener.listen(capacity)
        self.listener.settimeout(.1)
        self.port=self.listener.getsockname()[1]
        self.acceptor=threading.Thread(target=self._accept,daemon=True)
        self.acceptor.start()
    def issue(self,session_id):
        """Locally provision a secret; never log it."""
        self.manager._check()
        info=self.manager.describe(session_id)
        if info["closed"] or session_id in self.manager.bound:
            raise ValueError("session unavailable")
        with self.lock:
            if self.stop.is_set() or session_id in self.leased or session_id in self.grants.values():
                raise ValueError("session already granted")
            if len(self.grants)+len(self.leased)>=self.capacity:
                raise ValueError("grant limit")
            token=secrets.token_bytes(32)
            self.grants[token]=session_id
            self.manager.bound.add(session_id)
        return {"port":self.port,"token":token.hex(),"namespace":session_id,"sequence":info["sequence"]}
    def _accept(self):
        while not self.stop.is_set():
            try: sock,_=self.listener.accept()
            except socket.timeout: continue
            except OSError: break
            with self.lock:
                if self.stop.is_set() or len(self.clients)>=self.capacity:
                    sock.close(); continue
                self.clients.add(sock)
                thread=threading.Thread(target=self._serve,args=(sock,),daemon=True)
                self.workers.add(thread)
                thread.start()
    def _serve(self,sock):
        session=None
        try:
            with sock:
                sock.settimeout(self.timeout)
                token=rpc.recv_exact(sock,32)
                with self.lock:
                    matched=next((k for k in self.grants if hmac.compare_digest(k,token)),None)
                    if matched is not None:
                        session=self.grants.pop(matched)
                        self.leased.add(session)
                sock.sendall(b"\1" if session is not None else b"\0")
                if session is None: return
                while not self.stop.is_set():
                    raw=rpc.recv_exact(sock,rpc.REQ.size)
                    future=Future()
                    self.pending.put((session,raw,future),timeout=self.timeout)
                    try: response,image,closed=future.result(timeout=self.timeout)
                    except Exception:
                        future.cancel()
                        return
                    sock.sendall(response)
                    if image is not None: sock.sendall(struct.pack("<I",len(image))+image)
                    if closed: return
        except (OSError,EOFError,ValueError,queue.Full):
            return
        finally:
            with self.lock:
                self.clients.discard(sock)
                self.workers.discard(threading.current_thread())
                if session is not None: self.leased.discard(session)
            # Keep the document bound after disconnect; trusted owner code
            # must reconcile or retire it, never automatically replay a call.
    def pump(self,limit=8):
        self.manager._check()
        if self.stop.is_set(): raise RuntimeError("broker closed")
        if type(limit) is not int or not 1<=limit<=64: raise ValueError("pump limit")
        count=0
        while count<limit:
            try: session,raw,future=self.pending.get_nowait()
            except queue.Empty: break
            count+=1
            if not future.set_running_or_notify_cancel(): continue
            try:
                scene,owner=self.manager.sessions[session]
                op=rpc.scene_validate(raw,scene.seq+1)
                response=self.manager._execute(session,raw)
                status,result=rpc.scene_response(raw,response)
                image=None
                if op==36 and status==0:
                    from host.cinema4d.preview import read_png,png_bytes_receipt
                    image=read_png(scene.preview_path)
                    if png_bytes_receipt(image,result[0],result[1])!=scene.preview:
                        raise RuntimeError("preview changed")
                future.set_result((response,image,owner.closed))
            except Exception:
                future.set_exception(RuntimeError("session request failed"))
        return count
    def close(self):
        self.manager._check()
        self.stop.set(); self.listener.close()
        with self.lock:
            self.grants.clear()
            clients=list(self.clients); workers=list(self.workers)
        for sock in clients:
            try: sock.shutdown(socket.SHUT_RDWR)
            except OSError: pass
        while True:
            try: _,_,future=self.pending.get_nowait()
            except queue.Empty: break
            future.cancel()
        self.acceptor.join(1)
        for thread in workers: thread.join(1)
    def __enter__(self): return self
    def __exit__(self,*args): self.close()
