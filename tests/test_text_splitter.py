from src.ingestion.text_splitter import create_chunks


def test_chunks_preserve_page_and_metadata():
    pages = [{"page_number": 7, "text": "INTRODUCTION\n\n" + ("Research evidence matters. " * 250)}]
    chunks = create_chunks(pages, chunk_size=80, chunk_overlap=10)
    assert len(chunks) > 1
    assert all(item["page_number"] == 7 for item in chunks)
    assert all("chunk_index" in item and "section" in item for item in chunks)


def test_empty_pages():
    assert create_chunks([]) == []
