"""Groq GPT-OSS contract: synthetic mocked transport only, no provider credentials."""
import json
import unittest
from unittest.mock import patch

import httpx

from app.integrations import guest_agents as ga
from app.integrations.ai_provider import InvalidProviderOutput
from app.modules.interviews.custom_role import custom_questions_llm
from tests.test_phase1_custom_plans import plan


class GroqReasoningContract(unittest.IsolatedAsyncioTestCase):
    def agent(self, handler, *, provider="groq", model="openai/gpt-oss-20b", quota=None):
        return ga.CloudAgents(provider, model, "fixture", quota=quota or (lambda *args: True),
                              transport=httpx.MockTransport(handler))

    @staticmethod
    def success(content, *, usage=None):
        return httpx.Response(200, json={
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content)}}],
            "usage": usage or {}})

    async def test_gpt_oss_plan_with_reasoning_headroom(self):
        for model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b"):
            for n, budget in ((2, 1200), (3, 1600), (7, 2400)):
                with self.subTest(model=model, n=n), patch.dict("os.environ", {}, clear=True):
                    def handler(request):
                        body = json.loads(request.content)
                        self.assertEqual(body.get("reasoning_effort"), "low")
                        self.assertIs(body.get("include_reasoning"), False)
                        self.assertNotIn("reasoning_format", body)
                        self.assertNotIn("max_tokens", body)
                        self.assertEqual(body.get("max_completion_tokens"), budget)
                        self.assertEqual(body["response_format"]["type"], "json_schema")
                        self.assertIs(body["response_format"]["json_schema"]["strict"], True)
                        return self.success(plan(n), usage={"prompt_tokens": 601,
                              "completion_tokens": budget-1,
                              "completion_tokens_details": {"reasoning_tokens": 650}})
                    with ga.owner_scope("fixture-owner"):
                        result = await self.agent(handler, model=model).run(
                            "generate_custom", {"num_questions": n}, ga.CustomPlan)
                    self.assertEqual(len(result.questions), n)

    async def test_reasoning_effort_validated_and_configurable(self):
        for supplied, expected in (("medium", "medium"), ("high", "high"), ("invalid", "low"), ("", "low")):
            with self.subTest(supplied=supplied), patch.dict("os.environ", {"IC_LLM_GROQ_REASONING_EFFORT": supplied}, clear=True):
                def handler(request):
                    self.assertEqual(json.loads(request.content).get("reasoning_effort"), expected)
                    return self.success({"opening_index": 1})
                with ga.owner_scope("fixture-owner"):
                    result = await self.agent(handler).run("prepare", {}, ga.PreparedOpeningChoice)
                self.assertEqual(result.opening_index, 1)

    async def test_unsupported_models_keep_existing_wire_contract(self):
        for provider, model in (("groq", "llama-fixture"), ("gemini", "openai/gpt-oss-20b")):
            with self.subTest(provider=provider), patch.dict("os.environ", {"IC_LLM_GROQ_REASONING_EFFORT": "high"}, clear=True):
                def handler(request):
                    body=json.loads(request.content)
                    for field in ("reasoning_effort", "include_reasoning", "reasoning_format", "max_completion_tokens"):
                        self.assertNotIn(field, body)
                    self.assertEqual(body["max_tokens"], 22)
                    return self.success({"opening_index": 0})
                with ga.owner_scope("fixture-owner"):
                    result=await self.agent(handler,provider=provider,model=model).run("prepare",{},ga.PreparedOpeningChoice)
                self.assertEqual(result.opening_index,0)

    async def test_other_gpt_oss_operations_have_headroom(self):
        for name, schema, payload, minimum in (
            ("prepare", ga.PreparedOpeningChoice, {"opening_index": 0}, 256),
            ("coaching", ga.CoachingChoice, {"excerpt_index": -1, "action": "be_concise", "criterion_index": -1}, 384),
            ("turn", ga.TurnReview, {"q":"", "criteria":[], "evidence":[], "tip":"Clarify the example."}, 640),
        ):
            with self.subTest(name=name), patch.dict("os.environ",{},clear=True):
                def handler(request):
                    self.assertGreaterEqual(json.loads(request.content).get("max_completion_tokens",0),minimum)
                    return self.success(payload)
                with ga.owner_scope("fixture-owner"):
                    self.assertIsInstance(await self.agent(handler).run(name,{},schema),schema)

    async def test_budget_reserved_before_transport_and_denied_when_quota_insufficient(self):
        reservations=[]
        def quota(owner,estimated):
            reservations.append(estimated)
            return estimated <= 1000
        with ga.owner_scope("fixture-owner"):
            result=await self.agent(lambda r:self.fail("quota denial must prevent transport"),quota=quota).run(
                "generate_custom", {"num_questions":2},ga.CustomPlan)
        self.assertIsNone(result)
        self.assertEqual(len(reservations),1)
        self.assertGreaterEqual(reservations[0],1200)

    async def test_json_rejection_uses_bounded_terminal_code_no_content(self):
        private_marker="private fixture content not to be emitted"
        response={"error":{"code":"json_validate_failed","message":private_marker,
                  "failed_generation":private_marker},"usage":{"prompt_tokens":601,"completion_tokens":600},
                  "choices":[{"finish_reason":"length","message":{"content":private_marker}}]}
        with ga.owner_scope("fixture-owner"), self.assertLogs(ga.__name__,level="WARNING") as captured:
            with self.assertRaises(InvalidProviderOutput) as err:
                await self.agent(lambda r:httpx.Response(400,json=response)).run("generate_custom",
                     {"num_questions":2,"candidate_context":private_marker},ga.CustomPlan)
        self.assertEqual(getattr(err.exception,"code",None),"json_validate_failed")
        logs=" ".join(captured.output)
        for item in ("provider=groq","model=openai/gpt-oss-20b","instruction=generate_custom",
                     "status=400","budget=1200","prompt_tokens=601","completion_tokens=600",
                     "finish_reason=length","code=json_validate_failed"):
            self.assertIn(item,logs)
        for sensitive in (private_marker,"failed_generation","Bearer"):
            self.assertNotIn(sensitive,logs)
            self.assertNotIn(sensitive,str(err.exception))

    async def test_unknown_error_metadata_is_not_echoed(self):
        private_marker="private fixture metadata"
        body={"error":{"code":private_marker,"message":private_marker},"usage":{"prompt_tokens":private_marker,
              "completion_tokens":-1},"choices":[{"finish_reason":private_marker}]}
        with ga.owner_scope("fixture-owner"),self.assertLogs(ga.__name__,level="WARNING") as captured:
            with self.assertRaises(InvalidProviderOutput) as err:
                await self.agent(lambda r:httpx.Response(400,json=body)).run("prepare",{},ga.PreparedOpeningChoice)
        self.assertEqual(getattr(err.exception,"code",None),"http_rejected")
        self.assertNotIn(private_marker," ".join(captured.output))

    async def test_truncation_is_terminal_and_custom_plan_falls_back(self):
        private_marker="private fixture truncated content"
        response={"choices":[{"finish_reason":"length","message":{"content":private_marker}}],
                  "usage":{"prompt_tokens":600,"completion_tokens":1200}}
        calls=[]
        def handler(request):
            calls.append(1)
            return httpx.Response(200,json=response)
        with ga.owner_scope("fixture-owner"),self.assertLogs(ga.__name__,level="WARNING") as captured:
            with self.assertRaises(InvalidProviderOutput) as err:
                await self.agent(handler).run("generate_custom",{"num_questions":2},ga.CustomPlan)
            fallback=await custom_questions_llm(self.agent(handler),"Museum Curator","entry","balanced",60,"Artifact care")
        self.assertEqual(getattr(err.exception,"code",None),"truncated_output")
        self.assertEqual(len(fallback),3)
        self.assertNotEqual(fallback[0]["source"],"adaptive")
        self.assertEqual(len(calls),2) # One request for each independent mocked use; no retry.
        self.assertNotIn(private_marker," ".join(captured.output))

    async def test_http_400_falls_back_without_retry(self):
        calls=[]
        def handler(request):
            calls.append(1)
            return httpx.Response(400,json={"error":{"code":"json_validate_failed"}})
        with ga.owner_scope("fixture-owner"),self.assertLogs(ga.__name__,level="WARNING"):
            fallback=await custom_questions_llm(self.agent(handler),"Museum Curator","entry","balanced",60,"Artifact care")
        self.assertEqual(len(calls),1)
        self.assertEqual(len(fallback),3)
        self.assertNotEqual(fallback[0]["source"],"adaptive")

    async def test_http_400_body_timeout_stays_terminal(self):
        class BrokenBody(httpx.AsyncByteStream):
            async def __aiter__(self):
                raise TimeoutError("private fixture transport text")
                yield b""  # pragma: no cover
        with ga.owner_scope("fixture-owner"),self.assertLogs(ga.__name__,level="WARNING") as captured:
            with self.assertRaises(InvalidProviderOutput) as err:
                await self.agent(lambda r:httpx.Response(400,stream=BrokenBody())).run(
                    "prepare",{},ga.PreparedOpeningChoice)
        self.assertEqual(getattr(err.exception,"code",None),"http_rejected")
        self.assertNotIn("private fixture transport text"," ".join(captured.output))

    async def test_oversized_error_body_stays_terminal_and_is_not_logged(self):
        with ga.owner_scope("fixture-owner"),self.assertLogs(ga.__name__,level="WARNING") as captured:
            with self.assertRaises(InvalidProviderOutput) as err:
                await self.agent(lambda r:httpx.Response(400,content=b"private fixture body"*4000)).run(
                    "prepare",{},ga.PreparedOpeningChoice)
        self.assertEqual(getattr(err.exception,"code",None),"http_rejected")
        self.assertNotIn("private fixture body"," ".join(captured.output))
