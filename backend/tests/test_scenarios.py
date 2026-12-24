import pytest
from fastapi.testclient import TestClient

from backend.app import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as client:
        yield client


@pytest.mark.parametrize(('email_id', 'urgency', 'intent', 'kind'), [
    ('deadline', 'high', 'deadline', 'alert'),
    ('interview', 'high', 'interview', 'calendar'),
    ('weekly', 'low', 'informational', None),
    ('sale', 'low', 'promotion', None),
    ('limits', 'medium', 'operational', 'draft'),
])
def test_triage_scenarios(client, email_id, urgency, intent, kind):
    response = client.post(f'/api/emails/{email_id}/triage')
    assert response.status_code == 200
    run = response.json()
    assert run['result']['urgency'] == urgency
    assert run['result']['intent'] == intent
    assert [s['node'] for s in run['trace']][:2] == ['sender_history', 'classify']
    if kind:
        assert run['approval']['kind'] == kind
        assert run['approval']['status'] == 'pending'
    else:
        assert not run.get('approval')
        assert run['outcome'] == 'No action required.'


