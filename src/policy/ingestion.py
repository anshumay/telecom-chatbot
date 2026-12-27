
from pathlib import Path
import re
import yaml


def parse_markdown_file(file_path: Path) -> dict:
    """Extract YAML frontmatter and Markdown content."""

    text = file_path.read_text(encoding="utf-8")

    match = re.match(
        r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z",
        text,
        flags=re.DOTALL,
    )

    if not match:
        raise ValueError(f"Missing YAML frontmatter: {file_path.name}")

    metadata = yaml.safe_load(match.group(1)) or {}
    content = match.group(2).strip()

    return {
        "metadata": metadata,
        "content": content,
        "filename": file_path.name,
    }


def split_into_sections(content: str) -> list[dict]:
    """Split Markdown content using heading boundaries."""

    sections = []
    current_heading = "Introduction"
    current_content = []

    for line in content.splitlines():
        heading_match = re.match(r"^(#{1,6})\s+(.+)$", line)

        if heading_match:
            if current_content:
                sections.append({
                    "section": current_heading,
                    "content": "\n".join(current_content).strip(),
                })

            current_heading = heading_match.group(2).strip()
            current_content = []
        else:
            current_content.append(line)

    if current_content:
        sections.append({
            "section": current_heading,
            "content": "\n".join(current_content).strip(),
        })

    return sections


def chunk_section(section: dict, max_chars: int = 1200) -> list[str]:
    """Group paragraphs without crossing section boundaries."""

    paragraphs = [
        p.strip()
        for p in re.split(r"\n\s*\n", section["content"])
        if p.strip()
    ]

    chunks = []
    current_chunk = ""

    for paragraph in paragraphs:
        if len(paragraph) > max_chars:
            if current_chunk:
                chunks.append(current_chunk)
                current_chunk = ""

            # Preserve long paragraphs rather than silently truncating them.
            chunks.append(paragraph)
            continue

        candidate = (
            f"{current_chunk}\n\n{paragraph}"
            if current_chunk else paragraph
        )

        if len(candidate) > max_chars:
            chunks.append(current_chunk)
            current_chunk = paragraph
        else:
            current_chunk = candidate

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def load_policy_documents(kb_dir: str) -> list[dict]:
    """Load current policies and produce metadata-rich chunks."""

    documents = []
    kb_path = Path(kb_dir)

    for file_path in sorted(kb_path.glob("*.md")):
        parsed = parse_markdown_file(file_path)
        metadata = parsed["metadata"]

        # Only current policies are eligible for retrieval.
        if str(metadata.get("status", "")).lower() != "current":
            continue

        required_fields = {"id", "version", "title", "status"}
        missing = required_fields - metadata.keys()

        if missing:
            raise ValueError(
                f"{file_path.name} is missing metadata: {missing}"
            )

        sections = split_into_sections(parsed["content"])

        for section in sections:
            if not section["content"]:
                continue

            for index, chunk in enumerate(chunk_section(section)):
                documents.append({
                    "chunk_id": (
                        f"{metadata['id']}_v{metadata['version']}_"
                        f"{len(documents)}"
                    ),
                    "document_id": metadata["id"],
                    "title": metadata["title"],
                    "version": metadata["version"],
                    "status": metadata["status"],
                    "effective_date": metadata.get("effective_date"),
                    "section": section["section"],
                    "chunk_index": index,
                    "text": chunk,
                    "source": file_path.name,
                })

    return documents


if __name__ == "__main__":
    kb_dir = Path(__file__).resolve().parents[2] / "data" / "kb"

    documents = load_policy_documents(str(kb_dir))

    print(f"Current policy chunks: {len(documents)}")
    print(
        "Unique current policies:",
        len({doc["document_id"] for doc in documents})
    )

    for doc in documents:
        print(
            f"{doc['document_id']} v{doc['version']} | "
            f"{doc['section']} | {doc['chunk_id']}"
        )
