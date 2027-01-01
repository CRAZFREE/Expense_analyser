"""Local, non-persisting PDF diagnostic. Prints only structural information."""
import logging
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.utils.exceptions import PdfminerException


def inspect_pdf(path: Path, password: str) -> int:
    """Print safe diagnostic fields; do not extract text if copying is restricted."""
    previous_logging = logging.root.manager.disable
    logging.disable(logging.CRITICAL)
    try:
        with pdfplumber.open(path, password=password) as pdf:
            allowed = bool(pdf.doc.is_extractable)
            print("PDF opened successfully")
            print("Total pages:", len(pdf.pages))
            print("Text extraction permitted:", allowed)
            if not allowed:
                print("Text and table extraction skipped: restricted by PDF permissions")
                return 0
            if not pdf.pages:
                print("No pages detected")
                return 0
            page = pdf.pages[0]
            print("Text detected on first page:", bool((page.extract_text() or "").strip()))
            print("Tables detected on first page:", len(page.find_tables()))
            return 0
    except (PDFPasswordIncorrect, PdfminerException) as exc:
        if isinstance(exc, PDFPasswordIncorrect) or (
            exc.args and isinstance(exc.args[0], PDFPasswordIncorrect)
        ):
            print("Unable to open PDF: password missing or incorrect")
        else:
            print("Unable to inspect PDF: invalid or unsupported document")
        return 1
    except Exception:
        print("Unable to open or inspect PDF")
        return 1
    finally:
        logging.disable(previous_logging)


def main() -> int:
    try:
        path = Path(input("Enter PDF file path: ").strip().strip('"')).expanduser()
        if not path.is_file():
            print("PDF file not found")
            return 1
        with warnings.catch_warnings():
            # Do not fall back to a prompt that echoes a real password.
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Enter PDF password (hidden): ")
        return inspect_pdf(path, password)
    except (EOFError, KeyboardInterrupt, GetPassWarning):
        print("Diagnostic cancelled or secure password prompt unavailable")
        return 1
    except Exception:
        print("Unable to run PDF diagnostic")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
