import pytest
from lxml import etree

from tests.utils import assert_nodes_equal, render_node
from zeep import Settings, xsd
from zeep.exceptions import LookupError, XMLParseError
from zeep.xsd import limits, signature


def _schema(content, settings=None):
    node = etree.fromstring(
        f"""
        <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
            xmlns:t="urn:t" targetNamespace="urn:t"
            elementFormDefault="qualified">{content}</xs:schema>
        """
    )
    return xsd.Schema(node, settings=settings)


def _group(name, content, kind="sequence"):
    return f'<xs:group name="{name}"><xs:{kind}>{content}</xs:{kind}></xs:group>'


def _ref(name):
    return f'<xs:group ref="t:{name}"/>'


def _element(name, optional=False):
    occurs = ' minOccurs="0"' if optional else ""
    return f'<xs:element name="{name}" type="xs:string"{occurs}/>'


def _root(content, extra=""):
    return (
        '<xs:element name="Root"><xs:complexType>'
        f"<xs:sequence>{content}</xs:sequence>{extra}"
        "</xs:complexType></xs:element>"
    )


def _nested_groups(depth, kind="sequence"):
    """Every group references the previous group twice (2^depth paths)"""
    return _group("G0", _element("item", optional=True), kind) + "".join(
        _group(f"G{i}", _ref(f"G{i - 1}") * 2, kind) for i in range(1, depth + 1)
    )


def _nested_attribute_groups(depth):
    return (
        '<xs:attributeGroup name="G0">'
        '<xs:attribute name="item" type="xs:string"/></xs:attributeGroup>'
    ) + "".join(
        f'<xs:attributeGroup name="G{i}">'
        + f'<xs:attributeGroup ref="t:G{i - 1}"/>' * 2
        + "</xs:attributeGroup>"
        for i in range(1, depth + 1)
    )


@pytest.mark.parametrize("kind", ["choice", "sequence"])
def test_nested_groups_exponential(kind):
    with pytest.raises(XMLParseError, match="too many elements"):
        _schema(_nested_groups(40, kind) + _root(_ref("G40")))


def test_nested_attribute_groups_exponential(monkeypatch):
    # Resolving these is already exponential, so use a small depth and limit
    monkeypatch.setattr(limits, "MAX_CONTENT_MODEL_SIZE", 100)
    with pytest.raises(XMLParseError, match="too many elements"):
        _schema(_nested_attribute_groups(10))


@pytest.mark.parametrize(
    "content",
    [
        # Directly in the type, also when it isn't a global type
        _root(_ref("G5") * 4),
        _root(
            '<xs:element name="x"><xs:complexType><xs:sequence>'
            + _ref("G5") * 4
            + "</xs:sequence></xs:complexType></xs:element>"
        ),
        # Via the base types
        '<xs:complexType name="T0"/>'
        + "".join(
            f'<xs:complexType name="T{i}"><xs:complexContent>'
            f'<xs:extension base="t:T{i - 1}"><xs:sequence>{_ref("G5")}</xs:sequence>'
            "</xs:extension></xs:complexContent></xs:complexType>"
            for i in range(1, 5)
        ),
    ],
)
def test_type_too_large(monkeypatch, content):
    # The size of G5 is within the limit, but the types are not
    monkeypatch.setattr(limits, "MAX_CONTENT_MODEL_SIZE", 200)
    groups = _nested_groups(5)
    _schema(groups)

    with pytest.raises(XMLParseError, match="too many elements"):
        _schema(groups + content)

    # The setting only disables the limit
    _schema(groups + content, settings=Settings(xml_huge_tree=True))


def test_large_type_is_accepted():
    content = "".join(_element(f"item_{i}") for i in range(5000))
    schema = _schema(_group("G", content) + _root(_ref("G")))
    assert len(schema.get_element("{urn:t}Root").type.elements) == 5000


@pytest.mark.parametrize("huge_tree", [False, True])
@pytest.mark.parametrize(
    "groups",
    [
        _group("A", _element("a") + _ref("A")),
        _group("A", _ref("B")) + _group("B", _element("b") + _ref("A")),
        _group("A", "<xs:choice>" + _ref("A") + "</xs:choice>", "choice"),
        _group("A", '<xs:group ref="t:A" minOccurs="0" maxOccurs="unbounded"/>'),
    ],
)
def test_circular_groups(groups, huge_tree):
    with pytest.raises(XMLParseError, match="Circular group reference: '{urn:t}A'"):
        _schema(groups + _root(_ref("A")), Settings(xml_huge_tree=huge_tree))


def test_circular_attribute_groups():
    with pytest.raises(XMLParseError, match="Circular group reference: '{urn:t}A'"):
        _schema(
            '<xs:attributeGroup name="A"><xs:attributeGroup ref="t:B"/>'
            '</xs:attributeGroup><xs:attributeGroup name="B">'
            '<xs:attributeGroup ref="t:A"/></xs:attributeGroup>'
        )


def test_too_deeply_nested_groups():
    groups = "".join(_group(f"G{i}", _ref(f"G{i + 1}")) for i in range(5000))
    with pytest.raises(XMLParseError, match="nested too deeply"):
        _schema(groups + _group("G5000", _element("item")))


