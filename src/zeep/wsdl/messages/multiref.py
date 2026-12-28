import re

from lxml import etree

from zeep.exceptions import XMLParseError

# Dereferencing copies the referenced element for every reference to it, so a
# small message can expand into a very large tree. The total size of all copies
# is therefore limited to MAX_EXPANSION_FACTOR times the size of the message,
# but messages can always expand to at least MIN_EXPANSION_LIMIT. Sizes are
# approximate: the number of characters plus a fixed cost per element.
ELEMENT_SIZE = 100
MIN_EXPANSION_LIMIT = 50_000_000
MAX_EXPANSION_FACTOR = 10


class _ExpansionBudget:
    """Keep track of how much data may still be copied (None is unlimited)."""

    def __init__(self, limit=None):
        self.remaining = limit

    def consume(self, size):
        if self.remaining is None:
            return
        self.remaining -= size
        if self.remaining < 0:
            raise XMLParseError(
                "The multiref elements in the message expand to too much data "
                "(use the xml_huge_tree setting to disable this limit)"
            )


def process_multiref(node, huge_tree=False):
    """Iterate through the tree and replace the referened elements.

    This method replaces the nodes with an href attribute and replaces it
    with the elements it's referencing to (which have an id attribute).abs

    :param node: The soap:Body element
    :type node: lxml.etree._Element
    :param huge_tree: Don't limit the size of the expanded elements
    :type huge_tree: bool
    :raises zeep.exceptions.XMLParseError: if the references are circular,
      nested too deeply or expand to too much data.

    """
    multiref_objects = {elm.attrib["id"]: elm for elm in node.xpath("*[@id]")}
    if not multiref_objects:
        return

    budget = _ExpansionBudget(None if huge_tree else _get_expansion_limit(node))
    used_nodes = set()

    def process(node, active_refs):
        """Recursive"""
        # TODO (In Soap 1.2 this is 'ref')
        href = node.attrib.get("href")

        if href and href.startswith("#"):
            ref = href[1:]
            obj = multiref_objects.get(ref)
            if obj is not None:
                if ref in active_refs:
                    raise XMLParseError("Circular multiref reference: %r" % href)
                active_refs = active_refs | {ref}
                used_nodes.add(obj)
                node = _dereference_element(obj, node, budget)

        for child in node:
            # Used nodes are removed below, so there is no need to expand them
            if child not in used_nodes:
                process(child, active_refs)

    try:
        process(node, frozenset())
    except RecursionError:
        raise XMLParseError("The multiref elements are nested too deeply") from None

    # Remove the old dereferenced nodes from the tree
    for node in used_nodes:
        parent = node.getparent()
        if parent is not None:
            parent.remove(node)


def _get_expansion_limit(node):
    size = 0
    for elm in node.iter():
        size += ELEMENT_SIZE + len(elm.text or "")
        size += sum(len(value) for value in elm.attrib.values())
    return max(MIN_EXPANSION_LIMIT, size * MAX_EXPANSION_FACTOR)


def _dereference_element(source, target, budget):
    """Move the referenced node (source) in the main response tree (target)

    :type source: lxml.etree._Element
    :type target: lxml.etree._Element
    :type budget: _ExpansionBudget
    :rtype target: lxml.etree._Element

    """
    # Include the namespaces of the target, so that the cloned children don't all
    # declare them again. lxml removes the redundant ones when inserting the node.
    target_nsmap = target.nsmap
    nsmap = {**source.nsmap, **target_nsmap}

    new = _clone_element(source, budget, target_nsmap, target.tag, nsmap)

    # Replace the node with the new dereferenced node
    parent = target.getparent()
    parent.replace(target, new)

    # Update all descendants
    for obj in new.iter():
        _prefix_node(obj)

    return new


def _clone_element(node, budget, parent_nsmap, tag_name=None, nsmap=None):
    """Clone the given node and return it.

    This is a recursive call since we want to clone the children the same
    way.

    :type source: lxml.etree._Element
    :type budget: _ExpansionBudget
    :param parent_nsmap: The namespaces which are already declared by the parent
    :type parent_nsmap: dict
    :type tag_name: str
    :type nsmap: dict
    :rtype source: lxml.etree._Element

    """
    budget.consume(ELEMENT_SIZE + len(node.text or ""))

    tag_name = tag_name or node.tag
    nsmap = node.nsmap if nsmap is None else nsmap
    for prefix, namespace in nsmap.items():
        if parent_nsmap.get(prefix) != namespace:
            budget.consume(len(namespace))
    new = etree.Element(tag_name, nsmap=nsmap)

    for child in node:
        new_child = _clone_element(child, budget, nsmap)
        new.append(new_child)
    new.text = node.text

    for key, value in _get_attributes(node):
        budget.consume(len(value))
        new.set(key, value)

    return new


def _prefix_node(node):
    """Translate the internal attribute values back to prefixed tokens.

    This reverses the translation done in _get_attributes

    For example::

        {
            'foo:type': '{http://example.com}string'
        }

    will be converted to:

        {
            'foo:type': 'example:string'
        }

    :type node: lxml.etree._Element

    """
    reverse_nsmap = {v: k for k, v in node.nsmap.items()}

    prefix_re = re.compile("^{([^}]+)}(.*)")

    for key, value in node.attrib.items():
        if value.startswith("{"):
            match = prefix_re.match(value)
            if not match:
                continue
            namespace, localname = match.groups()

            if namespace in reverse_nsmap:
                value = "%s:%s" % (reverse_nsmap.get(namespace), localname)
                node.set(key, value)


def _get_attributes(node):
    """Yield the node attributes where prefixed values are dereferenced.

    For example the following xml::

        <foobar xmlns:xsi="foo" xmlns:ns0="bar" xsi:type="ns0:string">

    will yield::

        ('{foo}type', '{bar}string')

    :type node: lxml.etree._Element

    """
    nsmap = node.nsmap

    for key, value in node.attrib.items():
        if value.count(":") == 1:
            prefix, localname = value.split(":")

            if prefix in nsmap:
                namespace = nsmap[prefix]
                value = "{%s}%s" % (namespace, localname)
        yield key, value
