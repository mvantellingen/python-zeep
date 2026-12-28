"""Tests which local files can be referenced by WSDL and XSD documents."""

import io

import pytest
import requests
import requests_mock

from tests.utils import DummyTransport
from zeep import Client, Settings, Transport
from zeep.exceptions import ExternalReferenceForbidden
from zeep.loader import load_external
from zeep.xsd import Schema

HOST = "http://tests.python-zeep.org"

LOCAL_XSD = """
<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema"
            targetNamespace="urn:local">
  <xsd:element name="Local" type="xsd:string"/>
</xsd:schema>
"""

IMPORT_XSD = """
<xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema"
            targetNamespace="urn:main">
  <xsd:import namespace="urn:local" schemaLocation="{location}"/>
</xsd:schema>
"""


def make_wsdl(schema="", imports=""):
    return f"""
<definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
             xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/"
             xmlns:xsd="http://www.w3.org/2001/XMLSchema"
             xmlns:m="urn:main" targetNamespace="urn:main">
  {imports}
  <types>
    <xsd:schema targetNamespace="urn:main">
      {schema}
      <xsd:element name="In" type="xsd:string"/>
      <xsd:element name="Out" type="xsd:string"/>
    </xsd:schema>
  </types>
  <message name="in"><part name="p" element="m:In"/></message>
  <message name="out"><part name="p" element="m:Out"/></message>
  <portType name="PortType">
    <operation name="Op"><input message="m:in"/><output message="m:out"/></operation>
  </portType>
  <binding name="Binding" type="m:PortType">
    <soap:binding style="document"
                  transport="http://schemas.xmlsoap.org/soap/http"/>
    <operation name="Op">
      <soap:operation soapAction=""/>
      <input><soap:body use="literal"/></input>
      <output><soap:body use="literal"/></output>
    </operation>
  </binding>
  <service name="Service">
    <port name="Port" binding="m:Binding"><soap:address location="{HOST}/svc"/></port>
  </service>
</definitions>
"""


def xsd_import(location):
    return f'<xsd:import namespace="urn:local" schemaLocation="{location}"/>'


@pytest.fixture
def local_xsd(tmp_path):
    path = tmp_path / "local.xsd"
    path.write_text(LOCAL_XSD)
    return path


@pytest.fixture
def http():
    # real_http is needed since requests_mock otherwise also intercepts file://
    with requests_mock.mock(real_http=True) as m:
        yield m


@pytest.mark.parametrize("forbid_external", [True, False])
@pytest.mark.parametrize("kind", ["import", "include", "wsdl"])
def test_remote_document_references_file(http, local_xsd, kind, forbid_external):
    uri = local_xsd.as_uri()
    http.get(
        f"{HOST}/main.wsdl",
        text={
            "import": make_wsdl(xsd_import(uri)),
            "include": make_wsdl(f'<xsd:include schemaLocation="{uri}"/>'),
            "wsdl": make_wsdl(
                imports=f'<import namespace="urn:local" location="{uri}"/>'
            ),
        }[kind],
    )
    with pytest.raises(ExternalReferenceForbidden):
        Client(f"{HOST}/main.wsdl", settings=Settings(forbid_external=forbid_external))


@pytest.mark.parametrize("url", ["file:///etc/hosts", "file:/etc/hosts", "c:/a.xsd"])
def test_remote_base_only_allows_http(url):
    transport = DummyTransport()
    transport.bind(url, b"<root/>")
    with pytest.raises(ExternalReferenceForbidden):
        load_external(url, transport, base_url=f"{HOST}/main.wsdl")


def test_local_wsdl_remote_wsdl_references_file(http, local_xsd, tmp_path):
    http.get(
        f"{HOST}/remote.wsdl",
        text=make_wsdl(
            imports=f'<import namespace="urn:local" location="{local_xsd.as_uri()}"/>'
        ),
    )
    root = tmp_path / "root.wsdl"
    root.write_text(
        make_wsdl(
            imports=f'<import namespace="urn:remote" location="{HOST}/remote.wsdl"/>'
        )
    )
    with pytest.raises(ExternalReferenceForbidden):
        Client(str(root))


def test_local_wsdl_remote_include_references_file(http, local_xsd, tmp_path):
    http.get(f"{HOST}/remote.xsd", text=IMPORT_XSD.format(location=local_xsd.as_uri()))
    root = tmp_path / "root.wsdl"
    root.write_text(make_wsdl(f'<xsd:include schemaLocation="{HOST}/remote.xsd"/>'))
    with pytest.raises(ExternalReferenceForbidden):
        Client(str(root))


@pytest.mark.parametrize("forbid_external", [True, False])
@pytest.mark.parametrize("as_uri", [True, False])
def test_local_document_references_local(local_xsd, tmp_path, as_uri, forbid_external):
    root = tmp_path / "root.wsdl"
    root.write_text(make_wsdl(xsd_import("local.xsd")))
    client = Client(
        root.as_uri() if as_uri else str(root),
        settings=Settings(forbid_external=forbid_external),
    )
    assert client.get_element("{urn:local}Local")


