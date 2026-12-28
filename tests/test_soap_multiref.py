import io

import pytest
from lxml import etree
from pretend import stub

from zeep import Client, Settings
from zeep.exceptions import XMLParseError
from zeep.transports import Transport
from zeep.wsdl.messages import multiref
from zeep.wsdl.messages.multiref import process_multiref


@pytest.mark.requests
def test_parse_multiref_soap_response():
    wsdl_file = io.StringIO(
        """
        <?xml version="1.0"?>
        <wsdl:definitions
          xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
          xmlns:xsd="http://www.w3.org/2001/XMLSchema"
          xmlns:tns="http://tests.python-zeep.org/"
          xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
          xmlns:wsdlsoap="http://schemas.xmlsoap.org/wsdl/soap/"
          targetNamespace="http://tests.python-zeep.org/">

          <wsdl:types>
            <xsd:schema
                targetNamespace="http://tests.python-zeep.org/"
                xmlns:tns="http://tests.python-zeep.org/"
                elementFormDefault="qualified">
              <xsd:element name="input" type="xsd:string"/>

              <xsd:element name="output">
                <xsd:complexType>
                  <xsd:sequence>
                    <xsd:element name="item_1" type="tns:type_1"/>
                    <xsd:element name="item_2" type="tns:type_2"/>
                  </xsd:sequence>
                </xsd:complexType>
             </xsd:element>

              <xsd:complexType name="type_1">
                <xsd:sequence>
                  <xsd:element name="subitem_1" type="xsd:string"/>
                  <xsd:element name="subitem_2" type="xsd:string"/>
                </xsd:sequence>
              </xsd:complexType>
              <xsd:complexType name="type_2">
                <xsd:sequence>
                  <xsd:element name="subitem_1" type="tns:type_1"/>
                  <xsd:element name="subitem_2" type="xsd:string"/>
                </xsd:sequence>
              </xsd:complexType>
            </xsd:schema>
          </wsdl:types>

          <wsdl:message name="TestOperationRequest">
            <wsdl:part name="response" element="tns:input"/>
          </wsdl:message>

          <wsdl:message name="TestOperationResponse">
            <wsdl:part name="response" element="tns:output"/>
          </wsdl:message>

          <wsdl:portType name="TestPortType">
            <wsdl:operation name="TestOperation">
              <wsdl:input message="TestOperationRequest"/>
              <wsdl:output message="TestOperationResponse"/>
            </wsdl:operation>
          </wsdl:portType>

          <wsdl:binding name="TestBinding" type="tns:TestPortType">
            <soap:binding style="rpc" transport="http://schemas.xmlsoap.org/soap/http"/>
            <wsdl:operation name="TestOperation">
              <soap:operation soapAction=""/>
              <wsdl:input name="TestOperationRequest">
                <soap:body use="encoded"
                           encodingStyle="http://schemas.xmlsoap.org/soap/encoding/" />
              </wsdl:input>
              <wsdl:output name="TestOperationResponse">
                <soap:body use="encoded"
                           encodingStyle="http://schemas.xmlsoap.org/soap/encoding/" />
              </wsdl:output>
            </wsdl:operation>
          </wsdl:binding>
          <wsdl:service name="TestService">
            <wsdl:documentation>Test service</wsdl:documentation>
            <wsdl:port name="TestPortType" binding="tns:TestBinding">
              <soap:address location="http://tests.python-zeep.org/test"/>
            </wsdl:port>
          </wsdl:service>
        </wsdl:definitions>
    """.strip()
    )  # noqa

    content = """
        <?xml version="1.0"?>
        <soapenv:Envelope
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
           <soapenv:Body>
              <tns:TestOperationResponse>
                <tns:output>
                  <tns:item_1 href="#id0"/>
                  <tns:item_2>
                    <tns:subitem_1>
                      <tns:subitem_1>foo</tns:subitem_1>
                      <tns:subitem_2>bar</tns:subitem_2>
                    </tns:subitem_1>
                  <tns:subitem_2>bar</tns:subitem_2>
                  </tns:item_2>
                </tns:output>
              </tns:TestOperationResponse>

              <multiRef id="id0">
                <tns:subitem_1>foo</tns:subitem_1>
                <tns:subitem_2>bar</tns:subitem_2>
              </multiRef>
           </soapenv:Body>
        </soapenv:Envelope>
    """.strip()

    client = Client(wsdl_file, transport=Transport())
    response = stub(status_code=200, headers={}, content=content)

    operation = client.service._binding._operations["TestOperation"]
    result = client.service._binding.process_reply(client, operation, response)

    assert result.item_1.subitem_1 == "foo"
    assert result.item_1.subitem_2 == "bar"
    assert result.item_2.subitem_1.subitem_1 == "foo"
    assert result.item_2.subitem_1.subitem_2 == "bar"
    assert result.item_2.subitem_2 == "bar"


