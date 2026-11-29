"""Privacy-safe single-source selection for C business analysis.

Never concatenate documents from unrelated uploaded companies by default.
C receives only the specifically chosen document, plus the separate B
financial result already held in the app session.
"""
import hashlib


def document_names(documents):
    names = []
    for doc in documents or []:
        if not isinstance(doc, dict):
            continue
        name = str(doc.get("file_name") or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def company_source_text(documents, source_file):
    """Prepare text only from selected PDF; None means do not call AI."""
    if not source_file:
        return ""
    selected = [
        doc for doc in documents or []
        if isinstance(doc, dict)
        and doc.get("file_name") == source_file
        and str(doc.get("text") or "").strip()
    ]
    return "\n\n".join(
        f"자료명: {doc['file_name']}\n{doc['text']}"
        for doc in selected
    )


def source_fingerprint(source_file, text):
    material = (str(source_file or "") + "\0" + str(text or "")).encode("utf-8")
    return hashlib.sha256(material).hexdigest()
