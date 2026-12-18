import asyncio
import json
import unittest
from app.integrations.ai_provider import (
    AIGateway, PracticeContext, Turn, ProviderUnavailable,
    ProviderNotSent, InvalidProviderOutput,
)

class FixtureProvider:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.requests = []
    async def generate(self, request):
        self.requests.append(request)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response

def context(count=0):
    return PracticeContext(role="Software Engineer", level="student", language="en",
        turns=tuple(Turn(sequence=i, speaker="ai" if i % 2 == 0 else "candidate",
                         content=f"Example {i}") for i in range(count)))

def report():
    return {"rubric":"general-practice-v1","overall":70,"communication":65,"technical":None,
            "strengths":["Example"],"improvements":["Example"],"next_steps":["Practice"],
            "answers":[{"sequence":i,"evidence":f"Example {i}","feedback":"Add detail"} for i in (1,3,5)]}

class AIProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_question_contract_and_minimal_context(self):
        provider = FixtureProvider('{"question":"Explain your latest project."}')
        result = await AIGateway(provider).question(context(2))
        self.assertEqual(result.question, "Explain your latest project.")
        request = provider.requests[0]
        self.assertEqual(set(request), {"operation","context","response_schema"})
        self.assertEqual(set(request["context"]), {"role","level","language","turns"})
        self.assertEqual(request["context"]["turns"][1]["content"], "Example 1")

    async def test_strict_question_output(self):
        for raw in ('not json', '[]', '{"question":1}', '{"question":"Hello there","extra":1}',
                    '{"question":"Hello there","question":"Other question"}',
                    '{"question":NaN}', '{"question":"   "}', "x"*32769):
            with self.subTest(raw=raw[:40]):
                with self.assertRaises(InvalidProviderOutput):
                    await AIGateway(FixtureProvider(raw)).question(context())

    async def test_invalid_transcript_not_sent(self):
        provider = FixtureProvider()
        with self.assertRaises(ValueError):
            await AIGateway(provider).question(context(1))
        self.assertEqual(provider.requests, [])

    async def test_repeated_question_rejected(self):
        with self.assertRaises(InvalidProviderOutput):
            await AIGateway(FixtureProvider('{"question":" EXAMPLE  0 "}')).question(context(2))

    async def test_valid_evaluation(self):
        result = await AIGateway(FixtureProvider(json.dumps(report()))).evaluate(context(6))
        self.assertEqual(result.overall,70)
        self.assertEqual(len(result.answers),3)

    async def test_invalid_evaluation_and_evidence(self):
        forged = report()
        forged["answers"][0]["evidence"]="not in transcript"
        for bad in (forged, dict(report(), overall=101), dict(report(), technical=80),
                    dict(report(), overall="70"), dict(report(), answers=report()["answers"][:2])):
            with self.assertRaises(InvalidProviderOutput):
                await AIGateway(FixtureProvider(json.dumps(bad))).evaluate(context(6))

    async def test_retry_only_confirmed_not_sent(self):
        provider = FixtureProvider(ProviderNotSent(), '{"question":"Explain a design choice."}')
        await AIGateway(provider).question(context())
        self.assertEqual(len(provider.requests),2)
        provider = FixtureProvider(RuntimeError("private provider detail"))
        with self.assertRaisesRegex(ProviderUnavailable,"^AI provider unavailable$"):
            await AIGateway(provider).question(context())
        self.assertEqual(len(provider.requests),1)

    async def test_retry_limit(self):
        provider = FixtureProvider(ProviderNotSent(), ProviderNotSent())
        with self.assertRaises(ProviderUnavailable):
            await AIGateway(provider).question(context())
        self.assertEqual(len(provider.requests),2)

    async def test_timeout_cancels_cooperative_provider(self):
        class Slow:
            cancelled = False
            calls = 0
            async def generate(self, request):
                self.calls += 1
                try: await asyncio.sleep(10)
                finally: self.cancelled = True
        provider = Slow()
        with self.assertRaisesRegex(ProviderUnavailable,"timed out"):
            await AIGateway(provider,timeout=.01).question(context())
        self.assertTrue(provider.cancelled)
        self.assertEqual(provider.calls,1)

    async def test_bounded_capacity_and_release(self):
        entered, release = asyncio.Event(), asyncio.Event()
        class Blocking:
            async def generate(self, request):
                entered.set()
                await release.wait()
                return '{"question":"Explain a design choice."}'
        gateway = AIGateway(Blocking(),max_in_flight=1)
        task = asyncio.create_task(gateway.question(context()))
        await entered.wait()
        try:
            with self.assertRaisesRegex(ProviderUnavailable,"capacity"):
                await gateway.question(context())
        finally:
            release.set()
            await task
        self.assertEqual((await gateway.question(context())).question,"Explain a design choice.")

    async def test_invalid_settings(self):
        for kwargs in ({"timeout":0},{"timeout":float("inf")},{"max_in_flight":0},{"max_in_flight":True}):
            with self.assertRaises(ValueError):
                AIGateway(FixtureProvider(),**kwargs)
