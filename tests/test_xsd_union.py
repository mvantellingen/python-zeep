from tests.utils import assert_nodes_equal, load_xml, render_node
from zeep import xsd


def test_union_same_types():
    schema = xsd.Schema(
        load_xml(
            """
        <?xml version="1.0"?>
        <xsd:schema
            xmlns="http://tests.python-zeep.org/"
            xmlns:xsd="http://www.w3.org/2001/XMLSchema"
            xmlns:tns="http://tests.python-zeep.org/"
            targetNamespace="http://tests.python-zeep.org/"
            elementFormDefault="qualified">


          <xsd:simpleType name="MMYY">
            <xsd:restriction base="xsd:int"/>
          </xsd:simpleType>

          <xsd:simpleType name="MMYYYY">
            <xsd:restriction base="xsd:int"/>
          </xsd:simpleType>

          <xsd:simpleType name="Date">
            <xsd:union memberTypes="tns:MMYY MMYYYY"/>
          </xsd:simpleType>
          <xsd:element name="item" type="tns:Date"/>
        </xsd:schema>
    """
        )
    )

    elm = schema.get_element("ns0:item")
    node = render_node(elm, "102018")
    expected = """
        <document>
          <ns0:item xmlns:ns0="http://tests.python-zeep.org/">102018</ns0:item>
        </document>
    """
    assert_nodes_equal(expected, node)
    value = elm.parse(list(node)[0], schema)
    assert value == 102018


def test_union_mixed():
    schema = xsd.Schema(
        load_xml(
            r"""
        <?xml version="1.0"?>
        <xsd:schema
            xmlns:xsd="http://www.w3.org/2001/XMLSchema"
            xmlns:tns="http://tests.python-zeep.org/"
            targetNamespace="http://tests.python-zeep.org/"
            elementFormDefault="qualified">
          <xsd:element name="item" type="tns:Date"/>
          <xsd:simpleType name="Date">
            <xsd:union memberTypes="xsd:date xsd:gYear xsd:gYearMonth tns:MMYY tns:MMYYYY"/>
          </xsd:simpleType>
          <xsd:simpleType name="MMYY">
            <xsd:restriction base="xsd:string">
              <xsd:pattern value="(0[123456789]|1[012]){1}\d{2}"/>
            </xsd:restriction>
          </xsd:simpleType>
          <xsd:simpleType name="MMYYYY">
            <xsd:restriction base="xsd:string">
              <xsd:pattern value="(0[123456789]|1[012]){1}\d{4}"/>
            </xsd:restriction>
          </xsd:simpleType>
        </xsd:schema>
    """
        )
    )

    elm = schema.get_element("ns0:item")
    node = render_node(elm, "102018")
    expected = """
        <document>
          <ns0:item xmlns:ns0="http://tests.python-zeep.org/">102018</ns0:item>
        </document>
    """
    assert_nodes_equal(expected, node)
    value = elm.parse(list(node)[0], schema)
    assert value == "102018"

    node = render_node(elm, "2018")
    expected = """
        <document>
          <ns0:item xmlns:ns0="http://tests.python-zeep.org/">2018</ns0:item>
        </document>
    """
    assert_nodes_equal(expected, node)
    value = elm.parse(list(node)[0], schema)
    assert value == "2018"


def test_union_of_unions():
    schema = xsd.Schema(
        load_xml(
            """
            <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
                       targetNamespace="urn:example" xmlns:t="urn:example">
              <xs:simpleType name="Small">
                <xs:union memberTypes="xs:byte xs:short"/>
              </xs:simpleType>
              <xs:simpleType name="Large">
                <xs:union memberTypes="xs:int xs:long"/>
              </xs:simpleType>
              <xs:simpleType name="Limited">
                <xs:restriction base="t:Small"/>
              </xs:simpleType>
              <xs:simpleType name="Number">
                <xs:union memberTypes="t:Limited t:Large"/>
              </xs:simpleType>
              <xs:simpleType name="NumberOrText">
                <xs:union memberTypes="t:Number xs:string"/>
              </xs:simpleType>
              <xs:element name="number" type="t:Number"/>
              <xs:element name="numberOrText" type="t:NumberOrText"/>
            </xs:schema>
            """
        )
    )

    number = schema.get_element("{urn:example}number")
    node = render_node(number, 42)[0]
    assert node.text == "42"
    assert number.parse(node, schema) == 42
    assert number.type.pythonvalue("42") == 42

    mixed = schema.get_element("{urn:example}numberOrText")
    node = render_node(mixed, "0042")[0]
    assert mixed.parse(node, schema) == "0042"


def test_nested_union_with_list_members_preserves_text():
    integers = xsd.ListType(xsd.Int())
    strings = xsd.ListType(xsd.String())
    union = xsd.UnionType([xsd.UnionType([integers]), strings]).resolve()
    assert union.xmlvalue("001 002") == "001 002"
    assert union.pythonvalue("001 002") == "001 002"
