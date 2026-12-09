from pathlib import Path
from types import SimpleNamespace
import uuid

from app.enums.scops import AccountType
from app.security.jwt_handler import decode_token
from load_tests import seed_multi_org_load_data as load_seed
from load_tests.seed_multi_org_load_data import (
    ORG_SPECS,
    distribute_user_counts,
)


def test_distribute_user_counts_averages_requested_amount():
    counts = distribute_user_counts(org_count=3, avg_users=50)
    assert len(counts) == 3
    assert counts == [45, 50, 55]
    assert sum(counts) / len(counts) == 50.0


def test_org_specs_cover_three_distinct_organisations():
    assert len(ORG_SPECS) == 3
    codes = {s.code for s in ORG_SPECS}
    emails = {s.email for s in ORG_SPECS}
    coords = {(s.latitude, s.longitude) for s in ORG_SPECS}
    assert len(codes) == 3
    assert len(emails) == 3
    assert len(coords) == 3


def test_export_load_test_tokens_writes_valid_jwts(tmp_path: Path, monkeypatch):
    org_id = uuid.uuid4()
    emp_id = uuid.uuid4()
    user_id = uuid.uuid4()

    row = (
        SimpleNamespace(organisation_code="LOAD_ORG_1", id=org_id),
        SimpleNamespace(latitude=12.9716, longitude=77.5946),
        SimpleNamespace(employee_code="L1E001", id=emp_id),
        SimpleNamespace(
            id=user_id,
            email="load1@example.com",
            account_type=AccountType.ORGANISATION,
        ),
    )

    class _FakeSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, _stmt):
            return SimpleNamespace(all=lambda: [row])

    monkeypatch.setattr(load_seed, "SessionLocal", lambda: _FakeSession())
    out_file = tmp_path / "test_users.json"
    exported = load_seed.export_load_test_tokens(output_path=out_file)

    assert len(exported) == 1
    assert exported[0]["organisation_code"] == "LOAD_ORG_1"
    payload = decode_token(exported[0]["token"])
    assert payload["user_id"] == str(user_id)
    assert payload["token_type"] == "access"
    assert out_file.exists()
