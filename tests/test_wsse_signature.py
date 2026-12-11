import copy
import os
import sys

import pytest
from lxml import etree
from lxml.etree import QName

from tests.utils import load_xml
from zeep import ns, wsse
from zeep.exceptions import SignatureVerificationFailed
from zeep.wsse import signature

try:
    import xmlsec
except ImportError:
    xmlsec = None

KEY_FILE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "cert_valid.pem")
KEY_FILE_PW = os.path.join(
    os.path.dirname(os.path.realpath(__file__)), "cert_valid_pw.pem"
)

SIGNATURE_METHODS_TESTDATA = (
    ("RSA_SHA1", "http://www.w3.org/2000/09/xmldsig#rsa-sha1"),
    ("RSA_SHA256", "http://www.w3.org/2001/04/xmldsig-more#rsa-sha256"),
)

DIGEST_METHODS_TESTDATA = (
    ("SHA1", "http://www.w3.org/2000/09/xmldsig#sha1"),
    ("SHA256", "http://www.w3.org/2001/04/xmlenc#sha256"),
)


skip_if_no_xmlsec = pytest.mark.skipif(
    sys.platform == "win32", reason="does not run on windows"
) and pytest.mark.skipif(xmlsec is None, reason="xmlsec library not installed")


@skip_if_no_xmlsec
@pytest.mark.parametrize("digest_method,expected_digest_href", DIGEST_METHODS_TESTDATA)
@pytest.mark.parametrize(
    "signature_method,expected_signature_href", SIGNATURE_METHODS_TESTDATA
)
def test_sign_timestamp_if_present(
    digest_method,
    signature_method,
    expected_digest_href,
    expected_signature_href,
):
    envelope = load_xml(
        """
        <soap-env:Envelope
            xmlns:ns0="http://example.com/stockquote.xsd"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
            xmlns:soap-env="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:wsu="http://schemas.xmlsoap.org/ws/2003/06/utility"
            xmlns:xsd="http://www.w3.org/2001/XMLSchema">
          <soap-env:Header xmlns:ns0="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd">
            <ns0:Security>
              <wsu:Timestamp xmlns:wsu="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">
                    <wsu:Created>2018-11-18T15:44:27Z</wsu:Created>
                    <wsu:Expires>2018-11-18T15:54:27Z</wsu:Expires>
              </wsu:Timestamp>
            </ns0:Security>
          </soap-env:Header>
          <soap-env:Body>
            <ns0:TradePriceRequest>
              <tickerSymbol>foobar</tickerSymbol>
              <ns0:country/>
            </ns0:TradePriceRequest>
          </soap-env:Body>
        </soap-env:Envelope>
    """
    )

    signature.sign_envelope(
        envelope,
        KEY_FILE,
        KEY_FILE,
        None,
        signature_method=getattr(xmlsec.Transform, signature_method),
        digest_method=getattr(xmlsec.Transform, digest_method),
    )
    signature.verify_envelope(envelope, KEY_FILE)
    digests = envelope.xpath("//ds:DigestMethod", namespaces={"ds": ns.DS})
    assert len(digests)
    for digest in digests:
        assert digest.get("Algorithm") == expected_digest_href
    signatures = envelope.xpath("//ds:SignatureMethod", namespaces={"ds": ns.DS})
    assert len(signatures)
    for sig in signatures:
        assert sig.get("Algorithm") == expected_signature_href


@skip_if_no_xmlsec
@pytest.mark.parametrize("digest_method,expected_digest_href", DIGEST_METHODS_TESTDATA)
@pytest.mark.parametrize(
    "signature_method,expected_signature_href", SIGNATURE_METHODS_TESTDATA
)
def test_sign(
    digest_method, signature_method, expected_digest_href, expected_signature_href
):
    envelope = load_xml(
        """
        <soapenv:Envelope
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
          <soapenv:Header></soapenv:Header>
          <soapenv:Body>
            <tns:Function>
              <tns:Argument>OK</tns:Argument>
            </tns:Function>
          </soapenv:Body>
        </soapenv:Envelope>
    """
    )

    signature.sign_envelope(
        envelope,
        KEY_FILE,
        KEY_FILE,
        signature_method=getattr(xmlsec.Transform, signature_method),
        digest_method=getattr(xmlsec.Transform, digest_method),
    )
    signature.verify_envelope(envelope, KEY_FILE)

    digests = envelope.xpath("//ds:DigestMethod", namespaces={"ds": ns.DS})
    assert len(digests)
    for digest in digests:
        assert digest.get("Algorithm") == expected_digest_href
    signatures = envelope.xpath("//ds:SignatureMethod", namespaces={"ds": ns.DS})
    assert len(signatures)
    for sig in signatures:
        assert sig.get("Algorithm") == expected_signature_href


