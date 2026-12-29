import copy
import json
from pathlib import Path

import pytest

from app.services.session_content import (
    DEFAULT_SESSION_CONTENT_PATH,
    SessionContentError,
    get_session_content,
    load_session_content,
)

CATALOG_PATH = Path(__file__).resolve().parents[1] / "seeds" / "catalog_units.json"


def _write(tmp_path: Path, content: object) -> Path:
    path = tmp_path / "session_content.json"
    path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    return path


def _valid_raw() -> dict:
    return {
        "py-setup": {
            "probe_question": "Câu hỏi kích hoạt?",
            "learn": {
                "why": "Vì sao cần học.",
                "key_points": ["Ý một", "Ý hai", "Ý ba"],
                "self_questions": ["Tự hỏi một?"],
            },
        }
    }


def test_default_content_covers_every_catalog_unit() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    catalog_ids = [unit["id"] for unit in catalog]
    content = load_session_content(expected_unit_ids=catalog_ids)
    assert set(content) == set(catalog_ids)
    probes = []
    learn_briefs = []
    for unit_id, item in content.items():
        assert item.probe_question
        assert item.learn.why
        assert 3 <= len(item.learn.key_points) <= 5, unit_id
        assert all(point.strip() for point in item.learn.key_points)
        assert 1 <= len(item.learn.self_questions) <= 2, unit_id
        assert all(question.strip() for question in item.learn.self_questions)
        probes.append(item.probe_question)
        learn_briefs.append((item.learn.why, item.learn.key_points, item.learn.self_questions))
    assert len(set(probes)) == len(probes)
    assert len(set(learn_briefs)) == len(learn_briefs)


def test_cached_content_validates_against_catalog() -> None:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    assert set(get_session_content()) == {unit["id"] for unit in catalog}


def test_invalid_item_is_not_reported_as_missing_unit(tmp_path: Path) -> None:
    raw = _valid_raw()
    raw["py-setup"]["learn"]["key_points"] = ["chỉ", "hai"]
    path = _write(tmp_path, raw)
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=path, expected_unit_ids=["py-setup"])
    errors = exc_info.value.errors
    assert any("learn.key_points phải có từ 3 đến 5 phần tử" in e for e in errors)
    assert not any("thiếu nội dung session" in e for e in errors)


def test_load_valid_file(tmp_path: Path) -> None:
    path = _write(tmp_path, _valid_raw())
    content = load_session_content(path=path)
    assert content["py-setup"].probe_question == "Câu hỏi kích hoạt?"
    assert content["py-setup"].learn.why == "Vì sao cần học."
    assert content["py-setup"].learn.key_points == ("Ý một", "Ý hai", "Ý ba")
    assert content["py-setup"].learn.self_questions == ("Tự hỏi một?",)


def test_expected_unit_ids_reports_missing_and_extra(tmp_path: Path) -> None:
    path = _write(tmp_path, _valid_raw())
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=path, expected_unit_ids=["py-setup", "py-syntax"])
    assert any("thiếu nội dung session cho unit: py-syntax" in e for e in exc_info.value.errors)

    raw = _valid_raw()
    raw["py-syntax"] = copy.deepcopy(raw["py-setup"])
    path2 = _write(tmp_path, raw)
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=path2, expected_unit_ids=["py-setup"])
    assert any("không thuộc catalog: py-syntax" in e for e in exc_info.value.errors)


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda item: item.pop("probe_question"), "thiếu trường probe_question"),
        (lambda item: item.update(probe_question="   "), "probe_question phải là chuỗi không rỗng"),
        (lambda item: item.update(extra=1), "trường lạ extra"),
        (lambda item: item.update(learn="sai"), "learn phải là object"),
        (lambda item: item["learn"].pop("why"), "learn thiếu trường why"),
        (lambda item: item["learn"].update(why=""), "learn.why phải là chuỗi không rỗng"),
        (
            lambda item: item["learn"].update(key_points=["a", "b"]),
            "learn.key_points phải có từ 3 đến 5 phần tử",
        ),
        (
            lambda item: item["learn"].update(key_points=["a", "b", "c", "d", "e", "f"]),
            "learn.key_points phải có từ 3 đến 5 phần tử",
        ),
        (
            lambda item: item["learn"].update(key_points=["a", "", "c"]),
            "learn.key_points chỉ được chứa chuỗi không rỗng",
        ),
        (
            lambda item: item["learn"].update(key_points="abc"),
            "learn.key_points phải là list chuỗi",
        ),
        (
            lambda item: item["learn"].update(self_questions=[]),
            "learn.self_questions phải có từ 1 đến 2 phần tử",
        ),
        (
            lambda item: item["learn"].update(self_questions=["a", "b", "c"]),
            "learn.self_questions phải có từ 1 đến 2 phần tử",
        ),
        (
            lambda item: item["learn"].update(self_questions=["a", " "]),
            "learn.self_questions chỉ được chứa chuỗi không rỗng",
        ),
        (lambda item: item["learn"].update(unknown=1), "learn có trường lạ unknown"),
    ],
)
def test_validate_item_errors(tmp_path: Path, mutate, expected: str) -> None:
    item = copy.deepcopy(_valid_raw()["py-setup"])
    mutate(item)
    path = _write(tmp_path, {"py-setup": item})
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=path)
    assert any(expected in e for e in exc_info.value.errors), exc_info.value.errors


def test_validate_top_level_errors(tmp_path: Path) -> None:
    path = _write(tmp_path, [])
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=path)
    assert any("JSON object theo unit_id" in e for e in exc_info.value.errors)

    path = _write(tmp_path, {"Bad_ID": _valid_raw()["py-setup"]})
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=path)
    assert any("slug hợp lệ" in e for e in exc_info.value.errors)

    path = _write(tmp_path, {"py-setup": "sai"})
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=path)
    assert any("phải là object" in e for e in exc_info.value.errors)


def test_invalid_json_and_missing_file(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{khong phai json", encoding="utf-8")
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=bad)
    assert any("không phải JSON hợp lệ" in e for e in exc_info.value.errors)

    missing = tmp_path / "khong-co.json"
    with pytest.raises(SessionContentError) as exc_info:
        load_session_content(path=missing)
    assert any("không đọc được file" in e for e in exc_info.value.errors)

    assert DEFAULT_SESSION_CONTENT_PATH.is_file()
