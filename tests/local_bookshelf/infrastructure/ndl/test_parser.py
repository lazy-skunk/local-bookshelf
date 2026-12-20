import pytest

from local_bookshelf.infrastructure.ndl.parser import (
    _NAMESPACES,
    parse_isbn_response,
)

_ISBN = "9784000103435"


@pytest.fixture
def isbn_response_xml() -> str:
    namespaces = " ".join(
        f'xmlns:{prefix}="{uri}"' for prefix, uri in _NAMESPACES.items()
    )
    return f"""<searchRetrieveResponse xmlns="http://www.loc.gov/zing/srw/">
      <records><record><recordData><rdf:RDF {namespaces}>
        <dcndl:BibAdminResource rdf:about="https://ndlsearch.ndl.go.jp/books/1"/>
        <dcndl:BibResource>
          <dcterms:title>シリーズ</dcterms:title>
          <dcndl:volume>3</dcndl:volume>
          <dcndl:partInformation><rdf:Description>
            <dcterms:title>巻の書名</dcterms:title><dc:creator>著者</dc:creator>
          </rdf:Description></dcndl:partInformation>
          <dcterms:publisher><foaf:Agent><foaf:name>出版社</foaf:name></foaf:Agent></dcterms:publisher>
          <dcterms:subject><rdf:Description><rdf:value>主題</rdf:value></rdf:Description></dcterms:subject>
          <dcterms:tableOfContents><rdf:Description>
            <dcterms:title>第一章</dcterms:title>
          </rdf:Description></dcterms:tableOfContents>
          <dcndl:edition>第2版</dcndl:edition>
        </dcndl:BibResource>
        <dcndl:Item><dcterms:description>所蔵場所</dcterms:description></dcndl:Item>
      </rdf:RDF></recordData></record></records>
    </searchRetrieveResponse>"""


def test_parse_isbn_response_extracts_nested_metadata(
    isbn_response_xml: str,
) -> None:
    book = parse_isbn_response(isbn_response_xml, _ISBN)

    assert book is not None
    expected = {
        "title": "巻の書名（シリーズ）",
        "author": "著者",
        "publisher": "出版社",
        "subjects": "主題",
        "table_of_contents": "第一章",
        "url": "https://ndlsearch.ndl.go.jp/books/1",
        "source_xml": isbn_response_xml,
    }
    assert {field: getattr(book, field) for field in expected} == expected
    assert "第2版" in book.metadata_text
    assert "所蔵場所" not in book.metadata_text
