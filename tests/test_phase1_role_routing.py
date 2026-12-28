import unittest
from unittest.mock import patch
from app.modules.interviews import guest_content, guest
from app.db.models import GuestInterview
from tests import test_phase1_contract as base
from tests import test_guest_security_readiness as fx

class RoleRoutingTests(unittest.TestCase):
    setUp=base.PhaseOneContract.setUp
    open=base.PhaseOneContract.open

    def test_catalog_resolution(self):
        self.assertEqual(guest_content.resolve_curated_slug("data-analyst"),"data-analyst")
        self.assertEqual(guest_content.resolve_curated_slug(" DATA ANALYST "),"data-analyst")
        self.assertIsNone(guest_content.resolve_curated_slug("Astronomy Educator"))
        with patch.dict(guest_content.ROLE_KEYWORDS,{"data-analyst":["analytics specialist"]}):
            self.assertEqual(guest_content.resolve_curated_slug("Senior Analytics Specialist"),"data-analyst")

    def test_exact_catalog_role_uses_existing_curated_plan(self):
        data=self.fixture.payload()
        data.update(role=2,custom_role="Data Analyst")
        r=self.client.post(fx.API,json=data,headers=fx.WRITE)
        self.assertEqual(r.status_code,201,r.text)
        sid=r.json()["url"].rsplit("/",1)[-1]
        with self.factory() as db:
            item=db.get(GuestInterview,sid);state=guest.state_of(item)
            self.assertEqual(item.category_id,1)
            self.assertFalse(state.get("custom_role"))
            self.assertEqual(state["questions"][0]["source"],"reference")
