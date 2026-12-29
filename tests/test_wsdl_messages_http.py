from io import StringIO

import pytest

from tests.utils import assert_nodes_equal, load_xml
from zeep.exceptions import DTDForbidden, EntitiesForbidden
from zeep.settings import Settings
from zeep.wsdl import wsdl


##
# URLEncoded Message
#
def test_urlencoded_serialize():
    wsdl_content = StringIO(
        """
    <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                 xmlns:tns="http://tests.python-zeep.org/tns"
                 xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                 xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
                 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                 targetNamespace="http://tests.python-zeep.org/tns">

      <message name="Input">
        <part name="arg1" type="xsd:string"/>
        <part name="arg2" type="xsd:string"/>
      </message>
      <message name="Output">
        <part name="Body" type="xsd:string"/>
      </message>

      <portType name="TestPortType">
        <operation name="TestOperation">
          <input message="Input"/>
          <output message="Output"/>
        </operation>
      </portType>

      <binding name="TestBinding" type="tns:TestPortType">
        <http:binding verb="POST"/>
        <operation name="TestOperation">
          <http:operation location="test-operation"/>
          <input>
            <http:urlEncoded/>
          </input>
          <output>
            <mime:mimeXml part="Body"/>
          </output>
        </operation>
      </binding>
    </definitions>
    """.strip()
    )

    root = wsdl.Document(wsdl_content, None)

    binding = root.bindings["{http://tests.python-zeep.org/tns}TestBinding"]
    operation = binding.get("TestOperation")

    assert (
        operation.input.body.signature(schema=root.types)
        == "TestOperation(arg1: xsd:string, arg2: xsd:string)"
    )
    assert (
        operation.input.signature(as_output=False)
        == "arg1: xsd:string, arg2: xsd:string"
    )

    assert (
        operation.output.body.signature(schema=root.types)
        == "TestOperation(Body: xsd:string)"
    )
    assert operation.output.signature(as_output=True) == "xsd:string"

    serialized = operation.input.serialize(arg1="ah1", arg2="ah2")
    assert serialized.headers == {"Content-Type": "text/xml; charset=utf-8"}
    assert serialized.path == "test-operation"
    assert serialized.content == {"arg1": "ah1", "arg2": "ah2"}


##
# URLReplacement Message
#
def test_urlreplacement_serialize():
    wsdl_content = StringIO(
        """
    <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                 xmlns:tns="http://tests.python-zeep.org/tns"
                 xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                 xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
                 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                 targetNamespace="http://tests.python-zeep.org/tns">

      <message name="Input">
        <part name="arg1" type="xsd:string"/>
        <part name="arg2" type="xsd:string"/>
      </message>
      <message name="Output">
        <part name="Body" type="xsd:string"/>
      </message>

      <portType name="TestPortType">
        <operation name="TestOperation">
          <input message="Input"/>
          <output message="Output"/>
        </operation>
      </portType>

      <binding name="TestBinding" type="tns:TestPortType">
        <http:binding verb="POST"/>
        <operation name="TestOperation">
          <http:operation location="test-operation/(arg1)/(arg2)/"/>
          <input>
            <http:urlReplacement/>
          </input>
          <output>
            <mime:mimeXml part="Body"/>
          </output>
        </operation>
      </binding>
    </definitions>
    """.strip()
    )

    root = wsdl.Document(wsdl_content, None)

    binding = root.bindings["{http://tests.python-zeep.org/tns}TestBinding"]
    operation = binding.get("TestOperation")

    assert (
        operation.input.body.signature(schema=root.types)
        == "TestOperation(arg1: xsd:string, arg2: xsd:string)"
    )
    assert (
        operation.input.signature(as_output=False)
        == "arg1: xsd:string, arg2: xsd:string"
    )

    assert (
        operation.output.body.signature(schema=root.types)
        == "TestOperation(Body: xsd:string)"
    )
    assert operation.output.signature(as_output=True) == "xsd:string"

    serialized = operation.input.serialize(arg1="ah1", arg2="ah2")
    assert serialized.headers == {"Content-Type": "text/xml; charset=utf-8"}
    assert serialized.path == "test-operation/ah1/ah2/"
    assert serialized.content == ""