@pytest.mark.requests
def test_parse_multiref_soap_response_child():
    wsdl_file = io.StringIO(
        """
        <?xml version="1.0"?>
        <wsdl:definitions
          xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/"
          xmlns:xsd="http://www.w3.org/2001/XMLSchema"
          xmlns:tns="http://tests.python-zeep.org/"
          xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
          xmlns:wsdlsoap="http://schemas.xmlsoap.org/wsdl/soap/"
          targetNamespace="http://tests.python-zeep.org/">

          <wsdl:types>
            <xsd:schema
                targetNamespace="http://tests.python-zeep.org/"
                xmlns:tns="http://tests.python-zeep.org/"
                elementFormDefault="qualified">
              <xsd:element name="input" type="xsd:string"/>

              <xsd:element name="output">
                <xsd:complexType>
                  <xsd:sequence>
                    <xsd:element name="item_1" type="tns:type_1"/>
                    <xsd:element name="item_2" type="tns:type_2"/>
                  </xsd:sequence>
                </xsd:complexType>
             </xsd:element>

              <xsd:complexType name="type_1">
                <xsd:sequence>
                  <xsd:element name="subitem_1" type="xsd:string"/>
                  <xsd:element name="subitem_2" type="xsd:string"/>
                  <xsd:element name="subitem_3" type="tns:type_3"/>
                </xsd:sequence>
              </xsd:complexType>
              <xsd:complexType name="type_2">
                <xsd:sequence>
                  <xsd:element name="subitem_1" type="tns:type_1"/>
                  <xsd:element name="subitem_2" type="xsd:string"/>
                </xsd:sequence>
              </xsd:complexType>
              <xsd:complexType name="type_3" nillable="true">
                <xsd:sequence>
                </xsd:sequence>
              </xsd:complexType>
            </xsd:schema>
          </wsdl:types>

          <wsdl:message name="TestOperationRequest">
            <wsdl:part name="response" element="tns:input"/>
          </wsdl:message>

          <wsdl:message name="TestOperationResponse">
            <wsdl:part name="response" element="tns:output"/>
          </wsdl:message>

          <wsdl:portType name="TestPortType">
            <wsdl:operation name="TestOperation">
              <wsdl:input message="TestOperationRequest"/>
              <wsdl:output message="TestOperationResponse"/>
            </wsdl:operation>
          </wsdl:portType>

          <wsdl:binding name="TestBinding" type="tns:TestPortType">
            <soap:binding style="rpc" transport="http://schemas.xmlsoap.org/soap/http"/>
            <wsdl:operation name="TestOperation">
              <soap:operation soapAction=""/>
              <wsdl:input name="TestOperationRequest">
                <soap:body use="encoded" encodingStyle="http://schemas.xmlsoap.org/soap/encoding/" />
              </wsdl:input>
              <wsdl:output name="TestOperationResponse">
                <soap:body use="encoded" encodingStyle="http://schemas.xmlsoap.org/soap/encoding/" />
              </wsdl:output>
            </wsdl:operation>
          </wsdl:binding>
          <wsdl:service name="TestService">
            <wsdl:documentation>Test service</wsdl:documentation>
            <wsdl:port name="TestPortType" binding="tns:TestBinding">
              <soap:address location="http://tests.python-zeep.org/test"/>
            </wsdl:port>
          </wsdl:service>
        </wsdl:definitions>
    """.strip()
    )  # noqa

    content = """
        <?xml version="1.0"?>
        <soapenv:Envelope
            xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
            xmlns:tns="http://tests.python-zeep.org/"
            xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
           <soapenv:Body>
              <tns:TestOperationResponse>
                <tns:output>
                  <tns:item_1 href="#id0"/>
                  <tns:item_2>
                    <tns:subitem_1>
                      <tns:subitem_1>foo</tns:subitem_1>
                      <tns:subitem_2>bar</tns:subitem_2>
                    </tns:subitem_1>
                  <tns:subitem_2>bar</tns:subitem_2>
                  </tns:item_2>
                </tns:output>
              </tns:TestOperationResponse>

              <multiRef id="id0">
                <tns:subitem_1>foo</tns:subitem_1>
                <tns:subitem_2>bar</tns:subitem_2>
                <tns:subitem_3 xmlns:tns2="http://tests.python-zeep.org/" xsi:type="tns2:type_3"></tns:subitem_3>
              </multiRef>
           </soapenv:Body>
        </soapenv:Envelope>
    """.strip()  # noqa

    client = Client(wsdl_file, transport=Transport())
    response = stub(status_code=200, headers={}, content=content)

    operation = client.service._binding._operations["TestOperation"]
    result = client.service._binding.process_reply(client, operation, response)

    assert result.item_1.subitem_1 == "foo"
    assert result.item_1.subitem_2 == "bar"
    assert result.item_2.subitem_1.subitem_1 == "foo"
    assert result.item_2.subitem_1.subitem_2 == "bar"
    assert result.item_2.subitem_2 == "bar"