@skip_if_no_xmlsec
def test_sign_pw():
    envelope = load_xml(
        """
        <soapenv:Envelope
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
          <soapenv:Header></soapenv:Header>
          <soapenv:Body>
            <tns:Function>
              <tns:Argument>OK</tns:Argument>
            </tns:Function>
          </soapenv:Body>
        </soapenv:Envelope>
    """
    )

    signature.sign_envelope(envelope, KEY_FILE_PW, KEY_FILE_PW, "geheim")
    signature.verify_envelope(envelope, KEY_FILE_PW)


@skip_if_no_xmlsec
def test_verify_error():
    envelope = load_xml(
        """
        <soapenv:Envelope
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
          <soapenv:Header></soapenv:Header>
          <soapenv:Body>
            <tns:Function>
              <tns:Argument>OK</tns:Argument>
            </tns:Function>
          </soapenv:Body>
        </soapenv:Envelope>
    """
    )

    signature.sign_envelope(envelope, KEY_FILE, KEY_FILE)
    nsmap = {"tns": "http://tests.python-zeep.org/"}

    for elm in envelope.xpath("//tns:Argument", namespaces=nsmap):
        elm.text = "NOT!"

    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE)


@skip_if_no_xmlsec
def test_signature():
    envelope = load_xml(
        """
        <soapenv:Envelope
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
          <soapenv:Header></soapenv:Header>
          <soapenv:Body>
            <tns:Function>
              <tns:Argument>OK</tns:Argument>
            </tns:Function>
          </soapenv:Body>
        </soapenv:Envelope>
    """
    )

    plugin = wsse.Signature(KEY_FILE_PW, KEY_FILE_PW, "geheim")
    envelope, headers = plugin.apply(envelope, {})
    plugin.verify(envelope)


@skip_if_no_xmlsec
@pytest.mark.parametrize("digest_method,expected_digest_href", DIGEST_METHODS_TESTDATA)
@pytest.mark.parametrize(
    "signature_method,expected_signature_href", SIGNATURE_METHODS_TESTDATA
)
def test_signature_binary(
    digest_method, signature_method, expected_digest_href, expected_signature_href
):
    envelope = load_xml(
        """
        <soapenv:Envelope
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/">
          <soapenv:Header></soapenv:Header>
          <soapenv:Body>
            <tns:Function>
              <tns:Argument>OK</tns:Argument>
            </tns:Function>
          </soapenv:Body>
        </soapenv:Envelope>
    """
    )

    plugin = wsse.BinarySignature(
        KEY_FILE_PW,
        KEY_FILE_PW,
        "geheim",
        signature_method=getattr(xmlsec.Transform, signature_method),
        digest_method=getattr(xmlsec.Transform, digest_method),
    )
    envelope, headers = plugin.apply(envelope, {})
    plugin.verify(envelope)
    # Test the reference
    bintok = envelope.xpath(
        "soapenv:Header/wsse:Security/wsse:BinarySecurityToken",
        namespaces={"soapenv": ns.SOAP_ENV_11, "wsse": ns.WSSE},
    )[0]
    ref = envelope.xpath(
        "soapenv:Header/wsse:Security/ds:Signature/ds:KeyInfo/wsse:SecurityTokenReference"
        "/wsse:Reference",
        namespaces={"soapenv": ns.SOAP_ENV_11, "wsse": ns.WSSE, "ds": ns.DS},
    )[0]
    assert "#" + bintok.attrib[QName(ns.WSU, "Id")] == ref.attrib["URI"]

    digests = envelope.xpath("//ds:DigestMethod", namespaces={"ds": ns.DS})
    assert len(digests)
    for digest in digests:
        assert digest.get("Algorithm") == expected_digest_href
    signatures = envelope.xpath("//ds:SignatureMethod", namespaces={"ds": ns.DS})
    assert len(signatures)
    for sig in signatures:
        assert sig.get("Algorithm") == expected_signature_href


