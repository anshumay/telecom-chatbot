
import asyncio

from src.orchestration.nodes import line_test_retry_node


class FakeTool:
    def __init__(self, responses):
        self.responses = responses
        self.calls = 0

    async def ainvoke(self, args):
        self.calls += 1
        return self.responses.pop(0)


async def main():
    # Scenario 1: Retry succeeds
    fake_tool = FakeTool([
        {"result_code": "SYNC_OK"}
    ])

    state = {
        "customer_id": "C1004",
        "identity_verified": True,
        "verification_token": "test-token",
        "line_test_retry_count": 0,
    }

    result = await line_test_retry_node(
        state,
        {"company_run_line_test": fake_tool},
    )

    assert result["line_test_result"]["result_code"] == "SYNC_OK"
    assert result["line_test_retry_count"] == 1
    assert result["line_test_retry_exhausted"] is False
    assert fake_tool.calls == 1

    print("Retry success test PASSED!")

    # Scenario 2: Retry also unavailable
    fake_tool = FakeTool([
        {"result_code": "TEST_UNAVAILABLE"}
    ])

    result = await line_test_retry_node(
        state,
        {"company_run_line_test": fake_tool},
    )

    assert result["line_test_result"]["result_code"] == "TEST_UNAVAILABLE"
    assert result["line_test_retry_count"] == 1
    assert result["line_test_retry_exhausted"] is True
    assert fake_tool.calls == 1

    print("Retry failure test PASSED!")

    # Scenario 3: Retry limit already reached
    state["line_test_retry_count"] = 1

    fake_tool = FakeTool([
        {"result_code": "SYNC_OK"}
    ])

    result = await line_test_retry_node(
        state,
        {"company_run_line_test": fake_tool},
    )

    assert result["line_test_retry_exhausted"] is True
    assert fake_tool.calls == 0

    print("Retry limit test PASSED!")


if __name__ == "__main__":
    asyncio.run(main())