def _nested_multiref(levels):
    """Every level references the next level twice, so the size is 2^levels"""
    items = "".join(
        f'<m id="v{i}"><a href="#v{i + 1}"/><b href="#v{i + 1}"/></m>'
        for i in range(levels)
    )
    return f'<resp><x href="#v0"/></resp>{items}<m id="v{levels}">leaf</m>'


def _body(content):
    return etree.fromstring(f"<Body>{content}</Body>")


@pytest.mark.parametrize(
    "content",
    [
        '<resp><x href="#a"/></resp><m id="a"><y href="#a"/></m>',
        '<resp><x href="#a"/></resp>'
        '<m id="a"><y href="#b"/></m><m id="b"><y href="#a"/></m>',
        '<m id="a"><y href="#b"/></m><m id="b"><y href="#a"/></m>'
        '<resp><x href="#a"/></resp>',
    ],
)
def test_multiref_circular_reference(content):
    with pytest.raises(XMLParseError, match="Circular multiref"):
        process_multiref(_body(content))


def test_multiref_shared_reference():
    body = _body(
        '<resp><x href="#a"/><y href="#a"/></resp>'
        '<m id="a"><z href="#b"/><z href="#b"/></m><m id="b">foo</m>'
    )
    process_multiref(body)

    assert [elm.tag for elm in body] == ["resp"]
    assert body.xpath("resp/*/z/text()") == ["foo"] * 4


def test_multiref_exponential_expansion():
    with pytest.raises(XMLParseError, match="too much data"):
        process_multiref(_body(_nested_multiref(30)))


def test_multiref_text_expansion():
    refs = '<x href="#a"/>' * 1000
    text = "x" * 100_000
    with pytest.raises(XMLParseError, match="too much data"):
        process_multiref(_body(f'<resp>{refs}</resp><m id="a">{text}</m>'))


def test_multiref_attribute_expansion():
    # Prefixes in attribute values are temporarily replaced by the namespace
    attrs = " ".join(f'a{i}="p:x"' for i in range(1000))
    content = (
        f'<resp><x href="#a"/></resp><m xmlns:p="{"n" * 100_000}" id="a" {attrs}/>'
    )
    with pytest.raises(XMLParseError, match="too much data"):
        process_multiref(_body(content))


