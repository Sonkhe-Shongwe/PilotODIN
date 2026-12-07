"""Pure NI-A mode parsing and launcher readiness tests; no sockets or subprocesses."""
import io
import json
import pytest
from backend import network_policy as policy
from tools import live_dev

ENV={"PILOTODIN_SERVER_MODE":"dev","PILOTODIN_DEV_ORIGIN":"http://127.0.0.1:5173",
     "PILOTODIN_DEV_PORT":"8000","PILOTODIN_DEV_CAPABILITY":"a"*64}
CSP="; ".join(("default-src 'none'", "script-src 'self'",
               "style-src 'self' 'unsafe-inline'", "img-src 'self' data: blob:",
               "font-src 'self'", "connect-src 'self' ws://127.0.0.1:5173",
               "frame-src 'self'", "object-src 'none'", "base-uri 'none'",
               "form-action 'none'", "frame-ancestors 'none'"))

def test_legacy_standard():
    assert policy.parse_network_mode({})=="standard"
    assert live_dev.requested_network_mode([],{})=="standard"

@pytest.mark.parametrize("mode",["standard","local-only"])
def test_valid_explicit_mode(mode):
    assert policy.parse_network_mode({**ENV,policy.MODE_KEY:mode})==mode
    assert live_dev.requested_network_mode(["--local-only"] if mode=="local-only" else [],{})==mode

@pytest.mark.parametrize("override",[
    {policy.MODE_KEY:""},
    {"PILOTODIN_SERVER_MODE":"hosted-fixture"},
    {"PILOTODIN_DEV_CAPABILITY":"not-a-capability"},
    {"PILOTODIN_DEV_PORT":"8001"},
    {"PILOTODIN_HOSTED_NATIVE_AUTH":"1"},
    {"PILOTODIN_DESKTOP_SESSION":"1"},
])
def test_bad_explicit_mode(override):
    with pytest.raises(RuntimeError):
        policy.parse_network_mode({**ENV,policy.MODE_KEY:"local-only",**override})

def test_inherited_mode_conflict():
    with pytest.raises(RuntimeError):
        live_dev.requested_network_mode([],{policy.MODE_KEY:"local-only"})
    with pytest.raises(RuntimeError):
        live_dev.requested_network_mode(["--local-only"],{policy.MODE_KEY:"standard"})

class Reply(io.BytesIO):
    status=200
    def __init__(self, body, headers):
        super().__init__(json.dumps(body).encode())
        self.headers=headers

@pytest.mark.parametrize("url,body,headers,expected",[
    (live_dev.API_URL,{"network_mode":"local-only","cloud_ai":False},{},True),
    (live_dev.API_URL,{"network_mode":"standard","cloud_ai":False},{},False),
    (live_dev.API_URL,{"network_mode":"local-only","cloud_ai":True},{},False),
    (live_dev.PREVIEW_URL,{},{"X-PilotODIN-Network-Mode":"local-only","Content-Security-Policy":CSP},True),
    (live_dev.PREVIEW_URL,{},{"X-PilotODIN-Network-Mode":"local-only"},False),
    (live_dev.PREVIEW_URL,{},{"X-PilotODIN-Network-Mode":"standard","Content-Security-Policy":CSP},False),
    (live_dev.PREVIEW_URL,{},{"X-PilotODIN-Network-Mode":"local-only","Content-Security-Policy":CSP+"; connect-src *"},False),
])
def test_readiness_mode(monkeypatch,url,body,headers,expected):
    class Opener:
        def open(self,*args,**kwargs):
            return Reply(body,headers)
    monkeypatch.setattr(live_dev.urllib.request,"build_opener",lambda *a:Opener())
    assert live_dev.is_healthy(url,network_mode="local-only")==expected
