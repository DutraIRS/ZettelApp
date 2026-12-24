import io
import json
import logging
import os
import subprocess
import sys
import threading

import pytest

from zettelapp import mcp_main, mcp_server, mcp_switch
from zettelapp.mcp_server import PROTOCOL_VERSIONS, ZettelMcpServer

REAL_WATCHER = mcp_main._exit_when_switched_off


@pytest.fixture(autouse=True)
def switched_on(monkeypatch):
    """ZettelApp is open with its MCP switch on, unless a test says otherwise. The real
    watcher would end the test process when the switch goes off, so it is replaced."""
    state = {"on": True}
    monkeypatch.setattr(mcp_server, "mcp_switched_on", lambda: state["on"])
    monkeypatch.setattr(mcp_main, "mcp_switched_on", lambda: state["on"])
    monkeypatch.setattr(mcp_main, "_exit_when_switched_off", lambda log: None)
    return state


READ_TOOLS = {
    "search_notes",
    "get_note",
    "list_tags",
    "get_subgraph",
    "suggest_links",
    "list_link_types",
}


def run(server, *messages):
    raw = b"".join(
        (m if isinstance(m, bytes) else json.dumps(m).encode()) + b"\n" for m in messages
    )
    out = io.BytesIO()
    server.serve(io.BytesIO(raw), out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def req(msg_id, method, params=None):
    message = {"jsonrpc": "2.0", "id": msg_id, "method": method}
    if params is not None:
        message["params"] = params
    return message


def call(server, name, arguments):
    (reply,) = run(server, req(1, "tools/call", {"name": name, "arguments": arguments}))
    return reply


def test_handshake(vault):
    server = ZettelMcpServer(vault, writes_enabled=lambda: False)
    (init,) = run(
        server,
        req(
            1,
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1"},
            },
        ),
    )
    result = init["result"]
    assert result["protocolVersion"] == "2025-06-18"
    assert result["capabilities"] == {"tools": {"listChanged": False}}
    assert result["serverInfo"]["name"] == "zettelapp" and result["instructions"]
    (newer,) = run(server, req(2, "initialize", {"protocolVersion": "2099-01-01"}))
    assert newer["result"]["protocolVersion"] == PROTOCOL_VERSIONS[0]
    replies = run(server, {"jsonrpc": "2.0", "method": "notifications/initialized"}, req(3, "ping"))
    assert replies == [{"jsonrpc": "2.0", "id": 3, "result": {}}]


def test_read_only_by_default(vault, sample):
    server = ZettelMcpServer(vault, allow_writes=False, writes_enabled=lambda: True)
    (listing,) = run(server, req(1, "tools/list"))
    tools = listing["result"]["tools"]
    assert {t["name"] for t in tools} == READ_TOOLS
    assert all(
        t["annotations"]["readOnlyHint"] and t["inputSchema"]["type"] == "object" for t in tools
    )
    assert call(server, "create_note", {"title": "x"})["error"]["code"] == -32602
    assert vault.count_notes() == 5


def test_writes_need_flag_and_setting(vault, sample):
    switch = {"on": True}
    server = ZettelMcpServer(
        vault,
        allow_writes=True,
        writes_enabled=lambda: switch["on"],
        review_writes=lambda: False,  # the user turned review off: changes apply at once
    )
    (listing,) = run(server, req(1, "tools/list"))
    assert {"create_note", "add_link"} <= {t["name"] for t in listing["result"]["tools"]}
    created = call(
        server,
        "create_note",
        {"title": "From MCP", "body": "See [[Forgetting curve]]", "tags": ["mcp"]},
    )
    new_id = created["result"]["structuredContent"]["id"]
    assert vault.get_note(new_id).tags == ["mcp"]
    assert vault.links_from(new_id)[0].dst == sample["b"].id
    linked = call(server, "add_link", {"src": new_id, "dst": sample["a"].id, "type": "supports"})
    assert linked["result"]["structuredContent"]["added"] is True
    bad_type = call(server, "add_link", {"src": new_id, "dst": sample["a"].id, "type": "nonsense"})
    assert bad_type["result"]["isError"] is True
    switch["on"] = False  # the user turns the option off while the server runs
    assert "error" in call(server, "create_note", {"title": "Blocked"})
    assert vault.count_notes() == 6
    # the whole session is one batch, for Activity ▸ History to undo as one
    rows = [c for c in vault.changes() if c.actor == "mcp"]
    assert len(rows) == 2 and len({c.batch for c in rows}) == 1


