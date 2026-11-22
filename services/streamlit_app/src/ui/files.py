"""Files page: upload documents, list them, and view or delete one."""
from datetime import datetime

import streamlit as st

from api_client import (
    ApiError,
    DocumentSummary,
    delete_document,
    get_document,
    list_documents,
    upload_documents,
)
from ui.session import get_session_id


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / 1024 / 1024:.1f} MB"


def _show_document(session_id: str, summary: DocumentSummary) -> None:
    """Open a dialog with the document's extracted text and a delete button."""

    def body() -> None:
        try:
            document = get_document(session_id, summary["id"])
        except ApiError as e:
            st.error(f"Could not load document: {e}")
            return

        st.caption(f"{document['mime_type']} · {_format_size(document['size_bytes'])}")
        with st.container(height=400):
            st.text(document["text"])
        if st.button("Delete", type="primary", icon=":material/delete:"):
            try:
                delete_document(session_id, summary["id"])
            except ApiError as e:
                st.error(f"Delete failed: {e}")
                return
            # A full rerun closes the dialog and refreshes the table.
            st.rerun()

    # The title is per document, so the dialog is built here rather than decorated once.
    st.dialog(summary["filename"], width="large")(body)()


@st.dialog("Upload documents")
def _upload_dialog(session_id: str) -> None:
    """Process files as soon as they are picked, then close and refresh the table."""
    files = st.file_uploader(
        "Documents",
        type=["pdf", "png", "jpg", "jpeg"],
        accept_multiple_files=True,
        # Matches the API's per-file limit, so oversized files are refused before upload.
        max_upload_size=20,
        label_visibility="collapsed",
    )
    if not files:
        return
    try:
        with st.spinner("Processing documents..."):
            upload_documents(session_id, files)
    except ApiError as e:
        st.error(f"Upload failed: {e}")
        return
    # A full rerun closes the dialog, which drops the picked files so they are not sent twice.
    st.rerun()


def render_files() -> None:
    """Render the current session's documents with an upload button above them.

    Clicking a row opens a dialog with the document's text and a delete button.
    """
    session_id = get_session_id()
    # Streamlit's centered layout caps content at ~730px, too narrow for long
    # filenames, while the wide layout spans the whole screen and stays on after
    # switching pages. Raising the cap is scoped to this page's render.
    st.html("<style>[data-testid='stMainBlockContainer'] { max-width: 1100px; }</style>")

    title_column, button_column = st.columns([5, 1], vertical_alignment="bottom")
    title_column.title("Files")
    if button_column.button("Upload", icon=":material/upload:", type="primary", width="stretch"):
        _upload_dialog(session_id)

    try:
        documents = list_documents(session_id)
    except ApiError as e:
        st.error(f"Could not load documents: {e}")
        return

    # Streamlit keeps a table's selection across reruns, which would reopen the
    # dialog on every later interaction. A new key after each click resets it.
    table_version = st.session_state.setdefault("documents_table_version", 0)
    event = st.dataframe(
        # Column-oriented, so the headers still show while the table is empty.
        {
            "Name": [d["filename"] for d in documents],
            "Type": [d["mime_type"] for d in documents],
            "Size": [_format_size(d["size_bytes"]) for d in documents],
            "Uploaded": [
                datetime.fromisoformat(d["created_at"]).strftime("%Y-%m-%d %H:%M") for d in documents
            ],
        },
        key=f"documents_table_{table_version}",
        on_select="rerun",
        # Cell rather than row selection: rows are only selectable through a
        # checkbox column, while a cell is selected by clicking anywhere in the row.
        selection_mode="single-cell",
        hide_index=True,
        width="stretch",
    )
    if event.selection.cells:
        st.session_state["documents_table_version"] = table_version + 1
        row, _column = event.selection.cells[0]
        _show_document(session_id, documents[row])