##
# MimeContent Message
#
def test_mime_content_serialize_form_urlencoded():
    wsdl_content = StringIO(
        """
    <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                 xmlns:tns="http://tests.python-zeep.org/tns"
                 xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                 xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
                 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                 targetNamespace="http://tests.python-zeep.org/tns">

      <message name="Input">
        <part name="arg1" type="xsd:string"/>
        <part name="arg2" type="xsd:string"/>
      </message>
      <message name="Output">
        <part name="Body" type="xsd:string"/>
      </message>

      <portType name="TestPortType">
        <operation name="TestOperation">
          <input message="Input"/>
          <output message="Output"/>
        </operation>
      </portType>

      <binding name="TestBinding" type="tns:TestPortType">
        <http:binding verb="POST"/>
        <operation name="TestOperation">
          <http:operation location="test-operation"/>
          <input>
            <mime:content type="application/x-www-form-urlencoded"/>
          </input>
          <output>
            <mime:mimeXml part="Body"/>
          </output>
        </operation>
      </binding>
    </definitions>
    """.strip()
    )

    root = wsdl.Document(wsdl_content, None)

    binding = root.bindings["{http://tests.python-zeep.org/tns}TestBinding"]
    operation = binding.get("TestOperation")

    assert (
        operation.input.body.signature(schema=root.types)
        == "TestOperation(arg1: xsd:string, arg2: xsd:string)"
    )
    assert (
        operation.input.signature(as_output=False)
        == "arg1: xsd:string, arg2: xsd:string"
    )

    assert (
        operation.output.body.signature(schema=root.types)
        == "TestOperation(Body: xsd:string)"
    )
    assert operation.output.signature(as_output=True) == "xsd:string"

    serialized = operation.input.serialize(arg1="ah1", arg2="ah2")
    assert serialized.headers == {"Content-Type": "application/x-www-form-urlencoded"}
    assert serialized.path == "test-operation"
    assert serialized.content == "arg1=ah1&arg2=ah2"


def test_mime_content_serialize_text_xml():
    wsdl_content = StringIO(
        """
    <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                 xmlns:tns="http://tests.python-zeep.org/tns"
                 xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                 xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
                 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                 targetNamespace="http://tests.python-zeep.org/tns">

      <message name="Input">
        <part name="arg1" type="xsd:string"/>
        <part name="arg2" type="xsd:string"/>
      </message>
      <message name="Output">
        <part name="Body" type="xsd:string"/>
      </message>

      <portType name="TestPortType">
        <operation name="TestOperation">
          <input message="Input"/>
          <output message="Output"/>
        </operation>
      </portType>

      <binding name="TestBinding" type="tns:TestPortType">
        <http:binding verb="POST"/>
        <operation name="TestOperation">
          <http:operation location="test-operation"/>
          <input>
            <mime:content type="text/xml"/>
          </input>
          <output>
            <mime:mimeXml part="Body"/>
          </output>
        </operation>
      </binding>
    </definitions>
    """.strip()
    )

    root = wsdl.Document(wsdl_content, None)

    binding = root.bindings["{http://tests.python-zeep.org/tns}TestBinding"]
    operation = binding.get("TestOperation")

    assert (
        operation.input.body.signature(schema=root.types)
        == "TestOperation(arg1: xsd:string, arg2: xsd:string)"
    )
    assert (
        operation.input.signature(as_output=False)
        == "arg1: xsd:string, arg2: xsd:string"
    )

    assert (
        operation.output.body.signature(schema=root.types)
        == "TestOperation(Body: xsd:string)"
    )
    assert operation.output.signature(as_output=True) == "xsd:string"

    serialized = operation.input.serialize(arg1="ah1", arg2="ah2")
    assert serialized.headers == {"Content-Type": "text/xml"}
    assert serialized.path == "test-operation"
    assert_nodes_equal(
        load_xml(serialized.content),
        load_xml("<TestOperation><arg1>ah1</arg1><arg2>ah2</arg2></TestOperation>"),
    )