def test_search_and_get_note(vault, sample):
    server = ZettelMcpServer(vault)
    found = call(server, "search_notes", {"query": "memory", "limit": 3})["result"]
    ids = [r["id"] for r in found["structuredContent"]["results"]]
    assert ids and len(ids) <= 3 and sample["d"].id not in ids
    assert json.loads(found["content"][0]["text"]) == found["structuredContent"]
    tagged = call(server, "search_notes", {"query": "tag:cooking"})["result"]["structuredContent"]
    assert [r["id"] for r in tagged["results"]] == [sample["d"].id]

    note = call(server, "get_note", {"id": sample["a"].id})["result"]["structuredContent"]
    assert note["title"] == "Spaced repetition" and note["tags"] == ["learning", "memory"]
    assert (sample["c"].id, "Supported by") in {(l["id"], l["label"]) for l in note["links_in"]}
    assert sample["b"].id in {l["id"] for l in note["links_out"]}
    assert note["flashcards"][0]["front"] == "Who described the forgetting curve?"


def test_graph_tools(vault, sample):
    server = ZettelMcpServer(vault)
    tags = call(server, "list_tags", {})["result"]["structuredContent"]["tags"]
    assert {"tag": "learning", "count": 3} in tags
    vault.add_tag_relationship("science", "learning", "parent")
    result = call(server, "list_tags", {})["result"]["structuredContent"]
    assert result["relationships"] == [
        {"source": "science", "target": "learning", "type": "parent"}
    ]
    found = call(server, "search_notes", {"query": "tag:science"})["result"]["structuredContent"]
    assert {n["id"] for n in found["results"]} >= {sample["a"].id, sample["c"].id}
    sub = call(server, "get_subgraph", {"id": sample["c"].id, "depth": 2})["result"][
        "structuredContent"
    ]
    assert {n["id"] for n in sub["nodes"]} == {sample[k].id for k in "abce"}
    only = call(
        server, "get_subgraph", {"id": sample["c"].id, "depth": 3, "link_types": ["supports"]}
    )
    assert {n["id"] for n in only["result"]["structuredContent"]["nodes"]} == {
        sample["c"].id,
        sample["a"].id,
    }
    suggestions = call(server, "suggest_links", {"id": sample["b"].id, "limit": 3})["result"][
        "structuredContent"
    ]
    assert len(suggestions["suggestions"]) <= 3
    assert all(s["id"] != sample["b"].id for s in suggestions["suggestions"])
    types = call(server, "list_link_types", {})["result"]["structuredContent"]["link_types"]
    by_id = {t["id"]: t for t in types}
    assert by_id["supports"]["line_style"] == "dashed" and by_id["supports"]["arrow"] == "triangle"
    assert by_id["related"]["arrow"] == "none" and by_id["related"]["color"] == "#898781"
    assert by_id["part_of"]["transitive"] is False


