"""Local HTTP over Windows named pipe; bounded overlapped I/O."""
import io
import json
import os
import http.client
import threading
import win32file
import win32event
import win32pipe
import pywintypes

class PipeReader(io.RawIOBase):
    def __init__(self, handle):
        super().__init__()
        self.handle = handle

    def readable(self): return True

    def readinto(self, b):
        ov = pywintypes.OVERLAPPED()
        ov.hEvent = win32event.CreateEvent(None, True, False, None)
        try:
            try:
                _, data = win32file.ReadFile(self.handle, len(b), ov)
                if win32event.WaitForSingleObject(ov.hEvent, 10000) != 0:
                    win32file.CancelIoEx(self.handle, ov)
                    raise TimeoutError('Clash 响应超时')
                n = win32file.GetOverlappedResult(self.handle, ov, True)
                b[:n] = data[:n]
                return n
            except pywintypes.error as exc:
                if exc.winerror in (109, 232): return 0
                raise
        finally:
            ov.hEvent.Close()

class ClashAPI:
    def __init__(self, pipe_name=None):
        self.lock = threading.RLock()
        self.pipe_name=pipe_name

    def request(self, method, route, data=None):
        with self.lock:
            from safety import pick_pipe
            names = [self.pipe_name or pick_pipe(os.listdir('\\\\.\\pipe\\'))]
            if len(names) != 1:
                raise RuntimeError('未找到唯一的 Clash 控制通道，请先启动 Clash Verge。')
            name = '\\\\.\\pipe\\' + names[0]
            win32pipe.WaitNamedPipe(name, 3000)
            h = win32file.CreateFile(name, win32file.GENERIC_READ | win32file.GENERIC_WRITE, 0, None, win32file.OPEN_EXISTING, win32file.FILE_FLAG_OVERLAPPED, None)
            stream = None
            try:
                if not self.pipe_name:
                    import psutil
                    pid=win32pipe.GetNamedPipeServerProcessId(h)
                    if psutil.Process(pid).name().lower() not in ('verge-mihomo.exe','verge-mihomo-alpha.exe','mihomo.exe'):
                        raise RuntimeError('无法确认控制通道所属的内核，已停止操作。')
                body = json.dumps(data, ensure_ascii=False).encode('utf-8') if data is not None else b''
                request = (f'{method} {route} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n').encode() + body
                ov = pywintypes.OVERLAPPED(); ov.hEvent = win32event.CreateEvent(None, True, False, None)
                try:
                    win32file.WriteFile(h, request, ov)
                    if win32event.WaitForSingleObject(ov.hEvent, 10000) != 0:
                        win32file.CancelIoEx(h, ov)
                        raise TimeoutError('Clash 请求超时')
                    win32file.GetOverlappedResult(h, ov, True)
                finally: ov.hEvent.Close()
                stream = io.BufferedReader(PipeReader(h))
                class Socket:
                    def makefile(self, *args, **kwargs): return stream
                response = http.client.HTTPResponse(Socket()); response.begin()
                raw = response.read()
                if response.status >= 300:
                    # Config parse errors can contain private node data: don't echo body.
                    raise RuntimeError(f'Clash 拒绝操作（HTTP {response.status}），配置未确认生效。')
                return json.loads(raw) if raw else None
            finally:
                if stream: stream.close()
                h.Close()
