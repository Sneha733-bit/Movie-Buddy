"""Phase 0 setup verification tests."""

from pathlib import Path
import openpyxl


ROOT_DIR = Path(__file__).resolve().parent.parent


def test_required_directories_exist():
    for folder in ["src", "scripts", "tests", "chroma_db", "Data", "docs"]:
        assert (ROOT_DIR / folder).is_dir(), f"Missing directory: {folder}"


def test_gitignore_hides_env():
    gitignore = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    lines = [line.strip() for line in gitignore.splitlines()]
    assert ".env" in lines, ".env must be listed in .gitignore"


def test_dataset_exists_and_readable():
    xlsx_path = ROOT_DIR / "Data" / "movie_buddy_starter_3000.xlsx"
    assert xlsx_path.is_file(), "Starter Excel dataset is missing"
    wb = openpyxl.load_workbook(xlsx_path, read_only=True)
    assert set(["Titles", "Where to watch", "Data dictionary", "Sources and credits"]).issubset(
        set(wb.sheetnames)
    )
    wb.close()


def test_core_packages_importable():
    import fastembed  # noqa: F401
    import chromadb  # noqa: F401
    import groq  # noqa: F401
    import pandas  # noqa: F401
    import dotenv  # noqa: F401
    import streamlit  # noqa: F401