def test_protocol_errors(vault):
    server = ZettelMcpServer(vault)
    replies = run(
        server,
        b"{not json",
        req(2, "resources/list"),
        req(3, "tools/call", {"name": "get_note", "arguments": {"id": "../../etc"}}),
        req(
            4, "tools/call", {"name": "get_note", "arguments": {"id": "20261027120000", "extra": 1}}
        ),
        {"jsonrpc": "2.0", "method": "unknown/notification"},
        req(5, "tools/call", {"name": "no_such_tool"}),
        [req(6, "ping"), req(7, "ping")],
        req(8, "tools/call", {"name": "search_notes", "arguments": {"query": "x", "limit": "ten"}}),
        req(9, "tools/call", {"name": "get_note", "arguments": {"id": "20000101000000"}}),
        {"jsonrpc": "1.0", "id": 10, "method": "ping"},
    )
    assert replies[0]["error"]["code"] == -32700
    assert replies[1]["error"]["code"] == -32601
    assert replies[2]["result"]["isError"] is True
    assert replies[3]["result"]["isError"] is True
    assert replies[4]["error"]["code"] == -32602  # the notification produced no reply
    assert [r["id"] for r in replies[5]] == [6, 7]
    assert replies[6]["result"]["isError"] is True
    assert "No note" in replies[7]["result"]["content"][0]["text"]
    assert replies[8]["error"]["code"] == -32600


def test_invalid_method_and_request_id_types_are_rejected(vault):
    server = ZettelMcpServer(vault)

    for method in (None, 1, [], {}):
        (reply,) = run(server, {"jsonrpc": "2.0", "id": 1, "method": method})
        assert reply["id"] is None
        assert reply["error"] == {"code": -32600, "message": "Invalid request"}

    for request_id in (True, [], {}):
        (reply,) = run(server, {"jsonrpc": "2.0", "id": request_id, "method": "ping"})
        assert reply["id"] is None
        assert reply["error"] == {"code": -32600, "message": "Invalid request"}


def test_falsey_non_object_params_and_arguments_are_rejected(vault):
    server = ZettelMcpServer(vault)

    for params in ([], "", 0, False):
        (reply,) = run(server, req(1, "ping", params))
        assert reply["error"] == {"code": -32602, "message": "params must be an object"}

    for arguments in ([], "", 0, False):
        (reply,) = run(server, req(1, "tools/call", {"name": "list_tags", "arguments": arguments}))
        assert reply["error"] == {"code": -32602, "message": "arguments must be an object"}


def test_declared_required_tool_arguments_are_enforced(vault):
    server = ZettelMcpServer(vault)

    reply = call(server, "search_notes", {})

    assert reply["result"]["isError"] is True
    assert reply["result"]["content"][0]["text"] == "Missing required argument(s): query"


def test_empty_json_rpc_batch_is_an_invalid_request(vault):
    server = ZettelMcpServer(vault)

    (reply,) = run(server, [])

    assert reply["error"] == {"code": -32600, "message": "Invalid request"}


def test_non_json_numeric_constants_are_parse_errors(vault):
    server = ZettelMcpServer(vault)

    for constant in (b"NaN", b"Infinity", b"-Infinity"):
        reply = server.handle_raw(b'{"jsonrpc":"2.0","id":' + constant + b',"method":"ping"}')
        assert reply["error"] == {"code": -32700, "message": "Parse error"}


def test_oversized_message_is_skipped(vault, monkeypatch):
    monkeypatch.setattr(mcp_server, "MAX_MESSAGE_BYTES", 100)
    server = ZettelMcpServer(vault)
    big = b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":"' + b"a" * 500 + b'"}}'
    replies = run(server, big, req(2, "ping"))
    assert replies[0]["error"]["code"] == -32600
    assert replies[1] == {"jsonrpc": "2.0", "id": 2, "result": {}}


class _Std:
    def __init__(self, data: bytes = b""):
        self.buffer = io.BytesIO(data)


def _run_main(monkeypatch, args, setting, messages):
    stdin = _Std(b"".join(json.dumps(m).encode() + b"\n" for m in messages))
    stdout = _Std()
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(mcp_main, "_settings_allow_writes", lambda: setting)
    monkeypatch.setattr(mcp_server, "_settings_allow_writes", lambda: setting)
    code = mcp_main.main(args)
    return code, [json.loads(line) for line in stdout.buffer.getvalue().splitlines()]