@skip_if_no_xmlsec
def test_verify_rejects_signature_wrapping():
    """An XML signature wrapping attack must not pass verification.

    We sign an envelope whose Body holds ``<trustworthy>Alice</trustworthy>``
    and confirm the signature verifies. An attacker then relocates the original
    (signed) Body - intact, so it still satisfies the signature's Reference by
    its ``wsu:Id`` - into a bogus wrapper, and drops a forged Body holding
    ``<trustworthy>Charlie</trustworthy>`` into the position the application reads.
    ``verify_envelope`` must reject this; the signer only vouched for ``Alice``.

    Roughly, the signed message looks like this (ids/sig abbreviated)::

        <Envelope>
          <Header>
            <Security><Signature>... <Reference URI="#id-BODY"/> ...</Signature></Security>
          </Header>
          <Body wsu:Id="id-BODY"><trustworthy>Alice</trustworthy></Body>   <- signed & read
        </Envelope>

    After the wrapping attack::

        <Envelope>
          <Header>
            <Security><Signature>... <Reference URI="#id-BODY"/> ...</Signature></Security>
            <bogus_element>
              <Body wsu:Id="id-BODY"><trustworthy>Alice</trustworthy></Body> <- signed, ignored
            </bogus_element>
          </Header>
          <Body><trustworthy>Charlie</trustworthy></Body>                   <- read, unsigned
        </Envelope>

    Run with ``pytest -s`` to see the actual before/after XML printed below.
    """
    soap_env = "http://schemas.xmlsoap.org/soap/envelope/"

    envelope = load_xml(
        """
        <soapenv:Envelope
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">
          <soapenv:Header></soapenv:Header>
          <soapenv:Body>
            <tns:trustworthy>Alice</tns:trustworthy>
          </soapenv:Body>
        </soapenv:Envelope>
    """
    )
    signature.sign_envelope(envelope, KEY_FILE, KEY_FILE)

    # The genuine, signed message verifies.
    signature.verify_envelope(envelope, KEY_FILE)

    # Re-parse the serialized bytes, exactly as a recipient receives them off
    # the wire. Use a plain parser, NOT load_xml: load_xml strips whitespace
    # (remove_blank_text), which would alter the signed Body's canonical form
    # and make verification fail for an incidental digest mismatch instead of
    # for the wrapping attack this test is about. It also drops the in-process
    # xmlsec id-table entry that signing leaves on the live document.
    tampered = etree.fromstring(etree.tostring(envelope))

    print("\n----- signed envelope (before tampering) -----")
    print(etree.tostring(tampered, pretty_print=True).decode())

    body = tampered.find(QName(soap_env, "Body"))
    header = tampered.find(QName(soap_env, "Header"))

    # Hide the original, signed Body (still carrying its wsu:Id) inside a bogus
    # element, so the signature still resolves to an untouched element.
    bogus = etree.SubElement(header, "{http://tests.python-zeep.org/}bogus_element")
    bogus.append(copy.deepcopy(body))
    tampered.remove(body)

    # Forge the Body the application will actually read. It has no wsu:Id, so it
    # is covered by no signature at all.
    forged_body = etree.SubElement(tampered, QName(soap_env, "Body"))
    forged_body.append(
        etree.fromstring(
            '<tns:trustworthy xmlns:tns="http://tests.python-zeep.org/">Charlie'
            "</tns:trustworthy>"
        )
    )

    print("----- envelope after wrapping attack -----")
    print(etree.tostring(tampered, pretty_print=True).decode())

    # Sanity: the message the application would process now says "Charlie".
    processed = tampered.xpath(
        "/soapenv:Envelope/soapenv:Body/tns:trustworthy/text()",
        namespaces={"soapenv": soap_env, "tns": "http://tests.python-zeep.org/"},
    )
    assert processed == ["Charlie"]

    # This tampered file should fail signature verification, but currently contiues silently
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(tampered, KEY_FILE)


def _signed_wire_envelope():
    """Sign a simple envelope and re-parse it as a recipient would."""
    envelope = etree.fromstring(
        b'<soapenv:Envelope xmlns:tns="http://tests.python-zeep.org/"'
        b' xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">'
        b"<soapenv:Header/><soapenv:Body><tns:trustworthy>Alice</tns:trustworthy>"
        b"</soapenv:Body></soapenv:Envelope>"
    )
    signature.sign_envelope(envelope, KEY_FILE, KEY_FILE)
    return etree.fromstring(etree.tostring(envelope))


def _forged_body():
    body = etree.Element(QName(ns.SOAP_ENV_11, "Body"))
    etree.SubElement(
        body, "{http://tests.python-zeep.org/}trustworthy"
    ).text = "Charlie"
    return body


@skip_if_no_xmlsec
def test_verify_rejects_multiple_bodies():
    envelope = _signed_wire_envelope()
    envelope.append(_forged_body())
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE)


