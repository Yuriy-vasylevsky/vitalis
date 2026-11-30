"""Probe regression tests, independent of database fixtures and analytics."""
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock
import pytest

spec = importlib.util.spec_from_file_location('local_http_probe', Path(__file__).resolve().parents[2] / 'scripts/local_http_probe.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

def connection(monkeypatch, body=b'{"status":"ok"}'):
    factory = MagicMock()
    response = factory.return_value.getresponse.return_value
    response.__enter__.return_value = response
    response.status = 200; response.read.return_value = body
    response.getheader.return_value = str(len(body))
    monkeypatch.setattr(probe, 'HTTPConnection', factory)
    return factory, response

def test_probe_owns_close_after_read_and_preserves_query(monkeypatch):
    factory, response = connection(monkeypatch)
    def read_before_close():
        factory.return_value.close.assert_not_called()
        return b'{"status":"ok"}'
    response.read.side_effect = read_before_close
    assert probe.request_bytes('http://127.0.0.1:8000/api/v1/profiles?limit=10') == (200, b'{"status":"ok"}')
    factory.return_value.request.assert_called_once_with('GET', '/api/v1/profiles?limit=10', headers={'Connection': 'keep-alive'})
    response.read.assert_called_once(); factory.return_value.close.assert_called_once()

@pytest.mark.parametrize('stage', ['request', 'getresponse', 'read'])
def test_transport_failure_is_not_retried(monkeypatch, stage):
    factory, response = connection(monkeypatch)
    target = response.read if stage == 'read' else getattr(factory.return_value, stage)
    target.side_effect = ConnectionResetError('synthetic transport failure')
    with pytest.raises(ConnectionResetError): probe.request_bytes('http://127.0.0.1:8000/health')
    factory.return_value.request.assert_called_once(); factory.return_value.close.assert_called_once()

def test_truncated_body_fails(monkeypatch):
    factory, response = connection(monkeypatch)
    response.getheader.return_value = '1000'
    with pytest.raises(ValueError, match='Incomplete'): probe.request_bytes('http://127.0.0.1:8000/health')
    factory.return_value.close.assert_called_once()

def test_non_success_status_is_retained(monkeypatch):
    _, response = connection(monkeypatch); response.status = 503
    assert probe.request_bytes('http://127.0.0.1:8000/health')[0] == 503

@pytest.mark.parametrize('url', ['https://127.0.0.1/health', 'http://example.com/health'])
def test_probe_rejects_non_loopback_target(url):
    with pytest.raises(ValueError): probe.request_bytes(url)
