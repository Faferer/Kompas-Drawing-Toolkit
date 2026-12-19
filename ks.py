# -*- coding: utf-8 -*-
"""Компактный клиент KompasMCP с автоподстановкой operation_id и ревизии."""
import json, os, sys, uuid
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
sys.path.insert(0, os.path.join(_HERE, "tools", "mcp"))
from mcp_client import Mcp
try:
    from mcp_version_check import warn_if_outdated
except Exception:  # noqa: BLE001
    warn_if_outdated = None

OUT = _HERE


class KS:
    def __init__(self):
        self.m = Mcp()
        info = self.m.init() or {}
        self.server_info = info.get("serverInfo", {}) if isinstance(info, dict) else {}
        self.mcp_version = None
        if warn_if_outdated is not None:
            try:
                self.mcp_version = warn_if_outdated(self.server_info.get("version"))
            except Exception:  # noqa: BLE001
                self.mcp_version = {"status": "unknown"}
        self.app = None
        self.doc = None
        self.rev = None

    def call(self, name, args=None, timeout=400, mut=True):
        a = dict(args or {})
        if mut:
            a.setdefault("operation_id", str(uuid.uuid4()))
        r = self.m.call(name, a, timeout=timeout)
        t = r.get("content", [{}])[0].get("text", "")
        body = t.split("\n", 1)[1] if t.startswith("kompas_") and "\n" in t else t
        try:
            j = json.loads(body)
        except Exception:
            raise RuntimeError("non-json: " + t[:400])
        if j.get("status") != "succeeded":
            raise RuntimeError(json.dumps(j.get("error"), ensure_ascii=False)[:700])
        if j.get("document_id"):
            self.doc = j["document_id"]
        if j.get("revision_after") is not None:
            self.rev = j["revision_after"]
        return j.get("result")

    def connect(self):
        try:
            r = self.call("kompas_connect", {"mode": "attach", "make_visible": True},
                          timeout=180)
        except RuntimeError:
            r = self.call("kompas_connect", {"mode": "launch", "make_visible": True},
                          timeout=600)
        self.app = r["application_id"]
        return r

    def op(self, name, args=None, timeout=400):
        a = dict(args or {})
        a["document_id"] = self.doc
        a["expected_revision"] = self.rev
        r = self.call(name, a, timeout=timeout)
        self.refresh()
        return r

    def refresh(self):
        r = self.call("kompas_get_context", {"document_id": self.doc, "detail": "minimal"},
                      mut=False)
        self.rev = r.get("revision", self.rev)
        return r

    def close(self):
        self.m.close()
