import asyncio

import pytest
from pretend import stub

from zeep import AsyncClient
from zeep.transports import AsyncTransport


@pytest.mark.requests
@pytest.mark.asyncio
async def test_context_manager():
    async with AsyncClient("tests/wsdl_files/soap.wsdl") as async_client:
        assert async_client


@pytest.mark.requests
@pytest.mark.asyncio
async def test_extra_http_headers_not_shared_between_tasks():
    requests = {}
    received = asyncio.Event()
    release = asyncio.Event()

    class Transport(AsyncTransport):
        async def post_xml(self, address, envelope, headers):
            symbol = envelope.findtext(".//{*}tickerSymbol")
            requests[symbol] = headers.get("Authorization")
            if symbol == "with-token":
                received.set()
                await release.wait()
            return stub(
                status_code=200,
                headers={},
                encoding="utf-8",
                content=b"""
                    <soapenv:Envelope
                        xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
                        xmlns:stoc="http://example.com/stockquote.xsd">
                      <soapenv:Body>
                        <stoc:TradePrice><price>1.5</price></stoc:TradePrice>
                      </soapenv:Body>
                    </soapenv:Envelope>
                """.strip(),
            )

    async with AsyncClient(
        "tests/wsdl_files/soap.wsdl", transport=Transport()
    ) as client:

        async def call_with_token():
            with client.settings(extra_http_headers={"Authorization": "Bearer A"}):
                await client.service.GetLastTradePrice("with-token")

        task = asyncio.create_task(call_with_token())
        try:
            await asyncio.wait_for(received.wait(), 5)
            await client.service.GetLastTradePrice("overlapping")
        finally:
            release.set()
            await task
        await client.service.GetLastTradePrice("afterwards")

    assert requests == {
        "with-token": "Bearer A",
        "overlapping": None,
        "afterwards": None,
    }
