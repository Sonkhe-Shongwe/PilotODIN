"""NI-A synthetic policy and provider guards. No provider or model I/O."""
import pytest
from backend import ai_provider as ai, network_policy as policy

@pytest.fixture
def restricted(monkeypatch):
    monkeypatch.setattr(policy,"SESSION_MODE","local-only")
    monkeypatch.setattr(ai,"_cloud_slot",None)
    def forbidden(*args,**kwargs):
        pytest.fail("Restricted path reached credentials, preparation or transport")
    for name in ("_get_key","_stored_keys","_cloud_project","_encode_insight_prompt"):
        monkeypatch.setattr(ai,name,forbidden)
    monkeypatch.setattr(ai.urllib.request,"build_opener",forbidden)
    monkeypatch.setattr(ai,"Thread",forbidden)
    monkeypatch.setattr(ai,"_read_config",lambda:{**ai.DEFAULTS,"cloud_enabled":True,"share_aggregates":True})

@pytest.mark.parametrize("provider",ai.PROVIDERS)
def test_restricted_insight_and_test(restricted,provider):
    result=ai.owned_cloud_insight({}, "assistant","Question","Rules",False,provider)
    assert result["reason"]==policy.LOCAL_ONLY_REASON
    assert ai.owned_test_connection(provider)["status"]=="policy_blocked"
    assert ai._owned_consent(provider) is None
    with ai._cloud_admission() as ticket:
        assert ticket is None and ai._cloud_slot is None

def test_direct_transport_refuses(restricted):
    with pytest.raises(RuntimeError,match="local-only"):
        ai._call_provider("gemini","model","system","user","inert-key-value",3)
    with pytest.raises(RuntimeError,match="local-only"):
        ai._run_cloud_transport(None,"gemini",None,None,"model","system","user")

def test_passive_status_and_mutation_refusal(restricted):
    status=ai.config_status()
    assert status["network_mode"]=="local-only" and not status["cloud_enabled"]
    assert all(p["health"]["status"]=="policy_blocked" for p in status["providers"])
    assert ai.owned_provider_status()["status"]=="policy_blocked"
    with pytest.raises(ValueError,match="local-only"):
        ai.set_key("gemini",key="inert-fixture-key")
    with pytest.raises(ValueError,match="local-only"):
        ai.update_settings(cloud_enabled=True,share_aggregates=True,auto_insights=False,provider_order=list(ai.PROVIDERS),timeout_seconds=9)


def test_http_cloud_refuses_before_project_or_settings(restricted,monkeypatch):
    from backend import main
    from fastapi import HTTPException
    from types import SimpleNamespace
    req=SimpleNamespace(scope={})
    monkeypatch.setattr(main,"_local_request",lambda request:None)
    def forbidden(*args,**kwargs):
        pytest.fail("Policy refusal reached project data or setting mutation")
    for name in ("project_or_404","_owned_ai_insight"):
        monkeypatch.setattr(main,name,forbidden)
    for name in ("update_settings","set_key","resolve_cloud_consent_revision"):
        monkeypatch.setattr(ai,name,forbidden)
    for invoke in (
        lambda:main.ai_insight("synthetic",main.AIInsightRequest(selected_provider="gemini",cloud_intent=True),req),
        lambda:main.save_ai_settings(main.AISettingsRequest(),req),
        lambda:main.save_ai_key(main.AIKeyRequest(provider="gemini",remove=True),req),
    ):
        with pytest.raises(HTTPException) as exc:
            invoke()
        assert exc.value.status_code==403 and exc.value.detail==policy.LOCAL_ONLY_REASON
    assert main.test_ai_provider("gemini",req,main.AIConnectionRequest(cloud_intent=True))["status"]=="policy_blocked"
