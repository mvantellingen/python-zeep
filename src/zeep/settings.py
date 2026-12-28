import threading
from contextlib import contextmanager

import attr


@attr.s(slots=True)
class Settings:
    """

    :param strict: boolean to indicate if the lxml should be parsed a 'strict'.
      If false then the recover mode is enabled which tries to parse invalid
      XML as best as it can.
    :type strict: boolean
    :param raw_response: boolean to skip the parsing of the XML response by
     zeep but instead returning the raw data

    :param forbid_dtd: disallow XML with a <!DOCTYPE> processing instruction
    :type forbid_dtd: bool
    :param forbid_entities: disallow XML with <!ENTITY> declarations inside the DTD
    :type forbid_entities: bool
    :param forbid_external: disallow transitive fetches of external resources
      (``http``/``https`` URLs reached via ``xsd:import``, ``xsd:include``,
      ``wsdl:import`` or lxml entity/DTD resolution) while parsing the
      user-supplied entry-point document. The entry-point WSDL or schema
      itself is always loaded. When the entry-point is a local file then it can
      only reference files in its own directory or subdirectories, and when it
      is a file object it can't reference local files at all. Store untrusted
      documents in a dedicated directory, since other files in the same
      directory can still be read. Defaults to ``False`` for backwards
      compatibility; enable when loading WSDLs from untrusted sources to
      mitigate SSRF via attacker-controlled import targets.
      Documents loaded via ``http``/``https`` can never reference local files,
      regardless of this setting.
      An :class:`zeep.exceptions.ExternalReferenceForbidden` is raised when a
      blocked fetch is attempted.
    :type forbid_external: bool
    :param xml_huge_tree: disable lxml/libxml2 security restrictions and
                          support very deep trees and very long text content.
                          This also disables the limit on the expansion of
                          multiref (``href="#id"``) elements in responses.

    :param force_https: Force all connections to HTTPS if the WSDL is also
      loaded from an HTTPS endpoint. (default: true)
    :type force_https: bool
    :param extra_http_headers: Additional HTTP headers to be sent to the
     transport. This can be used in combination with the context manager
     approach to add http headers for specific calls.
    :type extra_headers: list

    :param xsd_ignore_sequence_order: boolean to indicate whether to enforce sequence
     order when parsing complex types. This is a workaround for servers that
     don't respect sequence order.
    :type xsd_ignore_sequence_order: boolean
    """

    strict = attr.ib(default=True)
    raw_response = attr.ib(default=False)

    # transport
    force_https = attr.ib(default=True)
    extra_http_headers = attr.ib(default=None)

    # lxml processing
    xml_huge_tree = attr.ib(default=False)
    forbid_dtd = attr.ib(default=False)
    forbid_entities = attr.ib(default=True)
    forbid_external = attr.ib(default=False)

    # xsd workarounds
    xsd_ignore_sequence_order = attr.ib(default=False)

    _tls = attr.ib(default=attr.Factory(threading.local))

    @contextmanager
    def __call__(self, **options):
        current = {}
        for key, value in options.items():
            current[key] = getattr(self, key)
            setattr(self._tls, key, value)

        try:
            yield
        finally:
            for key, value in current.items():
                default = getattr(self, key)
                if value == default:
                    delattr(self._tls, key)
                else:
                    setattr(self._tls, key, value)

    def __getattribute__(self, key):
        _tls = object.__getattribute__(self, "_tls")
        if key != "_tls" and hasattr(_tls, key):
            return getattr(_tls, key)
        return object.__getattribute__(self, key)