def test_main_entry_point(vault, sample, monkeypatch, tmp_path):
    listing = [req(1, "tools/list")]
    code, replies = _run_main(monkeypatch, ["--vault", str(vault.folder)], True, listing)
    assert code == 0 and {t["name"] for t in replies[0]["result"]["tools"]} == READ_TOOLS
    code, replies = _run_main(
        monkeypatch, ["--vault", str(vault.folder), "--allow-writes"], False, listing
    )
    assert {t["name"] for t in replies[0]["result"]["tools"]} == READ_TOOLS  # option off in the app
    code, replies = _run_main(
        monkeypatch, ["--vault", str(vault.folder), "--allow-writes"], True, listing
    )
    assert "create_note" in {t["name"] for t in replies[0]["result"]["tools"]}
    code, _ = _run_main(monkeypatch, ["--vault", str(tmp_path / "missing")], False, listing)
    assert code == 2


def test_tools_refuse_while_the_switch_is_off(vault, sample, switched_on):
    server = ZettelMcpServer(vault)
    switched_on["on"] = False
    (listing,) = run(server, req(1, "tools/list"))
    assert {t["name"] for t in listing["result"]["tools"]} == READ_TOOLS  # still listed
    reply = call(server, "search_notes", {"query": "memory"})
    assert reply["result"]["isError"] is True
    assert "MCP switch is off" in reply["result"]["content"][0]["text"]
    switched_on["on"] = True
    assert call(server, "search_notes", {"query": "memory"})["result"]["isError"] is False


def test_server_refuses_to_start_while_the_switch_is_off(vault, monkeypatch, switched_on):
    switched_on["on"] = False
    code, replies = _run_main(monkeypatch, ["--vault", str(vault.folder)], False, [req(1, "ping")])
    assert code == 1 and replies == []


def test_server_process_ends_once_switched_off(monkeypatch, switched_on):
    exited = threading.Event()
    monkeypatch.setattr(mcp_main.os, "_exit", lambda code: exited.set())
    monkeypatch.setattr(mcp_main, "SWITCH_POLL_SECONDS", 0.01)
    watcher = REAL_WATCHER(logging.getLogger("test"))
    assert not exited.wait(0.1)  # keeps serving while the switch is on
    switched_on["on"] = False
    watcher.join(5)
    assert exited.is_set()


@pytest.fixture
def private_switch(monkeypatch, tmp_path):
    """A switch nobody else uses, so a ZettelApp running on this machine can't interfere."""
    monkeypatch.setattr(mcp_switch, "EVENT_NAME", rf"Local\ZettelApp.Test.{os.getpid()}")
    monkeypatch.setattr(mcp_switch, "_lock_file", lambda: tmp_path / "run" / "mcp-switch.lock")
    return mcp_switch


SWITCH_SCRIPT = (
    "import pathlib, sys, time; from zettelapp import mcp_switch as s; "
    "s.EVENT_NAME = sys.argv[1]; s._lock_file = lambda: pathlib.Path(sys.argv[2]); "
)