def test_mime_content_no_parts():
    wsdl_content = StringIO(
        """
    <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                 xmlns:tns="http://tests.python-zeep.org/tns"
                 xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                 xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
                 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                 targetNamespace="http://tests.python-zeep.org/tns">

      <message name="Input"/>
      <message name="Output">
        <part name="Body" type="xsd:string"/>
      </message>

      <portType name="TestPortType">
        <operation name="TestOperation">
          <input message="Input"/>
          <output message="Output"/>
        </operation>
      </portType>

      <binding name="TestBinding" type="tns:TestPortType">
        <http:binding verb="POST"/>
        <operation name="TestOperation">
          <http:operation location="/test-operation"/>
          <input>
            <mime:content type="application/x-www-form-urlencoded"/>
          </input>
          <output>
            <mime:mimeXml part="Body"/>
          </output>
        </operation>
      </binding>
    </definitions>
    """.strip()
    )

    root = wsdl.Document(wsdl_content, None)

    binding = root.bindings["{http://tests.python-zeep.org/tns}TestBinding"]
    operation = binding.get("TestOperation")

    assert operation.input.signature() == ""

    serialized = operation.input.serialize()
    assert serialized.content == ""


def test_mime_xml_deserialize():
    wsdl_content = StringIO(
        """
    <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                 xmlns:tns="http://tests.python-zeep.org/tns"
                 xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                 xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
                 xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                 targetNamespace="http://tests.python-zeep.org/tns">
      <types>
        <xsd:schema
            xmlns:xsd="http://www.w3.org/2001/XMLSchema"
            xmlns:tns="http://tests.python-zeep.org/tns"
            targetNamespace="http://tests.python-zeep.org/tns"
                elementFormDefault="qualified">
          <xsd:element name="response">
            <xsd:complexType>
              <xsd:sequence>
                <xsd:element name="item_1" type="xsd:string"/>
                <xsd:element name="item_2" type="xsd:string"/>
              </xsd:sequence>
            </xsd:complexType>
          </xsd:element>
        </xsd:schema>
      </types>

      <message name="Input">
        <part name="arg1" type="xsd:string"/>
        <part name="arg2" type="xsd:string"/>
      </message>
      <message name="Output">
        <part name="Body" element="tns:response"/>
      </message>

      <portType name="TestPortType">
        <operation name="TestOperation">
          <input message="Input"/>
          <output message="Output"/>
        </operation>
      </portType>

      <binding name="TestBinding" type="tns:TestPortType">
        <http:binding verb="POST"/>
        <operation name="TestOperation">
          <http:operation location="/test-operation"/>
          <input>
            <mime:content type="application/x-www-form-urlencoded"/>
          </input>
          <output>
            <mime:mimeXml part="Body"/>
          </output>
        </operation>
      </binding>
    </definitions>
    """.strip()
    )

    root = wsdl.Document(wsdl_content, None)

    binding = root.bindings["{http://tests.python-zeep.org/tns}TestBinding"]
    operation = binding.get("TestOperation")

    assert operation.input.signature() == "arg1: xsd:string, arg2: xsd:string"
    assert operation.output.signature(as_output=True) == (
        "item_1: xsd:string, item_2: xsd:string"
    )

    node = """
        <response xmlns="http://tests.python-zeep.org/tns">
          <item_1>foo</item_1>
          <item_2>bar</item_2>
        </response>
    """.strip()

    serialized = operation.output.deserialize(node)
    assert serialized.item_1 == "foo"
    assert serialized.item_2 == "bar"


