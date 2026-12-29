"""An in-memory PDS space host for the notebook's lore calls.

applyWrites is atomic and refuses a create over an existing record and an
update of a missing one, as zds and the reference PDS do.
"""

import json
from typing import Any

import httpx

DID = "did:plc:phitest000000000000000000"
PDS = "https://pds.test"


class FakeSpaceHost:
    def __init__(self):
        self.spaces: dict[str, dict] = {}
        self.records: dict[tuple[str, str, str], dict] = {}
        self.members: dict[str, list] = {}
        self.down = False
        self.calls: list[str] = []

    async def session(self):
        return PDS, DID, "token"

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def _error(self, status: int, code: str) -> httpx.Response:
        return httpx.Response(status, json={"error": code, "message": code})

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError("down")
        nsid = request.url.path.removeprefix("/xrpc/")
        self.calls.append(nsid)
        params: dict[str, Any] = (
            dict(request.url.params)
            if request.method == "GET"
            else json.loads(request.content)
        )
        space = params.get("space")
        if nsid == "com.atproto.space.createSpace":
            uri = f"at:space/{DID}/{params['spaceType']}/{params['skey']}"
            if uri in self.spaces:
                return self._error(400, "SpaceAlreadyExists")
            self.spaces[uri] = params
            return httpx.Response(200, json={"space": uri})
        if space not in self.spaces:
            return self._error(400, "SpaceNotFound")
        if nsid == "com.atproto.memberspace.putMembers":
            self.members[space] = params["members"]
            return httpx.Response(200, json={})
        if nsid == "com.atproto.space.getRecord":
            value = self.records.get((space, params["collection"], params["rkey"]))
            if value is None:
                return self._error(400, "RecordNotFound")
            return httpx.Response(200, json={"uri": "x", "value": value})
        if nsid == "com.atproto.space.listRecords":
            rows = sorted(
                (rkey, value)
                for (s, c, rkey), value in self.records.items()
                if s == space and c == params["collection"]
            )
            start = int(params.get("cursor", 0))
            limit = int(params.get("limit", 50))
            page = rows[start : start + limit]
            out = {
                "records": [
                    {"collection": params["collection"], "rkey": rkey, "cid": "c"}
                    | (
                        {}
                        if params.get("excludeValues") == "true"
                        else {"value": value}
                    )
                    for rkey, value in page
                ]
            }
            if start + limit < len(rows):
                out["cursor"] = str(start + limit)
            return httpx.Response(200, json=out)
        if nsid == "com.atproto.space.applyWrites":
            staged = dict(self.records)
            for write in params["writes"]:
                key = (space, write["collection"], write["rkey"])
                kind = write["$type"].rsplit("#", 1)[1]
                if kind == "create" and key in staged:
                    return self._error(400, "RecordAlreadyExists")
                if kind == "update" and key not in staged:
                    return self._error(400, "RecordNotFound")
                if kind == "delete":
                    staged.pop(key, None)
                else:
                    staged[key] = write["value"]
            self.records = staged
            return httpx.Response(200, json={"results": []})
        return self._error(400, "MethodNotImplemented")
