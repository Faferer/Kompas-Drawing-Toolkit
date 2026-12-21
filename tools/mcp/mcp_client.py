# -*- coding: utf-8 -*-
"""Минимальный MCP-клиент по stdio (JSON-RPC построчно)."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path

_CODE_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = Path(_CODE_DIR).resolve().parents[1]
HERE = os.environ.get("KOMPAS_MCP_DIR") or _CODE_DIR
EXE = os.path.join(HERE, "KompasMcp.Host.exe")
CFG = os.environ.get("KOMPAS_MCP_CONFIG") or os.path.join(HERE, "kompas-mcp.json")


def _client_version() -> str:
    try:
        return (_ROOT_DIR / "VERSION").read_text(encoding="utf-8").strip() or "0.2"
    except OSError:
        return "0.2"


class Mcp:
    def __init__(self, exe=EXE, cfg=CFG):
        exe_path = os.path.abspath(exe)
        cfg_path = os.path.abspath(cfg)
        if not os.path.isfile(exe_path):
            raise FileNotFoundError(f"Не найден KompasMcp.Host.exe: {exe_path}")
        if not os.path.isfile(cfg_path):
            raise FileNotFoundError(f"Не найден файл конфигурации KompasMCP: {cfg_path}")
        work_dir = os.path.dirname(exe_path)
        os.makedirs(os.path.join(work_dir, "run"), exist_ok=True)
        self.p = subprocess.Popen(
            [exe_path, "--config", cfg_path],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, bufsize=0,
            cwd=work_dir)
        self.q = queue.Queue()
        self.n = 0
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._err, daemon=True).start()

    def __enter__(self) -> "Mcp":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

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

    def init(self, timeout=200):
        r = self.request("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "kompas-drawing-toolkit", "version": _client_version()},
        }, timeout=timeout)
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
            if self.p.stdin and not self.p.stdin.closed:
                self.p.stdin.close()
        except Exception:
            pass
        try:
            if self.p.poll() is None:
                try:
                    self.p.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    self.p.terminate()
                    try:
                        self.p.wait(timeout=3.0)
                    except subprocess.TimeoutExpired:
                        self.p.kill()
        except Exception:
            pass
