import asyncio
import json
import unittest
from unittest.mock import patch
import httpx
from app.integrations import guest_agents as ga
from app.integrations.ai_provider import InvalidProviderOutput


class TestCloudTransport(unittest.IsolatedAsyncioTestCase):
    def agent(self,handler,provider="groq", model="openai/gpt-oss-20b", quota=None):
        return ga.CloudAgents(provider, model, "synthetic-test-key", quota=quota or (lambda *x: True),
                              transport=httpx.MockTransport(handler))

    async def test_valid_groq_and_gemini(self):
        for provider in ("groq","gemini"):
            def handler(request):
                payload=json.loads(request.content)
                self.assertEqual(payload["messages"][0]["role"],"system")
                self.assertNotIn("format",payload)
                self.assertFalse(payload["stream"])
                if provider=="groq":
                    schema=payload["response_format"]["json_schema"]["schema"]
                    self.assertIs(schema["additionalProperties"],False)
                    self.assertIn("opening_index",schema["required"])
                else:self.assertEqual(payload["response_format"],{"type":"json_object"})
                return httpx.Response(200,json={"choices":[{"finish_reason":"stop","message":{"content":'{"opening_index":1}'}}]})
            with ga.owner_scope("fixture-owner"):
                result=await self.agent(handler,provider).run("prepare",{},ga.PreparedOpeningChoice)
            self.assertEqual(result.opening_index,1)

    async def test_status_and_bad_output(self):
        for status in (400,401,403):
            with ga.owner_scope("fixture-owner"):
                with self.assertRaises(InvalidProviderOutput):
                    await self.agent(lambda r:httpx.Response(status)).run("prepare",{},ga.PreparedOpeningChoice)
        for raw in ('not json','{"opening_index":1,"opening_index":0}'):
            with ga.owner_scope("fixture-owner"):
                with self.assertRaises(InvalidProviderOutput):
                    await self.agent(lambda r:httpx.Response(200,json={"choices":[{"message":{"content":raw}}]})).run("prepare",{},ga.PreparedOpeningChoice)
        with ga.owner_scope("fixture-owner"):
            with self.assertRaises(InvalidProviderOutput):
                await self.agent(lambda r:httpx.Response(200,content=b"x"*65537)).run("prepare",{},ga.PreparedOpeningChoice)
            self.assertIsNone(await self.agent(lambda r:httpx.Response(429)).run("prepare",{},ga.PreparedOpeningChoice))

    async def test_quota_fails_closed_before_transport(self):
        def fail(request):self.fail("Network must not be called")
        with ga.owner_scope("fixture-owner"):
            self.assertIsNone(await self.agent(fail,quota=lambda *x:False).run("prepare",{},ga.PreparedOpeningChoice))
        self.assertIsNone(await self.agent(fail).run("prepare",{},ga.PreparedOpeningChoice))

    def test_hosted_provider_gates(self):
        env={"IC_LLM_PROVIDER":"gemini","IC_LLM_API_KEY":"synthetic","IC_LLM_MODEL":"fixture","IC_ENV":"staging"}
        with patch.dict("os.environ",env,clear=True):self.assertIsNone(ga.configured_agents())
        with patch.dict("os.environ",{**env,"IC_ENV":"development"},clear=True):self.assertIsInstance(ga.configured_agents(),ga.CloudAgents)
        env["IC_LLM_PROVIDER"]="groq"
        with patch.dict("os.environ",env,clear=True):self.assertIsNone(ga.configured_agents())
        with patch.dict("os.environ",{**env,"IC_LLM_GROQ_APPROVED_FOR_REAL_USERS":"true"},clear=True):self.assertIsInstance(ga.configured_agents(),ga.CloudAgents)


if __name__=="__main__":unittest.main()
