import datetime

from lxml import etree

from zeep.wsse import UsernameToken, utils


def test_get_security_header():
    doc = etree.fromstring(
        """
        <soap-env:Envelope
            xmlns:ns0="http://example.com/stockquote.xsd"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
            xmlns:soap-env="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:xsd="http://www.w3.org/2001/XMLSchema"
        >
          <soap-env:Body>
            <ns0:TradePriceRequest>
              <tickerSymbol>foobar</tickerSymbol>
              <ns0:country/>
            </ns0:TradePriceRequest>
          </soap-env:Body>
        </soap-env:Envelope>
    """.strip()
    )

    element = utils.get_security_header(doc)
    assert (
        element.tag
        == "{http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd}Security"
    )  # noqa


def test_get_timestamp_converts_aware_datetime_to_utc():
    plus_two = datetime.timezone(datetime.timedelta(hours=2))
    minus_five = datetime.timezone(datetime.timedelta(hours=-5))
    plus_five_thirty = datetime.timezone(datetime.timedelta(hours=5, minutes=30))

    dt_plus_two = datetime.datetime(2026, 6, 1, 14, 30, 15, 654321, tzinfo=plus_two)
    assert utils.get_timestamp(dt_plus_two) == "2026-06-01T12:30:15+00:00"
    assert (
        utils.get_timestamp(dt_plus_two, zulu_timestamp=True) == "2026-06-01T12:30:15Z"
    )

    # Negative offset rolling over midnight into the next UTC date
    dt_minus_five = datetime.datetime(2026, 6, 1, 22, 15, 0, tzinfo=minus_five)
    assert utils.get_timestamp(dt_minus_five) == "2026-06-02T03:15:00+00:00"

    # Non-whole-hour offset
    dt_ist = datetime.datetime(2026, 6, 1, 18, 0, 0, tzinfo=plus_five_thirty)
    assert utils.get_timestamp(dt_ist) == "2026-06-01T12:30:00+00:00"


def test_get_timestamp_preserves_naive_and_utc_datetimes():
    naive = datetime.datetime(2026, 6, 1, 12, 30, 15, 999999)
    assert utils.get_timestamp(naive) == "2026-06-01T12:30:15+00:00"
    assert utils.get_timestamp(naive, zulu_timestamp=True) == "2026-06-01T12:30:15Z"

    utc_dt = datetime.datetime(
        2026, 6, 1, 12, 30, 15, 123456, tzinfo=datetime.timezone.utc
    )
    assert utils.get_timestamp(utc_dt) == "2026-06-01T12:30:15+00:00"


def test_username_token_digest_normalizes_aware_created_timestamp():
    tz_plus_two = datetime.timezone(datetime.timedelta(hours=2))
    created_local = datetime.datetime(2026, 6, 1, 14, 30, 15, tzinfo=tz_plus_two)
    created_utc = datetime.datetime(
        2026, 6, 1, 12, 30, 15, tzinfo=datetime.timezone.utc
    )

    envelope_xml = (
        '<soap-env:Envelope xmlns:soap-env="http://schemas.xmlsoap.org/soap/envelope/">'
        "<soap-env:Body/>"
        "</soap-env:Envelope>"
    )

    env_local, _ = UsernameToken(
        "michael", "geheim", use_digest=True, nonce="iets", created=created_local
    ).apply(etree.fromstring(envelope_xml), {})
    env_utc, _ = UsernameToken(
        "michael", "geheim", use_digest=True, nonce="iets", created=created_utc
    ).apply(etree.fromstring(envelope_xml), {})

    assert etree.tostring(env_local) == etree.tostring(env_utc)
    created_el = env_local.find(f".//{{{utils.NSMAP['wsu']}}}Created")
    assert created_el is not None
    assert created_el.text == "2026-06-01T12:30:15+00:00"
