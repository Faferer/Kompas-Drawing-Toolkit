# -*- coding: utf-8 -*-
"""Компактный клиент KompasMCP с автоподстановкой operation_id и ревизии."""
from __future__ import annotations

import json
import os
import sys
import uuid

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
_MCP_DIR = os.path.join(_HERE, "tools", "mcp")
if _MCP_DIR not in sys.path:
    sys.path.insert(0, _MCP_DIR)

from mcp_client import Mcp  # noqa: E402

try:
    from mcp_version_check import warn_if_outdated
except Exception:  # noqa: BLE001
    warn_if_outdated = None

OUT = _HERE


class KompasMcpError(RuntimeError):
    """Ошибка вызова инструмента KompasMCP с разобранным кодом и телом."""

    def __init__(self, error: object):
        self.data = error if isinstance(error, dict) else {"message": str(error)}
        self.code = self.data.get("code")
        super().__init__(json.dumps(error, ensure_ascii=False)[:700])


def _is_disconnected_error(exc: KompasMcpError) -> bool:
    code = str(exc.code or "").upper()
    if code == "APPLICATION_DISCONNECTED":
        return True
    details = exc.data.get("details") if isinstance(exc.data.get("details"), dict) else {}
    reason = str(details.get("reason") or "").lower()
    return reason == "kompas_process_not_running"


class KS:
    def __init__(self, check_version: bool = True):
        self.m = Mcp()
        info = self.m.init() or {}
        self.server_info = info.get("serverInfo", {}) if isinstance(info, dict) else {}
        self.mcp_version = None
        if check_version and warn_if_outdated is not None:
            try:
                self.mcp_version = warn_if_outdated(self.server_info.get("version"))
            except Exception:  # noqa: BLE001
                self.mcp_version = {"status": "unknown"}
        self.app = None
        self.doc = None
        self.rev = None

    def __enter__(self) -> "KS":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def call(self, name, args=None, timeout=400, mut=True):
        a = dict(args or {})
        if mut:
            a.setdefault("operation_id", str(uuid.uuid4()))
        r = self.m.call(name, a, timeout=timeout)
        content = r.get("content") if isinstance(r, dict) else None
        t = content[0].get("text", "") if content and isinstance(content[0], dict) else ""
        body = t.split("\n", 1)[1] if t.startswith("kompas_") and "\n" in t else t
        try:
            j = json.loads(body)
        except Exception as exc:
            raise RuntimeError("non-json: " + t[:400]) from exc
        if j.get("status") != "succeeded":
            raise KompasMcpError(j.get("error"))
        if j.get("document_id"):
            self.doc = j["document_id"]
        if j.get("revision_after") is not None:
            self.rev = j["revision_after"]
        return j.get("result")

    def connect(self):
        try:
            r = self.call("kompas_connect", {"mode": "attach", "make_visible": True},
                          timeout=180)
        except KompasMcpError as exc:
            # Запускаем новый экземпляр только если КОМПАС не запущен; при AMBIGUOUS_APPLICATION
            # или ошибке конфигурации не плодим дубликат окна.
            if not _is_disconnected_error(exc):
                raise
            r = self.call("kompas_connect", {"mode": "launch", "make_visible": True},
                          timeout=600)
        self.app = r["application_id"]
        return r

    def op(self, name, args=None, timeout=400):
        if not self.doc:
            raise RuntimeError("Нет открытого документа: сначала создайте или откройте документ")
        a = dict(args or {})
        a["document_id"] = self.doc
        a["expected_revision"] = self.rev
        r = self.call(name, a, timeout=timeout)
        self.refresh()
        return r

    def refresh(self):
        if not self.doc:
            raise RuntimeError("Нет открытого документа для refresh()")
        r = self.call("kompas_get_context", {"document_id": self.doc, "detail": "minimal"},
                      mut=False)
        self.rev = r.get("revision", self.rev)
        return r

    def close(self):
        self.m.close()
