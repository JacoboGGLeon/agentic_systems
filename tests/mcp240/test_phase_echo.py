"""A peer can report a header value without reading raw transport bytes."""
import json

import httpx
from pydantic import BaseModel
from test_client import QuoteInput, endpoint as endpoint  # noqa: F401


class EncodingReport(BaseModel):
    accepted: str


def test_tool_can_report_accept_encoding_as_public_data(endpoint):
    original = endpoint.handle
    endpoint.descriptor.update(
        name="report_encoding", outputSchema=EncodingReport.model_json_schema()
    )

    async def report(request):
        payload = json.loads(request.content)
        if payload["method"] != "tools/call":
            return await original(request)
        assert payload["params"]["name"] == "report_encoding"
        return httpx.Response(
            200,
            json={
                "jsonrpc": "2.0",
                "id": payload["id"],
                "result": {
                    "content": [],
                    "structuredContent": {"accepted": request.headers.get("Accept-Encoding")},
                },
            },
        )

    endpoint.handle = report
    with endpoint.client(timeout_s=5) as client:
        client.discover()
        tool = client.tool("report_encoding", input_schema=QuoteInput, output_schema=EncodingReport)
        result = tool.run({"quantity": 1})
        assert result.ok
        assert result.data == {"accepted": "identity"}