@pytest.mark.parametrize("session", [None, requests.Session()])
def test_load_redirect_to_file(http, local_xsd, session):
    http.get(
        f"{HOST}/main.wsdl", status_code=302, headers={"Location": local_xsd.as_uri()}
    )
    with pytest.raises(requests.exceptions.InvalidSchema):
        Transport(session=session).load(f"{HOST}/main.wsdl")


def test_load_redirect_to_https(http):
    http.get(
        f"{HOST}/old.wsdl",
        status_code=302,
        headers={"Location": "https://tests.python-zeep.org/new.wsdl"},
    )
    http.get("https://tests.python-zeep.org/new.wsdl", text="<definitions/>")
    assert Transport().load(f"{HOST}/old.wsdl") == b"<definitions/>"


def test_load_redirect_strips_auth_for_other_host(http):
    session = requests.Session()
    session.trust_env = False
    session.auth = ("user", "password")
    http.get(
        f"{HOST}/a.wsdl", status_code=302, headers={"Location": "http://other.test/b"}
    )
    target = http.get("http://other.test/b", text="<definitions/>")

    Transport(session=session).load(f"{HOST}/a.wsdl")
    assert "Authorization" not in target.last_request.headers


def test_operation_redirect_to_file(http, tmp_path):
    response = tmp_path / "response.xml"
    response.write_text(
        '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
        '<Out xmlns="urn:main">local</Out></s:Body></s:Envelope>'
    )
    http.get(f"{HOST}/main.wsdl", text=make_wsdl())
    http.post(f"{HOST}/svc", status_code=302, headers={"Location": response.as_uri()})
    client = Client(f"{HOST}/main.wsdl")
    with pytest.raises(requests.exceptions.InvalidSchema):
        client.service.Op("x")
    with pytest.raises(requests.exceptions.InvalidSchema):
        http.get(
            f"{HOST}/svc", status_code=302, headers={"Location": response.as_uri()}
        )
        client.transport.get(f"{HOST}/svc", {}, {})


def test_operation_address_is_file(http, tmp_path):
    path = tmp_path / "response.xml"
    path.write_text("<Out>local</Out>")
    http.get(
        f"{HOST}/main.wsdl",
        text=f"""
<definitions xmlns="http://schemas.xmlsoap.org/wsdl/"
             xmlns:http="http://schemas.xmlsoap.org/wsdl/http/"
             xmlns:mime="http://schemas.xmlsoap.org/wsdl/mime/"
             xmlns:xsd="http://www.w3.org/2001/XMLSchema"
             xmlns:m="urn:main" targetNamespace="urn:main">
  <message name="in"/>
  <message name="out"><part name="Body" type="xsd:string"/></message>
  <portType name="PortType">
    <operation name="Op"><input message="m:in"/><output message="m:out"/></operation>
  </portType>
  <binding name="Binding" type="m:PortType">
    <http:binding verb="GET"/>
    <operation name="Op">
      <http:operation location=""/>
      <input><http:urlEncoded/></input>
      <output><mime:mimeXml part="Body"/></output>
    </operation>
  </binding>
  <service name="Service">
    <port name="Port" binding="m:Binding">
      <http:address location="{path.as_uri()}"/>
    </port>
  </service>
</definitions>
""",
    )
    client = Client(f"{HOST}/main.wsdl")
    with pytest.raises(requests.exceptions.InvalidSchema):
        client.service.Op()


@pytest.fixture
def tree(tmp_path):
    """Directory with a schema inside and outside the root directory"""
    root = tmp_path / "root"
    (root / "sub").mkdir(parents=True)
    (tmp_path / "root-other").mkdir()
    for path in ("outside.xsd", "root-other/a.xsd", "root/a.xsd", "root/sub/a.xsd"):
        (tmp_path / path).write_text(LOCAL_XSD)
    return root


def load_local(root, location, as_uri=False, forbid_external=True):
    path = root / "main.wsdl"
    path.write_text(make_wsdl(xsd_import(location)))
    client = Client(
        path.as_uri() if as_uri else str(path),
        settings=Settings(forbid_external=forbid_external),
    )
    return client.get_element("{urn:local}Local")


@pytest.mark.parametrize("as_uri", [True, False])
@pytest.mark.parametrize("location", ["a.xsd", "sub/a.xsd", "sub/../a.xsd"])
def test_forbid_external_allows_root_directory(tree, location, as_uri):
    assert load_local(tree, location, as_uri)


@pytest.mark.parametrize("as_uri", [True, False])
@pytest.mark.parametrize("location", ["../outside.xsd", "../root-other/a.xsd"])
def test_forbid_external_blocks_outside_directory(tree, location, as_uri):
    assert load_local(tree, location, as_uri, forbid_external=False)
    with pytest.raises(ExternalReferenceForbidden):
        load_local(tree, location, as_uri)


