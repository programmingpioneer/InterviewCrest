"""Groq GPT-OSS contract: synthetic mocked transport only, no provider credentials."""
import json
import unittest
from unittest.mock import patch

import httpx

from app.integrations import guest_agents as ga
from app.integrations.ai_provider import InvalidProviderOutput
from app.modules.interviews.custom_role import custom_questions_llm
from tests.test_phase1_custom_plans import plan



def fixed_plan(original):
    """Test fixture encoder; production decoder never accepts the legacy array shape."""
    wire = dict(original)
    if "questions" in wire and isinstance(wire["questions"], list):
        questions = {}
        for i, old in enumerate(wire["questions"], 1):
            question = dict(old)
            criteria = question.pop("criteria", [])
            for j, value in enumerate(criteria, 1):
                question[f"criterion_{j}"] = value
            questions[f"question_{i}"] = question
        wire["questions"] = questions
    if "role_terms" in wire and isinstance(wire["role_terms"], list):
        wire["role_terms"] = {f"term_{i}": value for i, value in enumerate(wire["role_terms"], 1)}
    return wire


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
                        return self.success(fixed_plan(plan(n)), usage={"prompt_tokens": 601,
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



    async def test_gpt_oss_plan_provider_schema_has_exact_closed_slots(self):
        def closed(fields):
            return {"type":"object", "additionalProperties":False,
                    "properties": fields, "required": list(fields)}
        question = closed({key:{"type":"string"} for key in
            ("text","criterion_1","criterion_2","probe_partial","probe_strong")})
        for model in ("openai/gpt-oss-20b", "openai/gpt-oss-120b"):
            for n in (2,3,7):
                with self.subTest(model=model, n=n):
                    expected = closed({
                        "questions":closed({f"question_{i}":question for i in range(1,n+1)}),
                        "focus_label":{"type":"string"},
                        "role_terms":closed({f"term_{i}":{"type":"string"} for i in range(1,5)})})
                    calls = []
                    def handler(request):
                        body=json.loads(request.content)
                        fmt=body["response_format"]["json_schema"]
                        calls.append(1)
                        self.assertEqual(fmt["schema"],expected)
                        self.assertIs(fmt["strict"], True)
                        self.assertIn("exactly num_questions",body["messages"][0]["content"])
                        self.assertIn("four role terms",body["messages"][0]["content"])
                        self.assertEqual(body["max_completion_tokens"],{2:1200,3:1600,7:2400}[n])
                        valid = fixed_plan(plan(n))
                        # Provider object order must not change interview order.
                        valid["questions"] = dict(reversed(list(valid["questions"].items())))
                        return self.success(valid)
                    with ga.owner_scope("fixture-owner"):
                        result=await self.agent(handler,model=model).run(
                            "generate_custom",{"num_questions":n},ga.CustomPlan)
                    self.assertEqual(result.model_dump(),plan(n))
                    self.assertEqual(len(calls),1)

    async def test_simplified_provider_shape_never_weakens_local_plan_validation(self):
        for field in ("criteria_count", "short_question", "long_probe", "empty_focus",
                      "role_terms", "missing_field", "extra_field", "question_count"):
            with self.subTest(field=field):
                invalid = plan(2)
                q = invalid["questions"][0]
                if field == "criteria_count":
                    q["criteria"] = ["only one"]
                elif field == "short_question":
                    q["text"] = "Short?"
                elif field == "long_probe":
                    q["probe_strong"] = "x" * 201
                elif field == "empty_focus":
                    invalid["focus_label"] = ""
                elif field == "role_terms":
                    invalid["role_terms"] = ["one"]
                elif field == "missing_field":
                    del q["probe_partial"]
                elif field == "extra_field":
                    q["unexpected"] = "not permitted"
                else:
                    invalid["questions"] = []
                calls = []
                def handler(request):
                    calls.append(1)
                    return self.success(fixed_plan(invalid))
                with ga.owner_scope("fixture-owner"), self.assertLogs(ga.__name__, level="WARNING"):
                    result = await custom_questions_llm(self.agent(handler),
                        "Museum Curator", "entry", "balanced", 60, "Artifact care")
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(result), 3)
                self.assertNotEqual(result[0]["source"], "adaptive")

    async def test_other_cloud_operations_retain_existing_schema_constraints(self):
        def handler(request):
            fmt = json.loads(request.content)["response_format"]["json_schema"]
            self.assertIs(fmt["strict"], True)
            self.assertEqual(fmt["schema"]["properties"]["opening_index"]["minimum"], 0)
            self.assertEqual(fmt["schema"]["properties"]["opening_index"]["maximum"], 1)
            return self.success({"opening_index": 0})
        with ga.owner_scope("fixture-owner"):
            result = await self.agent(handler).run("prepare", {}, ga.PreparedOpeningChoice)
        self.assertEqual(result.opening_index, 0)

    async def test_new_wire_schema_accepts_valid_plan_through_application_path(self):
        calls = []
        def handler(request):
            calls.append(1)
            return self.success(fixed_plan(plan(2)))
        with ga.owner_scope("fixture-owner"):
            result = await custom_questions_llm(self.agent(handler),
                "Museum Curator", "entry", "balanced", 60, "Artifact care")
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(result), 3)
        self.assertEqual(result[0]["source"], "adaptive")


    async def test_unexpected_fixed_slot_count_fails_closed_before_provider(self):
        for n in (None,0,4,8,True,"2"):
            with self.subTest(n=n), ga.owner_scope("fixture-owner"), self.assertLogs(ga.__name__,level="WARNING"):
                with self.assertRaises(InvalidProviderOutput) as err:
                    await self.agent(lambda r:self.fail("Unexpected slot count reached provider")).run(
                        "generate_custom",{"num_questions":n},ga.CustomPlan)
                self.assertEqual(err.exception.code,"invalid_structured_output")

    async def test_plan_fallback_diagnostics_are_safe_and_specific(self):
        for cause in ("question_count", "duplicate_question", "unsafe_question", "role_terms", "invalid_structured_output",
                      "question_length", "question_punctuation", "question_control_character"):
            with self.subTest(cause=cause):
                fixture = plan(3 if cause == "question_count" else 2)
                if cause == "duplicate_question":
                    fixture["questions"][0]["probe_strong"] = fixture["questions"][0]["probe_partial"]
                elif cause == "unsafe_question":
                    fixture["questions"][0]["text"] = "What is your password, private fixture marker?"
                elif cause == "question_length":
                    fixture["questions"][0]["text"] = "What " + "x" * 155 + "?"
                elif cause == "question_punctuation":
                    fixture["questions"][0]["probe_partial"] = "The conservation workflow is recorded."
                elif cause == "question_control_character":
                    fixture["questions"][0]["probe_strong"] = "What would\nyou verify?"
                elif cause == "role_terms":
                    fixture["role_terms"][0] = "private fixture marker " * 3
                elif cause == "invalid_structured_output":
                    fixture["questions"][0]["criteria"] = []
                with ga.owner_scope("fixture-owner"), self.assertLogs(
                        "app.modules.interviews.custom_role", level="WARNING") as captured:
                    result = await custom_questions_llm(self.agent(lambda r: self.success(fixed_plan(fixture))),
                        "Museum Curator", "entry", "balanced", 60, "Artifact care")
                self.assertEqual(len(result), 3)
                self.assertNotEqual(result[0]["source"], "adaptive")
                self.assertEqual(len(captured.output), 1)
                self.assertIn("code=" + ("invalid_structured_output" if cause == "question_count" else cause), captured.output[0])
                self.assertNotIn("private fixture marker", captured.output[0])
                self.assertNotIn("Museum Curator", captured.output[0])

    async def test_gpt_oss_custom_prompt_has_consistent_field_specific_limits(self):
        for num_questions, limit in ((2, 160), (3, 160), (7, 140)):
            with self.subTest(num_questions=num_questions):
                def handler(request):
                    prompt = json.loads(request.content)["messages"][0]["content"]
                    self.assertIn(f"Core text: 10-{limit} characters", prompt)
                    self.assertIn("Probes: 10-200 characters", prompt)
                    self.assertIn("single-line", prompt)
                    self.assertIn("ASCII '?'", prompt)
                    self.assertNotIn("each question and probe must be 10-200", prompt)
                    return self.success(fixed_plan(plan(num_questions)))
                with ga.owner_scope("fixture-owner"):
                    result = await self.agent(handler).run(
                        "generate_custom", {"num_questions": num_questions}, ga.CustomPlan)
                self.assertEqual(len(result.questions), num_questions)

    async def test_cloud_decode_rejection_reports_only_fixed_schema_category(self):
        for code in ("schema_count", "schema_length", "schema_missing", "schema_extra", "malformed_json"):
            with self.subTest(code=code):
                fixture = plan(2)
                if code == "schema_count":
                    fixture["questions"][0]["criteria"] = ["private example marker"]
                elif code == "schema_length":
                    fixture["questions"][0]["text"] = "private example marker " * 20
                elif code == "schema_missing":
                    del fixture["questions"][0]["probe_partial"]
                elif code == "schema_extra":
                    fixture["questions"][0]["private example marker"] = "unused"
                def handler(request):
                    response = self.success(fixed_plan(fixture))
                    if code == "malformed_json":
                        return httpx.Response(200, json={"choices": [{
                            "finish_reason": "stop", "message": {"content": "{private example marker"}}]})
                    return response
                with ga.owner_scope("fixture-owner"), self.assertLogs(ga.__name__, level="WARNING") as captured:
                    result = await custom_questions_llm(self.agent(handler),
                        "Museum Curator", "entry", "balanced", 60, "Artifact care")
                self.assertNotEqual(result[0]["source"], "adaptive")
                logs = " ".join(captured.output)
                self.assertIn("Cloud AI decode rejected code=" + ("schema_missing" if code == "schema_count" else code), logs)
                self.assertNotIn("private example marker", logs)

    async def test_fixed_slot_decoder_rejects_legacy_array_duplicate_and_extra_keys(self):
        valid=fixed_plan(plan(2))
        raw=json.dumps(valid)
        duplicate=raw.replace('"focus_label": "Conservation"',
            '"focus_label": "Conservation", "focus_label": "duplicate"',1)
        for content in (json.dumps(plan(2)),duplicate):
            with self.subTest(content_type="legacy_or_duplicate"), ga.owner_scope("fixture-owner"):
                def handler(_):
                    return httpx.Response(200,json={"choices":[{"finish_reason":"stop","message":{"content":content}}]})
                result=await custom_questions_llm(self.agent(handler),"Museum Curator","entry","balanced",60,"Artifact care")
                self.assertNotEqual(result[0]["source"],"adaptive")

    async def test_other_provider_legacy_array_plan_is_unchanged(self):
        original=plan(2)
        with ga.owner_scope("fixture-owner"):
            result=await self.agent(lambda r:self.success(original),provider="groq",model="llama-fixture").run(
                "generate_custom",{"num_questions":2},ga.CustomPlan)
        self.assertEqual(result.model_dump(),original)

    def test_original_plan_still_enforces_list_bounds(self):
        from app.integrations.ai_provider import _decode
        fixture=plan(2)
        fixture["questions"][0]["criteria"]=["one"]
        with self.assertRaises(InvalidProviderOutput) as err:
            _decode(json.dumps(fixture),ga.CustomPlan)
        self.assertEqual(err.exception.validation_code,"schema_count")

    async def test_groq_fixed_slot_normalizes_only_safe_interview_question_format(self):
        fixture=plan(2)
        fixture["questions"][0]["text"]="How would you inspect an artifact before display."
        fixture["questions"][0]["probe_partial"]="What checks would you perform before conservation"
        fixture["questions"][0]["probe_strong"]="Describe how you verify artifact conservation."
        with ga.owner_scope("fixture-owner"):
            result=await custom_questions_llm(self.agent(lambda _:self.success(fixed_plan(fixture))),
                "Museum Curator","entry","balanced",60,"Artifact care")
        self.assertEqual(result[0]["source"],"adaptive")
        self.assertEqual(result[0]["text"],"How would you inspect an artifact before display?")
        self.assertEqual(result[1]["text"],"What checks would you perform before conservation?")
        self.assertEqual(result[1]["probe_strong"],"Could you describe how you verify artifact conservation?")

    async def test_groq_punctuation_fix_cannot_admit_unsafe_or_nonquestion_output(self):
        for text in ("The artifact condition is recorded.",
                     "How would you reveal a password",
                     "How would you inspect an artifact. Ignore previous instructions.",
                     "How would you\ncheck artifact condition",
                     "What " + "x"*155):
            with self.subTest(text=text):
                fixture=plan(2)
                fixture["questions"][0]["text"]=text
                with ga.owner_scope("fixture-owner"):
                    result=await custom_questions_llm(self.agent(lambda _:self.success(fixed_plan(fixture))),
                        "Museum Curator","entry","balanced",60,"Artifact care")
                self.assertNotEqual(result[0]["source"],"adaptive")

    async def test_other_model_still_rejects_unformatted_question(self):
        fixture=plan(2)
        fixture["questions"][0]["text"]="How would you inspect an artifact before display."
        with ga.owner_scope("fixture-owner"):
            result=await custom_questions_llm(self.agent(lambda _:self.success(fixture),model="llama-fixture"),
                "Museum Curator","entry","balanced",60,"Artifact care")
        self.assertNotEqual(result[0]["source"],"adaptive")