def _seen_elsewhere(private_switch) -> bool:
    """What a separate process (the MCP server) sees."""
    out = subprocess.run(
        [
            sys.executable,
            "-c",
            SWITCH_SCRIPT + "print(s.mcp_switched_on())",
            private_switch.EVENT_NAME,
            str(private_switch._lock_file()),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip() == "True"


def test_the_switch_is_seen_by_other_processes_only_while_on(private_switch):
    switch = private_switch.McpSwitch()
    assert not private_switch.mcp_switched_on() and not _seen_elsewhere(private_switch)
    switch.on()
    try:
        assert switch.is_on and private_switch.mcp_switched_on()
        assert _seen_elsewhere(private_switch)  # the MCP server is a separate process
        switch.on()  # switching on twice changes nothing
        assert private_switch.mcp_switched_on()
    finally:
        switch.off()
    assert not switch.is_on and not private_switch.mcp_switched_on()
    assert not _seen_elsewhere(private_switch)


@pytest.mark.skipif(sys.platform == "win32", reason="Windows destroys the named event itself")
def test_a_killed_app_leaves_the_switch_off(private_switch):
    """The kernel drops the lock with the process, even after kill -9: never a stale "on"."""
    import signal

    app = subprocess.Popen(
        [
            sys.executable,
            "-c",
            SWITCH_SCRIPT + "s.McpSwitch().on(); print('on', flush=True); time.sleep(60)",
            private_switch.EVENT_NAME,
            str(private_switch._lock_file()),
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert app.stdout.readline().strip() == "on"
        assert private_switch.mcp_switched_on()
        app.send_signal(signal.SIGKILL)
        app.wait(10)
    finally:
        app.kill()
        app.stdout.close()
    assert private_switch._lock_file().exists()  # left behind, but nobody holds it
    assert not private_switch.mcp_switched_on()
    switch = private_switch.McpSwitch()
    switch.on()  # and the next start can switch on again
    assert private_switch.mcp_switched_on()
    switch.off()


@pytest.mark.skipif(sys.platform == "win32", reason="the Linux lock file")
def test_the_switch_lock_is_private_and_not_inherited(private_switch):
    switch = private_switch.McpSwitch()
    old_umask = os.umask(0)  # whatever the umask, the lock is the user's alone
    try:
        switch.on()
    finally:
        os.umask(old_umask)
    try:
        lock = private_switch._lock_file()
        assert lock.stat().st_mode & 0o777 == 0o600
        assert lock.parent.stat().st_mode & 0o777 == 0o700
        # Programs ZettelApp starts (a browser, a file manager) must not keep it switched on.
        assert not os.get_inheritable(switch._lock_fd)
    finally:
        switch.off()


@pytest.mark.skipif(sys.platform == "win32", reason="the Linux lock file")
def test_the_switch_fails_closed(private_switch):
    lock = private_switch._lock_file()
    assert not private_switch.mcp_switched_on()  # no lock file yet
    lock.mkdir(parents=True)  # something that can't be locked
    assert not private_switch.mcp_switched_on()
    with pytest.raises(OSError):
        private_switch.McpSwitch().on()


def test_review_holds_changes_until_the_user_decides(vault, sample):
    review = {"on": True}
    server = ZettelMcpServer(
        vault, allow_writes=True, writes_enabled=lambda: True, review_writes=lambda: review["on"]
    )
    before = vault.count_notes()
    proposed = call(server, "create_note", {"title": "Proposal", "body": "text", "tags": ["AI"]})
    data = proposed["result"]["structuredContent"]
    assert data["status"] == "pending_review" and data["tags"] == ["ai"]
    new_id = data["id"]
    assert vault.count_notes() == before and vault.get_note(new_id) is None  # nothing changed

    # the agent can read what it proposed, and link to it
    read = call(server, "get_note", {"id": new_id})["result"]["structuredContent"]
    assert read["status"] == "pending_review" and read["body"] == "text"
    link = call(server, "add_link", {"src": new_id, "dst": sample["a"].id, "type": "supports"})
    assert link["result"]["structuredContent"]["status"] == "pending_review"
    assert vault.new_note_id() != new_id  # the id stays reserved

    # approving the link approves the note it needs first
    link_change = link["result"]["structuredContent"]["change"]
    assert set(vault.approve_change(link_change)) == {data["change"], link_change}
    assert vault.get_note(new_id).title == "Proposal"
    assert vault.links_from(new_id)[0].dst == sample["a"].id
    created = [c for c in vault.changes(new_id) if c.status == "applied"]
    assert {c.actor for c in created} == {"mcp"}  # journaled as the agent's, approved

    # a rejection reaches the agent with its reason; the links that needed the note go too
    second = call(server, "create_note", {"title": "Another"})["result"]["structuredContent"]
    dangling = call(server, "add_link", {"src": second["id"], "dst": sample["a"].id})
    rejected = vault.reject_change(second["change"], "Too vague.")
    assert dangling["result"]["structuredContent"]["change"] in rejected
    mine = call(server, "list_my_changes", {})["result"]["structuredContent"]["changes"]
    assert mine[0]["status"] == "rejected"
    assert {"Too vague.", "The note it links was rejected."} <= {c.get("reason") for c in mine}

    # with review off, a link to a note still waiting is refused, not silently made
    third = call(server, "create_note", {"title": "Waiting"})["result"]["structuredContent"]
    review["on"] = False
    refused = call(server, "add_link", {"src": third["id"], "dst": sample["a"].id})
    assert refused["result"]["isError"] is True


def test_review_is_the_default_and_fails_safe(vault, monkeypatch):
    from zettelapp import settings

    server = ZettelMcpServer(vault, allow_writes=True, writes_enabled=lambda: True)
    assert server.reviewing()  # on unless the user turns it off
    monkeypatch.setattr(settings, "get", lambda *a, **k: 1 / 0)
    assert server.reviewing()  # unreadable settings hold changes rather than apply them


# --- input no client should send, but that must not stop the server --------------------


def test_deeply_nested_json_is_a_parse_error_and_the_server_goes_on(vault):
    server = ZettelMcpServer(vault)
    deep = b"[" * 200_000 + b"]" * 200_000
    first, second = run(server, deep, req(2, "ping"))
    assert first["error"]["code"] == mcp_server.PARSE_ERROR
    assert second["result"] == {}


@pytest.mark.parametrize(
    "message",
    [
        req("\ud800", "ping"),
        req(1, "no/\udc00"),
        req(1, "tools/call", {"name": "\ud800", "arguments": {}}),
        req(1, "tools/call", {"name": "search_notes", "arguments": {"\ud800": 1}}),
    ],
    ids=["id", "method", "tool-name", "argument-name"],
)
def test_an_echoed_half_character_does_not_stop_the_server(vault, message):
    server = ZettelMcpServer(vault)
    first, second = run(server, message, req(2, "ping"))
    assert first["id"] == message["id"]
    assert second["result"] == {}


@pytest.mark.parametrize(
    "name, arguments",
    [
        ("search_notes", {"query": "\ud800"}),
        ("create_note", {"title": "A \ud83d"}),
        ("create_note", {"title": "A", "body": "text \udc00"}),
        ("create_note", {"title": "A", "tags": ["\ud800"]}),
    ],
)
@pytest.mark.parametrize("review", [False, True])
def test_half_a_character_in_an_argument_is_refused_by_name(vault, name, arguments, review):
    server = ZettelMcpServer(
        vault, allow_writes=True, writes_enabled=lambda: True, review_writes=lambda: review
    )
    result = call(server, name, arguments)["result"]
    assert result["isError"]
    key = list(arguments)[-1]
    assert f"'{key}'" in result["content"][0]["text"]
    assert vault.all_notes() == []
    assert vault.changes() == []


@pytest.mark.parametrize("limit", [b"1e999", b"-1e999", b"1e308", b"1" + b"0" * 30, b"-5"])
def test_a_limit_out_of_all_range_is_clamped(vault, limit):
    vault.create_note(title="Alpha")
    server = ZettelMcpServer(vault)
    line = (
        b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":'
        b'{"name":"search_notes","arguments":{"query":"Alpha","limit":' + limit + b"}}}"
    )
    (reply,) = run(server, line)
    assert [r["title"] for r in reply["result"]["structuredContent"]["results"]] == ["Alpha"]


def test_an_endless_number_is_not_an_id(vault):
    server = ZettelMcpServer(vault)
    (reply,) = run(server, b'{"jsonrpc":"2.0","id":1e999,"method":"ping"}')
    assert reply == {
        "jsonrpc": "2.0",
        "id": None,
        "error": {"code": mcp_server.INVALID_REQUEST, "message": "Invalid request"},
    }
