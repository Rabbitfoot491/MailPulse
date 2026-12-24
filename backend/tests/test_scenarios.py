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


def test_ghosting_threshold(client):
    ghosts = client.get('/api/ghosting').json()
    assert {g['thread']['id'] for g in ghosts} == {'proposal', 'portfolio'}
    assert all(g['age_hours'] > 48 and g['draft']['body'] for g in ghosts)
    prefs = client.get('/api/preferences').json()
    prefs['ghosting_hours'] = 60
    assert client.put('/api/preferences', json=prefs).status_code == 200
    assert [g['thread']['id'] for g in client.get('/api/ghosting').json()] == ['proposal']


def test_calendar_approval_and_ics(client):
    run = client.post('/api/emails/interview/triage').json()
    approval = run['approval']
    action_id = approval['calendar']['id']
    assert client.get(f'/api/calendar/{action_id}.ics').status_code == 404
    resolved = client.post(f"/api/approvals/{approval['id']}/resolve", json={'decision': 'approve'})
    assert resolved.status_code == 200
    ics = client.get(f'/api/calendar/{action_id}.ics')
    assert ics.status_code == 200
    assert ics.headers['content-type'].startswith('text/calendar')
    assert 'BEGIN:VCALENDAR\r\n' in ics.text
    assert 'BEGIN:VEVENT' in ics.text and 'DTSTART:' in ics.text and 'DTEND:' in ics.text
    assert client.get('/api/approvals').json() == []


def test_hitl_edit_resume(client):
    run = client.post('/api/emails/limits/triage').json()
    approval = run['approval']
    assert client.get('/api/approvals').json()[0]['id'] == approval['id']
    assert client.post('/api/emails/limits/triage').json()['approval']['id'] == approval['id']
    draft = {'subject': 'Re: limits', 'body': 'Please share the observed volume.'}
    response = client.post(f"/api/approvals/{approval['id']}/resolve",
                           json={'decision': 'approve', 'draft': draft})
    assert response.status_code == 200
    resolved = response.json()
    assert resolved['approval']['draft'] == draft
    assert resolved['approval']['status'] == 'approved'
    assert [s['node'] for s in resolved['trace']][-2:] == ['human_review', 'execute']
    assert client.get('/api/approvals').json() == []


def test_dismiss_and_live_mode(client):
    approval = client.post('/api/emails/deadline/triage').json()['approval']
    resolved = client.post(f"/api/approvals/{approval['id']}/resolve",
                           json={'decision': 'dismiss'}).json()
    assert resolved['approval']['status'] == 'dismissed'
    assert resolved['outcome'] == 'Dismissed without action.'
    prefs = client.get('/api/preferences').json()
    prefs['mode'] = 'live'
    client.put('/api/preferences', json=prefs)
    assert client.post('/api/emails/weekly/triage').status_code == 503
