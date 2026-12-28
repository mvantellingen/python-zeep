"""
zeep.xsd.limits
~~~~~~~~~~~~~~~

Protection against schemas which are small, but expand to a huge or infinite
content model.

"""

import typing

from zeep import exceptions
from zeep.xsd.elements import AttributeGroup, Group, RefAttributeGroup, RefGroup
from zeep.xsd.elements.indicators import OrderIndicator
from zeep.xsd.types import ComplexType
from zeep.xsd.types.unresolved import UnresolvedType

if typing.TYPE_CHECKING:
    from zeep.xsd.schema import Schema, SchemaDocument

# Groups are shared by all their references, but everything which uses the
# content of a type processes the group again for every reference. So the size of
# a type is exponential when groups reference other groups multiple times. This is
# the maximum number of items (elements, attributes and indicators) in one type or
# group, including the items of the referenced groups and the base types. The
# types of the elements are not included.
MAX_CONTENT_MODEL_SIZE = 50_000


def check_documents(schema: "Schema", documents: list["SchemaDocument"]) -> None:
    """Check the groups and types in the given documents.

    This needs to be called before the documents are resolved, since resolving
    also processes the content for every reference.

    :raises zeep.exceptions.XMLParseError: if groups have circular references, are
      nested too deeply or if the content of a group or type is too large.

    """
    calculator = _SizeCalculator(schema)
    try:
        for document in documents:
            for item in document._groups.values():
                calculator.get_size(item)
            for item in document._attribute_groups.values():
                calculator.get_size(item)
            for item in document._complex_types:
                calculator.get_size(item)
    except RecursionError:
        raise exceptions.XMLParseError(
            "The groups or types in the schema are nested too deeply"
        ) from None


class _SizeCalculator:
    """Calculate the expanded size, while visiting every item only once."""

    def __init__(self, schema):
        self._schema = schema
        self._limit = None if schema.settings.xml_huge_tree else MAX_CONTENT_MODEL_SIZE
        self._sizes = {}  # The value is None while calculating the size

    def get_size(self, item):
        item = self._dereference(item)
        if isinstance(item, Group):
            children = item.child
        elif isinstance(item, OrderIndicator):
            children = item
        elif isinstance(item, AttributeGroup):
            children = item._attributes
        elif isinstance(item, ComplexType):
            children = [item._element, *item._attributes, item._extension]
            if not item._element:
                children.append(item._restriction)
        else:
            return 1

        # References to a group are resolved to clones which share the child
        key = id(item.child if isinstance(item, Group) else item)
        if key not in self._sizes:
            self._sizes[key] = None
            size = 1
            for child in children:
                size += self.get_size(child)
            if self._limit is not None and size > self._limit:
                raise exceptions.XMLParseError(
                    "The content of %r expands to too many elements "
                    "(use the xml_huge_tree setting to disable this limit)"
                    % _get_name(item)
                )
            self._sizes[key] = size

        size = self._sizes[key]
        if size is None:
            if isinstance(item, ComplexType):
                return 1
            raise exceptions.XMLParseError(
                "Circular group reference: %r" % _get_name(item)
            )
        return size

    def _dereference(self, item):
        try:
            if isinstance(item, RefGroup):
                return self._schema.get_group(item._ref)
            if isinstance(item, RefAttributeGroup):
                return self._schema.get_attribute_group(item._ref)
            if isinstance(item, UnresolvedType):
                return self._schema.get_type(item.qname)
        except (exceptions.LookupError, exceptions.NamespaceError):
            return None  # Raised again when the reference is resolved
        return item


def _get_name(item):
    qname = getattr(item, "qname", None)
    return qname.text if qname else type(item).__name__
