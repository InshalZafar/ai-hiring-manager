"""Scoring math, resume parsing and text checks."""
import docx
import fitz
import pytest

from conftest import skill
from multi_agent import utils as U

BODY = "Hina Khan, Python developer with five years of FastAPI experience."


def test_final_score_uses_the_weights():
    assert U.final_score(10, 0, 0, 0, 0)["overall"] == 3.5
    assert U.final_score(6, 8, 7, 9, 10)["overall"] == 7.35


@pytest.mark.parametrize("score,label", [(7.5, "Strong Match"), (7.4, "Moderate Match"),
                                         (5, "Moderate Match"), (4.9, "Weak Match")])
def test_recommendation_thresholds(score, label):
    assert U.final_score(score, score, score, score, score)["recommendation"] == label


def test_required_skills_count_twice_as_much_as_preferred():
    preferred = U.preferred_only(["Python"], ["Docker"])
    assert U.skills_subscore([skill("Python"), skill("Docker", "missing")], preferred) == 6.67
    assert U.skills_subscore([skill("Python", "missing"), skill("Docker")], preferred) == 3.33


def test_skill_in_both_lists_is_required():
    assert U.preferred_only(["Git"], ["GIT", "docker "]) == {"docker"}


def test_partial_and_empty_skill_scores():
    assert U.skills_subscore([skill("Python", "partial")]) == 5.0
    assert U.skills_subscore([]) == 0.0


@pytest.mark.parametrize("extracted,expected", [
    ("Hina Khan", "Hina Khan"), ("HINA  KHAN", "Hina Khan"),
    ("John Doe", None), ("N/A", None), ("", None),
])
def test_name_must_appear_in_the_resume(extracted, expected):
    assert U.name_from_resume(extracted, "HINA KHAN\nEngineer") == expected


def test_text_pdf_is_read(tmp_path):
    doc = fitz.open()
    doc.new_page().insert_text((50, 72), BODY)
    doc.save(tmp_path / "cv.PDF")
    assert "Python developer" in U.parse_resume(str(tmp_path / "cv.PDF"))


def test_scanned_pdf_is_refused(tmp_path):
    doc = fitz.open()
    doc.new_page().draw_rect((50, 50, 300, 300), fill=(0, 0, 0))
    doc.save(tmp_path / "scan.pdf")
    with pytest.raises(U.ResumeError, match="scanned"):
        U.check_resume_text(U.parse_resume(str(tmp_path / "scan.pdf")))


def test_docx_tables_are_read_in_order_without_duplicates(tmp_path):
    doc = docx.Document()
    doc.add_paragraph("Before")
    table = doc.add_table(2, 2)
    table.cell(0, 0).merge(table.cell(0, 1)).text = "Merged"
    table.cell(1, 0).text, table.cell(1, 1).text = "Left", "Right"
    doc.add_paragraph("After")
    doc.save(tmp_path / "cv.docx")
    lines = [line for line in U.parse_resume(str(tmp_path / "cv.docx")).split("\n") if line]
    assert lines == ["Before", "Merged", "Left", "Right", "After"]


def test_too_long_and_unsupported_resumes_are_refused():
    U.check_resume_text(BODY, 100)
    with pytest.raises(U.ResumeError, match="too long"):
        U.check_resume_text(BODY * 2, 100)
    with pytest.raises(U.ResumeError, match="Unsupported"):
        U.parse_resume("cv.png")
