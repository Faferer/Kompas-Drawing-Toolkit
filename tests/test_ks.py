# -*- coding: utf-8 -*-
import json
import unittest
from unittest import mock

import ks


def _mcp_reply(payload: dict) -> dict:
    return {"content": [{"text": "kompas_test\n" + json.dumps(payload, ensure_ascii=False)}]}


class KsTests(unittest.TestCase):
    def _make_client(self, side_effect):
        fake_mcp = mock.Mock()
        fake_mcp.init.return_value = {"serverInfo": {"version": "0.22.0"}}
        fake_mcp.call.side_effect = side_effect
        with mock.patch.object(ks, "Mcp", return_value=fake_mcp), \
             mock.patch.object(ks, "warn_if_outdated", return_value={"status": "up_to_date"}):
            return ks.KS(), fake_mcp

    def test_connect_launches_when_disconnected(self):
        client, mcp = self._make_client([
            _mcp_reply({
                "status": "failed",
                "error": {"code": "APPLICATION_DISCONNECTED", "details": {"reason": "kompas_process_not_running"}},
            }),
            _mcp_reply({"status": "succeeded", "result": {"application_id": "app-1"}}),
        ])
        with client as k:
            res = k.connect()
        self.assertEqual(res["application_id"], "app-1")
        self.assertEqual(mcp.call.call_count, 2)
        self.assertEqual(mcp.call.call_args_list[0][0][1]["mode"], "attach")
        self.assertEqual(mcp.call.call_args_list[1][0][1]["mode"], "launch")
        mcp.close.assert_called_once()

    def test_connect_does_not_launch_on_ambiguous_application(self):
        client, mcp = self._make_client([
            _mcp_reply({
                "status": "failed",
                "error": {"code": "AMBIGUOUS_APPLICATION", "message": "two instances"},
            }),
        ])
        with self.assertRaises(ks.KompasMcpError) as ctx:
            client.connect()
        self.assertEqual(ctx.exception.code, "AMBIGUOUS_APPLICATION")
        self.assertEqual(mcp.call.call_count, 1)

    def test_op_and_refresh_require_document(self):
        client, _ = self._make_client([])
        with self.assertRaises(RuntimeError):
            client.refresh()
        with self.assertRaises(RuntimeError):
            client.op("kompas_save_document", {"target_path": "a.cdw"})

    def test_call_tracks_doc_and_revision(self):
        client, _ = self._make_client([
            _mcp_reply({
                "status": "succeeded",
                "document_id": "abc123",
                "revision_after": 7,
                "result": {"ok": True},
            }),
        ])
        out = client.call("kompas_create_document", {"kind": "drawing"})
        self.assertEqual(out, {"ok": True})
        self.assertEqual(client.doc, "abc123")
        self.assertEqual(client.rev, 7)


if __name__ == "__main__":
    unittest.main()
