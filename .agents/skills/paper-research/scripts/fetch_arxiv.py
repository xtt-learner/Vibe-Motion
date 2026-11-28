"""Fetch arXiv metadata (and optional PDF) into an episode's research folder."""
from __future__ import annotations

import argparse
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path


ARXIV_NS = {"atom": "http://www.w3.org/2005/Atom"}


def extract_arxiv_id(query: str) -> str | None:
    match = re.search(r"(\d{4}\.\d{4,5}(?:v\d+)?)", query)
    return match.group(1) if match else None


def fetch_arxiv(query: str, out_dir: Path, download_pdf: bool = False) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    arxiv_id = extract_arxiv_id(query)
    if arxiv_id:
        api_url = f"http://export.arxiv.org/api/query?id_list={urllib.parse.quote(arxiv_id)}"
    else:
        api_url = (
            "http://export.arxiv.org/api/query?search_query=all:"
            + urllib.parse.quote(query)
            + "&max_results=3"
        )

    req = urllib.request.Request(api_url, headers={"User-Agent": "PaperVideoStudio/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        xml_bytes = resp.read()

    root = ET.fromstring(xml_bytes)
    entry = root.find("atom:entry", ARXIV_NS)
    if entry is None:
        raise RuntimeError(f"No arXiv entry found for query: {query}")

    raw_id = entry.findtext("atom:id", default="", namespaces=ARXIV_NS).strip()
    title = " ".join(entry.findtext("atom:title", default="", namespaces=ARXIV_NS).split())
    summary = " ".join(entry.findtext("atom:summary", default="", namespaces=ARXIV_NS).split())
    published = entry.findtext("atom:published", default="", namespaces=ARXIV_NS).strip()
    authors = [
        a.findtext("atom:name", default="", namespaces=ARXIV_NS).strip()
        for a in entry.findall("atom:author", ARXIV_NS)
    ]
    resolved_id = extract_arxiv_id(raw_id) or arxiv_id or "unknown"
    pdf_url = f"https://arxiv.org/pdf/{resolved_id}.pdf"

    meta = {
        "query": query,
        "arxiv_id": resolved_id,
        "title": title,
        "authors": authors,
        "published": published,
        "abs_url": raw_id,
        "pdf_url": pdf_url,
        "summary": summary,
    }

    if download_pdf and resolved_id != "unknown":
        pdf_path = out_dir / f"{resolved_id}.pdf"
        if not pdf_path.exists():
            pdf_req = urllib.request.Request(pdf_url, headers={"User-Agent": "PaperVideoStudio/1.0"})
            with urllib.request.urlopen(pdf_req, timeout=60) as pdf_resp:
                pdf_path.write_bytes(pdf_resp.read())
        meta["local_pdf"] = str(pdf_path)

    out_file = out_dir / "paper_meta.json"
    out_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch arXiv paper metadata for PaperVideoStudio.")
    parser.add_argument("--query", required=True, help="arXiv ID, URL, or paper title")
    parser.add_argument("--out-dir", required=True, help="Target research directory")
    parser.add_argument("--download-pdf", action="store_true", help="Also download PDF")
    args = parser.parse_args()
    meta = fetch_arxiv(args.query, Path(args.out_dir), download_pdf=args.download_pdf)
    print(json.dumps(meta, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
