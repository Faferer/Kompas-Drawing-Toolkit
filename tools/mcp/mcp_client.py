# -*- coding: utf-8 -*-
"""Минимальный MCP-клиент по stdio (JSON-RPC построчно)."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time

_CODE_DIR = os.path.dirname(os.path.abspath(__file__))
HERE = os.environ.get("KOMPAS_MCP_DIR") or _CODE_DIR
EXE = os.path.join(HERE, "KompasMcp.Host.exe")
CFG = os.environ.get("KOMPAS_MCP_CONFIG") or os.path.join(HERE, "kompas-mcp.json")


class Mcp:
    def __init__(self, exe=EXE, cfg=CFG):
        os.makedirs(os.path.join(HERE, "run"), exist_ok=True)
        self.p = subprocess.Popen(
            [exe, "--config", cfg],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0,
            cwd=HERE)
        self.q = queue.Queue()
        self.n = 0
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._err, daemon=True).start()

    def _reader(self):
        for line in self.p.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                self.q.put(json.loads(line))
            except Exception:
                pass

    def _err(self):
        for line in self.p.stderr:
            try:
                print("[stderr]", line.decode("utf-8", "replace").strip()[:300])
            except Exception:
                pass

    def send(self, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
        self.p.stdin.write(data)
        self.p.stdin.flush()

    def request(self, method, params=None, timeout=200):
        self.n += 1
        rid = self.n
        self.send({"jsonrpc": "2.0", "id": rid, "method": method,
                   "params": params or {}})
        end = time.time() + timeout
        while time.time() < end:
            try:
                msg = self.q.get(timeout=1.0)
            except queue.Empty:
                if self.p.poll() is not None:
                    raise RuntimeError(f"процесс завершился, код {self.p.returncode}")
                continue
            if msg.get("id") == rid:
                if "error" in msg:
                    raise RuntimeError(json.dumps(msg["error"], ensure_ascii=False)[:600])
                return msg.get("result")
        raise TimeoutError(method)

    def notify(self, method, params=None):
        self.send({"jsonrpc": "2.0", "method": method, "params": params or {}})

    def init(self):
        r = self.request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "kompas-drawing-toolkit", "version": "0.1"},
        })
        self.notify("notifications/initialized")
        return r

    def tools(self):
        return self.request("tools/list").get("tools", [])

    def call(self, name, args=None, timeout=200):
        return self.request("tools/call",
                            {"name": name, "arguments": args or {}},
                            timeout=timeout)

    def close(self):
        try:
            self.p.terminate()
        except Exception:
            pass