@pytest.mark.parametrize(
    "content",
    [
        '<m xmlns:p="{ns}" id="a">x</m>',
        '<m id="a"><c xmlns:p="{ns}">x</c></m>',
    ],
)
def test_multiref_namespace_expansion(content):
    refs = '<x href="#a"/>' * 1000
    content = content.format(ns="n" * 100_000)
    with pytest.raises(XMLParseError, match="too much data"):
        process_multiref(_body(f"<resp>{refs}</resp>{content}"))


def test_multiref_large_array(monkeypatch):
    # Without shared references the limit scales with the size of the message
    monkeypatch.setattr(multiref, "MIN_EXPANSION_LIMIT", 0)
    count = 1000
    refs = "".join(f'<item href="#o{i}"/>' for i in range(count))
    items = "".join(f'<m id="o{i}">{"<f>x</f>" * 10}</m>' for i in range(count))
    body = _body(f"<resp>{refs}</resp>{items}")
    process_multiref(body)

    assert len(body) == 1
    assert len(body.findall("resp/item/f")) == count * 10


def test_multiref_many_shared_references():
    refs = '<item href="#a"/>' * 3000
    body = _body(f'<resp>{refs}</resp><m id="a">{"<f>x</f>" * 50}</m>')
    process_multiref(body)

    assert len(body.findall("resp/item/f")) == 3000 * 50


def _chain(length):
    items = "".join(f'<m id="o{i}"><n href="#o{i + 1}"/></m>' for i in range(length))
    return f'<resp><n href="#o0"/></resp>{items}<m id="o{length}">last</m>'


def test_multiref_long_chain():
    body = _body(_chain(400))
    process_multiref(body)
    assert body.xpath("string(resp)") == "last"


def test_multiref_too_deep():
    with pytest.raises(XMLParseError, match="nested too deeply"):
        process_multiref(_body(_chain(5000)))


def test_multiref_huge_tree(monkeypatch):
    monkeypatch.setattr(multiref, "MIN_EXPANSION_LIMIT", 0)
    content = _nested_multiref(10)

    with pytest.raises(XMLParseError, match="too much data"):
        process_multiref(_body(content))

    body = _body(content)
    process_multiref(body, huge_tree=True)
    assert body.xpath("string(resp)") == "leaf" * 2**10


def test_multiref_limit_uses_settings(monkeypatch):
    monkeypatch.setattr(multiref, "MIN_EXPANSION_LIMIT", 0)
    wsdl = """
        <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
          xmlns:tns="http://tests.python-zeep.org/"
          xmlns:xsd="http://www.w3.org/2001/XMLSchema"
          xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
          targetNamespace="http://tests.python-zeep.org/">
          <types>
            <xsd:schema targetNamespace="http://tests.python-zeep.org/">
              <xsd:complexType name="Any">
                <xsd:sequence>
                  <xsd:any processContents="skip" maxOccurs="unbounded"/>
                </xsd:sequence>
              </xsd:complexType>
            </xsd:schema>
          </types>
          <message name="Request"/>
          <message name="Response"><part name="x" type="tns:Any"/></message>
          <portType name="PortType">
            <operation name="Operation">
              <input message="tns:Request"/>
              <output message="tns:Response"/>
            </operation>
          </portType>
          <binding name="Binding" type="tns:PortType">
            <soap:binding style="rpc"
              transport="http://schemas.xmlsoap.org/soap/http"/>
            <operation name="Operation">
              <soap:operation soapAction=""/>
              <input><soap:body use="literal"/></input>
              <output><soap:body use="literal"/></output>
            </operation>
          </binding>
          <service name="Service">
            <port name="Port" binding="tns:Binding">
              <soap:address location="http://tests.python-zeep.org/"/>
            </port>
          </service>
        </definitions>
    """.strip()
    content = f"""
        <soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body>{_nested_multiref(10)}</soap:Body>
        </soap:Envelope>
    """.strip().encode()
    response = stub(status_code=200, headers={}, content=content)

    client = Client(io.StringIO(wsdl), transport=Transport(), settings=Settings())
    binding = client.service._binding
    operation = binding._operations["Operation"]

    with pytest.raises(XMLParseError, match="too much data"):
        binding.process_reply(client, operation, response)

    with client.settings(xml_huge_tree=True):
        assert binding.process_reply(client, operation, response) is not None