@skip_if_no_xmlsec
def test_verify_rejects_duplicate_wsu_id():
    envelope = _signed_wire_envelope()
    body = envelope.find(QName(ns.SOAP_ENV_11, "Body"))
    header = envelope.find(QName(ns.SOAP_ENV_11, "Header"))
    wrapper = etree.SubElement(header, "{http://tests.python-zeep.org/}bogus")
    wrapper.append(copy.deepcopy(body))
    body[0].text = "Charlie"
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE)


@skip_if_no_xmlsec
def test_verify_rejects_xml_id_collision():
    envelope = _signed_wire_envelope()
    body = envelope.find(QName(ns.SOAP_ENV_11, "Body"))
    header = envelope.find(QName(ns.SOAP_ENV_11, "Header"))
    body_id = body.get(QName(ns.WSU, "Id"))
    wrapper = etree.SubElement(header, "{http://tests.python-zeep.org/}bogus")
    wrapper.append(copy.deepcopy(body))
    envelope.remove(body)
    forged = _forged_body()
    forged.set("{http://www.w3.org/XML/1998/namespace}id", body_id)
    envelope.append(forged)
    envelope = etree.fromstring(etree.tostring(envelope))
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE)


@skip_if_no_xmlsec
def test_verify_rejects_missing_security_header():
    envelope = _signed_wire_envelope()
    header = envelope.find(QName(ns.SOAP_ENV_11, "Header"))
    for child in list(header):
        header.remove(child)
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE)


TIMESTAMP = QName(ns.WSU, "Timestamp")


def _signed_envelope_with_timestamp():
    """Signed envelope whose wsu:Timestamp is covered by the signature."""
    envelope = etree.fromstring(
        (
            '<soapenv:Envelope xmlns:tns="http://tests.python-zeep.org/"'
            ' xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"'
            ' xmlns:wsse="%s" xmlns:wsu="%s">'
            "<soapenv:Header><wsse:Security><wsu:Timestamp>"
            "<wsu:Created>2026-12-11T10:00:00Z</wsu:Created>"
            "<wsu:Expires>2026-12-11T10:05:00Z</wsu:Expires>"
            "</wsu:Timestamp></wsse:Security></soapenv:Header>"
            "<soapenv:Body><tns:trustworthy>Alice</tns:trustworthy>"
            "</soapenv:Body></soapenv:Envelope>"
        )
        % (ns.WSSE, ns.WSU)
    )
    signature.sign_envelope(envelope, KEY_FILE, KEY_FILE)
    return etree.fromstring(etree.tostring(envelope))


def _add_unsigned_timestamp(envelope):
    security = envelope.find(QName(ns.SOAP_ENV_11, "Header")).find(
        QName(ns.WSSE, "Security")
    )
    timestamp = etree.SubElement(security, TIMESTAMP)
    etree.SubElement(timestamp, QName(ns.WSU, "Created")).text = "2026-12-11T10:00:00Z"
    return envelope


@skip_if_no_xmlsec
def test_verify_unsigned_timestamp_allowed_by_default():
    envelope = _add_unsigned_timestamp(_signed_wire_envelope())
    signature.verify_envelope(envelope, KEY_FILE)


@skip_if_no_xmlsec
@pytest.mark.parametrize("name", [TIMESTAMP, TIMESTAMP.text])
def test_verify_required_signed_accepts_signed_element(name):
    envelope = _signed_envelope_with_timestamp()
    signature.verify_envelope(envelope, KEY_FILE, required_signed=[name])


@skip_if_no_xmlsec
def test_verify_required_signed_rejects_unsigned_element():
    envelope = _add_unsigned_timestamp(_signed_wire_envelope())
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE, required_signed=[TIMESTAMP])


@skip_if_no_xmlsec
def test_verify_required_signed_rejects_missing_element():
    envelope = _signed_wire_envelope()
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE, required_signed=[TIMESTAMP])


@skip_if_no_xmlsec
def test_verify_required_signed_rejects_extra_unsigned_copy():
    # The signed Timestamp is still there, but an unsigned one is added too.
    envelope = _add_unsigned_timestamp(_signed_envelope_with_timestamp())
    signature.verify_envelope(envelope, KEY_FILE)
    with pytest.raises(SignatureVerificationFailed):
        signature.verify_envelope(envelope, KEY_FILE, required_signed=[TIMESTAMP])


@skip_if_no_xmlsec
def test_signature_plugin_required_signed():
    envelope = _add_unsigned_timestamp(_signed_wire_envelope())
    wsse.Signature(KEY_FILE, KEY_FILE).verify(copy.deepcopy(envelope))
    plugin = wsse.Signature(KEY_FILE, KEY_FILE, required_signed=[TIMESTAMP])
    with pytest.raises(SignatureVerificationFailed):
        plugin.verify(envelope)