def test_unknown_group():
    with pytest.raises(LookupError, match="Unable to resolve group"):
        _schema(_group("A", _ref("X")))


def _assert_roundtrip(schema, content, **kwargs):
    root = schema.get_element("{urn:t}Root")
    content = content.replace("</", "</ns0:").replace("<", "<ns0:")
    content = content.replace("<ns0:/ns0:", "</ns0:")
    expected = f'<document><ns0:Root xmlns:ns0="urn:t">{content}</ns0:Root></document>'
    node = render_node(root, root(**kwargs))
    assert_nodes_equal(expected, node)
    assert_nodes_equal(expected, render_node(root, root.parse(node[0], schema)))


def test_repeated_groups():
    schema = _schema(
        _group("A", _element("a"))
        + _group("B", _element("b") + _ref("A") * 2)
        + _root(_ref("B") + _element("c"))
    )
    assert schema.get_element("{urn:t}Root").signature(schema) == (
        "ns0:Root(b: xsd:string, a: xsd:string, a: xsd:string, c: xsd:string)"
    )
    _assert_roundtrip(schema, "<b>1</b><a>2</a><a>2</a><c>4</c>", b="1", a="2", c="4")


@pytest.mark.parametrize("type_name", ["Node", None])
def test_recursive_type_via_group(type_name):
    # The group contains an element of a type which uses the same group
    content = "<xs:sequence>" + _ref("A") + "</xs:sequence>"
    if type_name:
        extra = f'<xs:complexType name="{type_name}">{content}</xs:complexType>'
        child = f'<xs:element name="child" type="t:{type_name}" minOccurs="0"/>'
    else:
        extra = ""
        child = (
            '<xs:element name="child" minOccurs="0">'
            f"<xs:complexType>{content}</xs:complexType></xs:element>"
        )
    schema = _schema(
        extra + _group("A", _element("item") + child) + _root(_ref("A") + _element("c"))
    )
    _assert_roundtrip(
        schema,
        "<item>1</item><child><item>2</item><child><item>3</item></child></child>"
        "<c>4</c>",
        item="1",
        child={"item": "2", "child": {"item": "3"}},
        c="4",
    )


def _extended(base, content):
    return (
        f'<xs:complexType name="Base"><xs:sequence>{base}</xs:sequence>'
        '</xs:complexType><xs:element name="Root"><xs:complexType>'
        f'<xs:complexContent><xs:extension base="t:Base">{content}</xs:extension>'
        "</xs:complexContent></xs:complexType></xs:element>"
    )


def test_extension_does_not_modify_group():
    schema = _schema(
        _group("A", _element("a"))
        + _group("B", _ref("A") + _element("b"))
        + _extended(_element("c"), _ref("B"))
    )
    group = schema.get_group(etree.QName("urn:t", "B"))
    assert [name for name, _ in group.elements] == ["a", "b"]
    _assert_roundtrip(schema, "<c>1</c><a>2</a><b>3</b>", a="2", b="3", c="1")


def test_extension_with_group_of_base_type():
    schema = _schema(_group("A", _element("a")) + _extended(_ref("A"), _ref("A")))
    assert len(schema.get_element("{urn:t}Root").type.elements) == 2


def _anonymous(name, content):
    return (
        f'<xs:element name="{name}" minOccurs="0"><xs:complexType>'
        f"<xs:sequence>{content}</xs:sequence></xs:complexType></xs:element>"
    )


def _nested_anonymous_schema(depth):
    groups = _group("G0", _element("item"))
    for i in range(1, depth + 1):
        ref = _ref(f"G{i - 1}")
        groups += _group(f"G{i}", _anonymous("a", ref) + _anonymous("b", ref))
    return _schema(groups + _root(_ref(f"G{depth}")))


def test_signature_nested_anonymous_types():
    value = _nested_anonymous_schema(2).get_element("{urn:t}Root").signature()
    inner = "{a: {item: xsd:string}, b: {item: xsd:string}}"
    assert value == "{urn:t}Root(a: %s, b: %s)" % (inner, inner)


def test_signature_size_is_limited():
    root = _nested_anonymous_schema(40).get_element("{urn:t}Root")
    max_size = 2 * signature.MAX_ANONYMOUS_TYPES_SIZE

    for item in (root, root.type, root.type._element):
        value = item.signature()
        assert "{...}" in value
        assert len(value) < max_size

    with pytest.raises(TypeError, match="unexpected keyword argument 'x'") as exc:
        root(x=1)
    assert len(str(exc.value)) < max_size

    # The limit applies to every signature separately
    small = _nested_anonymous_schema(2).get_element("{urn:t}Root")
    assert "..." not in small.signature()


def test_signature_recursive_anonymous_type():
    schema = _schema(
        _group("A", _element("item") + _anonymous("child", _ref("A")))
        + _root(_ref("A"))
    )
    assert schema.get_element("{urn:t}Root").signature() == (
        "{urn:t}Root(item: xsd:string, child: {item: xsd:string, child: {...}})"
    )
