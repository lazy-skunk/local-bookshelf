import logging
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree.ElementTree import Element

from defusedxml.ElementTree import fromstring

logger = logging.getLogger(__name__)

_NDL_REQUEST_TIMEOUT_SECONDS = 15

NAMESPACES = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "dc": "http://purl.org/dc/elements/1.1/",
    "dcterms": "http://purl.org/dc/terms/",
    "dcndl": "http://ndl.go.jp/dcndl/terms/",
    "foaf": "http://xmlns.com/foaf/0.1/",
}


def _extract_texts(node: Element) -> list[str]:
    direct_text = (node.text or "").strip()

    if direct_text:
        return [direct_text]

    for tag in ("rdf:value", "foaf:name", "rdf:Description", "foaf:Agent"):
        children = node.findall(tag, NAMESPACES)
        if children:
            return [
                value for child in children for value in _extract_texts(child)
            ]

    return []


def _extract_tag_texts(node: Element, *tags: str) -> list[str]:
    return [
        value
        for tag in tags
        for child in node.findall(tag, NAMESPACES)
        for value in _extract_texts(child)
    ]


def _extract_contents(resource: Element) -> list[str]:
    contents = []
    for entry in resource.findall("dcterms:tableOfContents", NAMESPACES):
        descriptions = entry.findall("rdf:Description", NAMESPACES)
        if descriptions:
            for description in descriptions:
                contents.extend(
                    _extract_tag_texts(description, "dcterms:title")
                )
        else:
            contents.extend(_extract_texts(entry))
    return contents


def parse_isbn_response(xml: str, isbn: str) -> dict[str, str] | None:
    response_root = fromstring(xml)
    rdf_record = response_root.find(
        "./{*}records/{*}record/{*}recordData/rdf:RDF", NAMESPACES
    )

    if rdf_record is None:
        return None

    for bibliographic_resource in rdf_record.findall(
        "dcndl:BibResource", NAMESPACES
    ):
        record_titles = _extract_tag_texts(
            bibliographic_resource, "dcterms:title"
        )
        if record_titles:
            break
    else:
        return None

    title = record_titles[0]
    authors = _extract_tag_texts(bibliographic_resource, "dcterms:creator")

    part_elements = bibliographic_resource.findall(
        "dcndl:partInformation", NAMESPACES
    )
    has_single_part = len(part_elements) == 1
    volume_numbers = _extract_tag_texts(bibliographic_resource, "dcndl:volume")
    if has_single_part and volume_numbers:
        part_element = part_elements[0]
        part_description = part_element.find("rdf:Description", NAMESPACES)
        volume_element = (
            part_element if part_description is None else part_description
        )
        part_titles = _extract_tag_texts(volume_element, "dcterms:title")
        first_part_title = part_titles[0] if part_titles else ""
        if first_part_title and first_part_title != title:
            title = f"{first_part_title}（{title}）"
            authors = _extract_tag_texts(volume_element, "dc:creator")

    bibliographic_admin = rdf_record.find("dcndl:BibAdminResource", NAMESPACES)
    publication_date_tag = (
        "dcterms:date"
        if bibliographic_resource.find("dcterms:date", NAMESPACES) is not None
        else "dcterms:issued"
    )

    return {
        "isbn": isbn,
        "sourceXml": xml,
        "metadataText": "\n".join(
            dict.fromkeys(
                text.strip()
                for text in bibliographic_resource.itertext()
                if text.strip()
            )
        ),
        "title": title,
        "author": "、".join(
            authors or _extract_tag_texts(bibliographic_resource, "dc:creator")
        ),
        "publisher": "、".join(
            _extract_tag_texts(bibliographic_resource, "dcterms:publisher")
        ),
        "publicationDate": "、".join(
            _extract_tag_texts(bibliographic_resource, publication_date_tag)
        ),
        "subjects": "\n".join(
            _extract_tag_texts(
                bibliographic_resource, "dcterms:subject", "dc:subject"
            )
        ),
        "description": "\n".join(
            _extract_tag_texts(bibliographic_resource, "dcterms:abstract")
        ),
        "tableOfContents": "\n".join(
            _extract_contents(bibliographic_resource)
        ),
        "url": bibliographic_admin.get(f"{{{NAMESPACES['rdf']}}}about", "")
        if bibliographic_admin is not None
        else "",
    }


def lookup_isbn(isbn: str) -> dict[str, str] | None:
    logger.info("ISBN lookup")

    query = urlencode(
        {
            "operation": "searchRetrieve",
            "query": f'isbn="{isbn}" AND dpid=iss-ndl-opac',
            "recordSchema": "dcndl",
            "recordPacking": "xml",
            "maximumRecords": "1",
        }
    )

    with urlopen(
        f"https://ndlsearch.ndl.go.jp/api/sru?{query}",
        timeout=_NDL_REQUEST_TIMEOUT_SECONDS,
    ) as response:
        xml = response.read().decode("utf-8-sig")
    logger.info("Bibliographic XML received")

    book = parse_isbn_response(xml, isbn)
    if book is not None:
        logger.info("Bibliographic record parsed")

    return book