@pytest.mark.parametrize(
    "output", ['<mime:mimeXml part="Body"/>', '<mime:content type="text/xml"/>']
)
@pytest.mark.parametrize(
    "settings, exception",
    [
        (Settings(), EntitiesForbidden),
        (Settings(forbid_dtd=True), DTDForbidden),
        (Settings(forbid_entities=False), None),
    ],
)
def test_mime_deserialize_external_entity(tmp_path, output, settings, exception):
    secret = tmp_path / "secret.txt"
    secret.write_text("secret")

    part = 'element="tns:value"' if "mimeXml" in output else 'type="xsd:string"'
    root = wsdl.Document(
        StringIO(
            f"""
            <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                         xmlns:tns="http://tests.python-zeep.org/tns"
                         xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                         xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                         xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                         targetNamespace="http://tests.python-zeep.org/tns">
              <types>
                <xsd:schema targetNamespace="http://tests.python-zeep.org/tns">
                  <xsd:element name="value" type="xsd:string"/>
                </xsd:schema>
              </types>
              <message name="Input"/>
              <message name="Output"><part name="Body" {part}/></message>
              <portType name="TestPortType">
                <operation name="TestOperation">
                  <input message="tns:Input"/>
                  <output message="tns:Output"/>
                </operation>
              </portType>
              <binding name="TestBinding" type="tns:TestPortType">
                <http:binding verb="GET"/>
                <operation name="TestOperation">
                  <http:operation location="test-operation"/>
                  <input><http:urlEncoded/></input>
                  <output>{output}</output>
                </operation>
              </binding>
            </definitions>
            """
        ),
        None,
        settings=settings,
    )
    binding = root.bindings["{http://tests.python-zeep.org/tns}TestBinding"]
    operation = binding.get("TestOperation")
    response = f"""
        <!DOCTYPE x [<!ENTITY xxe SYSTEM "{secret.as_uri()}">]>
        <tns:value xmlns:tns="http://tests.python-zeep.org/tns">&xxe;</tns:value>
    """.strip().encode()

    if exception:
        with pytest.raises(exception):
            operation.process_reply(response)
    else:
        assert "secret" not in str(operation.process_reply(response))


@pytest.mark.parametrize(
    "binding",
    ['<mime:mimeXml part="Body"/>', '<mime:content type="text/xml" part="Body"/>'],
)
@pytest.mark.parametrize(
    "first, body",
    [
        ('element="tns:label"', 'element="tns:count"'),
        ('type="xsd:string"', 'type="xsd:int"'),
    ],
)
def test_mime_reply_uses_named_part(binding, first, body):
    document = wsdl.Document(
        StringIO(
            f"""
            <definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
                xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
                xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
                xmlns:xsd="http://www.w3.org/2001/XMLSchema"
                xmlns:tns="urn:test" targetNamespace="urn:test">
              <types>
                <xsd:schema targetNamespace="urn:test">
                  <xsd:element name="label" type="xsd:string"/>
                  <xsd:element name="count" type="xsd:int"/>
                </xsd:schema>
              </types>
              <message name="Input"/>
              <message name="Output">
                <part name="Label" {first}/>
                <part name="Body" {body}/>
              </message>
              <portType name="Port">
                <operation name="Count">
                  <input message="tns:Input"/>
                  <output message="tns:Output"/>
                </operation>
              </portType>
              <binding name="Binding" type="tns:Port">
                <http:binding verb="GET"/>
                <operation name="Count">
                  <http:operation location="/count"/>
                  <input><http:urlEncoded/></input>
                  <output>{binding}</output>
                </operation>
              </binding>
            </definitions>
            """
        ),
        None,
    )
    operation = document.bindings["{urn:test}Binding"].get("Count")
    assert operation.process_reply(b'<count xmlns="urn:test">42</count>') == 42


def test_mime_multipart_parse():
    load_xml(
        """
        <output
            xmlns="http://schemas.xmlsoap.org/wsdl/"
            xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
            xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/">
          <mime:multipartRelated>
              <mime:part>
                  <soap:body parts="body" use="literal"/>
              </mime:part>
              <mime:part>
                  <mime:content part="test" type="text/html"/>
              </mime:part>
              <mime:part>
                  <mime:content part="logo" type="image/gif"/>
                  <mime:content part="logo" type="image/jpeg"/>
              </mime:part>
          </mime:multipartRelated>
       </output>
    """
    )
