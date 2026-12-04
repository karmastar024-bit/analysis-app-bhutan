import pytest
from scipy import stats
from streamlit.testing.v1 import AppTest

A = "10 12 14 15 18 20 22 19 17"; B = "8 9 12 13 14 15 16 11 10"

def _s():
    from pages import score_statistics; score_statistics.render()

def _go(test="t-test", scores=A, nums=None):
    at = AppTest.from_function(_s, default_timeout=60)
    at.run()
    rows = [f"{i},Student {i},{score}" for i, score in enumerate(scores.split(), 1)]
    data = "\n".join(["Student ID,Name,Total Score", *rows]).encode()
    at.file_uploader[0].set_value(("scores.csv", data, "text/csv")).run()
    if not at.radio or not any(r.key == "which_test" for r in at.radio):
        return at
    at.radio(key="which_test").set_value(test).run()
    for n in at.number_input:
        if nums and n.label in nums:
            n.set_value(nums[n.label])
    at.run()
    next(b for b in at.button if b.label == "Run test").click().run()
    return at


def metric(at, label):
    return next(m.value for m in at.metric if m.label == label)


def test_descriptive_and_simple_selector():
    at = _go(scores="1 2 2 3 3 4")
    assert not at.exception
    assert metric(at, "Mean") == "2.50"
    assert metric(at, "Median") == "2.50"
    assert at.radio(key="which_test").options == ["t-test", "z-test"]
    assert any("Mode" in str(df.value) for df in at.dataframe)
    assert len(at.get("vega_lite_chart")) + len(at.get("arrow_vega_lite_chart")) == 2


def test_one_sample_t():
    at = _go(nums={"Hypothesised mean (μ₀)": 12.0})
    assert not at.exception
    ref = stats.ttest_1samp([float(x) for x in A.split()], 12)
    assert metric(at, "Test statistic") == f"{ref.statistic:.3f}"


def test_one_sample_z_warns_about_sigma():
    at = _go("z-test", nums={"Hypothesised mean (μ₀)": 12.0, "KNOWN population SD (σ)": 4.0})
    assert not at.exception and metric(at, "Degrees of freedom") == "—"
    assert "known population" in " ".join(w.value for w in at.warning).lower()
    import numpy as np
    expected = (np.mean([float(x) for x in A.split()]) - 12) / (4 / 3)
    assert metric(at, "Test statistic") == f"{expected:.3f}"


def test_upload_is_shown_without_manual_entry():
    at = AppTest.from_function(_s, default_timeout=60).run()
    assert not at.exception and not at.text_area and not at.radio
    assert len(at.get("file_uploader")) == 1


@pytest.mark.parametrize("scores", ["5 5 5 5", "0.1 0.1 0.1"])
def test_identical_scores_friendly_error(scores):
    at = _go(scores=scores)
    assert not at.exception
    assert "identical" in " ".join(e.value for e in at.error)


def test_alpha_changes_significance_level_shown():
    at = _go(nums={"Significance level α": 0.10})
    assert metric(at, "Significance level α") == "0.1"


def test_template_round_trip_and_score_column(monkeypatch):
    from io import BytesIO
    from pathlib import Path
    from pages import score_statistics as page
    from utils.file_handlers import read_upload
    upload = BytesIO((Path(__file__).resolve().parents[1] / "templates" /
                      "score_statistics_template.xlsx").read_bytes())
    upload.name = "scores.xlsx"
    frame = read_upload(upload)
    assert list(frame.columns) == ["Student ID", "Student Name", "Total Scores"]
    monkeypatch.setattr(page.st, "file_uploader", lambda *a, **k: upload)
    assert page.score_input() == [52,68,74,81,65,90,77,61]

    for contents in (
        b"Name,Total Scores\nStudent A,12\n",
        b"Student ID,Name,Total Scores\n ,Student A,12\n",
        b"Student ID,Name,Total Scores\nA1,Student A,12\n a1 ,Student B,20\n",
        b"Student ID,Name,Total Scores\n001,Student A,-1\n",
        b"Student ID,Total Scores\n001,70\n",
        b"Student ID,Name,Q1\n001,Student A,70\n",
        b"Student ID,Name,Total Scores\n001,,70\n",
        b"Student ID,Name,Total Scores\n001,Student A,inf\n",
    ):
        invalid = BytesIO(contents)
        invalid.name = "scores.csv"
        monkeypatch.setattr(page.st, "file_uploader", lambda *a, **k: invalid)
        assert page.score_input() is None