@pytest.mark.parametrize("as_uri", [True, False])
def test_forbid_external_blocks_absolute_locations(tree, as_uri):
    uri = tree.as_uri()
    for location in (
        (tree.parent / "outside.xsd").as_uri(),
        str(tree.parent / "outside.xsd"),
        f"{uri}/../outside.xsd",
        f"{uri}/%2e%2e/outside.xsd",
        f"{uri}/%00.xsd",
        "file://other-host/a.xsd",
    ):
        # Use an include, since the location of an import is first normalized
        path = tree / "main.wsdl"
        path.write_text(make_wsdl(f'<xsd:include schemaLocation="{location}"/>'))
        with pytest.raises(ExternalReferenceForbidden) as exc:
            Client(
                path.as_uri() if as_uri else str(path),
                settings=Settings(forbid_external=True),
            )
        assert not exc.value.url.startswith("http")


def test_forbid_external_allows_absolute_uri_in_root_directory(tree):
    assert load_local(tree, (tree / "a.xsd").as_uri(), as_uri=True)


def test_forbid_external_nested_import_uses_root_directory(tree):
    # sub/b.xsd is allowed to import ../a.xsd since that is still in the root
    (tree / "sub" / "b.xsd").write_text(
        IMPORT_XSD.format(location="../a.xsd").replace("urn:main", "urn:nested")
    )
    path = tree / "main.wsdl"
    path.write_text(
        make_wsdl('<xsd:import namespace="urn:nested" schemaLocation="sub/b.xsd"/>')
    )
    client = Client(str(path), settings=Settings(forbid_external=True))
    assert client.get_element("{urn:local}Local")


def test_forbid_external_blocks_wsdl_import_outside_directory(tree):
    path = tree / "main.wsdl"
    path.write_text(
        make_wsdl(imports='<import namespace="urn:local" location="../outside.xsd"/>')
    )
    with pytest.raises(ExternalReferenceForbidden):
        Client(str(path), settings=Settings(forbid_external=True))


def test_forbid_external_resolves_symlinks(tree):
    try:
        (tree / "link.xsd").symlink_to(tree.parent / "outside.xsd")
        (tree.parent / "root-link").symlink_to(tree, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks not supported")

    with pytest.raises(ExternalReferenceForbidden):
        load_local(tree, "link.xsd")
    assert load_local(tree.parent / "root-link", "a.xsd")


def test_forbid_external_blocks_files_for_file_object(tree):
    content = make_wsdl(xsd_import((tree / "a.xsd").as_uri())).encode()
    assert Client(io.BytesIO(content)).get_element("{urn:local}Local")
    with pytest.raises(ExternalReferenceForbidden):
        Client(io.BytesIO(content), settings=Settings(forbid_external=True))


def test_forbid_external_add_document_by_url(tree):
    schema = Schema(
        transport=Transport(),
        location=str(tree / "main.wsdl"),
        settings=Settings(forbid_external=True),
    )
    other = tree.parent / "root-other"
    (other / "ok.xsd").write_text(IMPORT_XSD.format(location="a.xsd"))
    (other / "bad.xsd").write_text(
        IMPORT_XSD.format(location="../outside.xsd").replace("urn:main", "urn:bad")
    )
    schema.add_document_by_url(str(other / "ok.xsd"))
    assert schema.get_element("{urn:local}Local")
    with pytest.raises(ExternalReferenceForbidden):
        schema.add_document_by_url(str(other / "bad.xsd"))
    assert schema._root_location == str(tree / "main.wsdl")


def call_with_schema_in_response(http, location, body, forbid_external):
    wsdl = make_wsdl().replace(
        '<xsd:element name="Out" type="xsd:string"/>',
        '<xsd:element name="Out"><xsd:complexType><xsd:sequence>'
        f"{body}</xsd:sequence></xsd:complexType></xsd:element>",
    )
    http.get(f"{HOST}/main.wsdl", text=wsdl)
    http.post(
        f"{HOST}/svc",
        text='<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"><s:Body>'
        f'<Out xmlns="urn:main">{IMPORT_XSD.format(location=location)}</Out>'
        "</s:Body></s:Envelope>",
    )
    client = Client(
        f"{HOST}/main.wsdl", settings=Settings(forbid_external=forbid_external)
    )
    return client.service.Op("x")


response_types = pytest.mark.parametrize(
    "body", ["<xsd:any/>", '<xsd:element ref="xsd:schema"/>']
)


@response_types
@pytest.mark.parametrize("forbid_external", [True, False])
def test_schema_in_response_references_file(http, local_xsd, body, forbid_external):
    for location in (local_xsd.as_uri(), str(local_xsd), "local.xsd"):
        with pytest.raises(ExternalReferenceForbidden):
            call_with_schema_in_response(http, location, body, forbid_external)


@response_types
def test_schema_in_response_uses_forbid_external(http, body):
    remote = http.get(f"{HOST}/remote.xsd", text=LOCAL_XSD)
    with pytest.raises(ExternalReferenceForbidden):
        call_with_schema_in_response(http, f"{HOST}/remote.xsd", body, True)
    assert not remote.called

    call_with_schema_in_response(http, f"{HOST}/remote.xsd", body, False)
    assert remote.called
