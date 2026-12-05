"""Playbook routing: hit / miss / negative-suppression, deterministic and auditable."""
from __future__ import annotations

import json

from ommw import playbook as pb
from ommw.paths import core_root

BASE = core_root() / "knowledge_base" / "competition_playbooks"

C26 = "微网 光伏 储能 购电 弃光 分时电价 10 min 紧急购电 日前 滚动优化 负荷 SOC 充放电"
C25 = "NIPT 胎儿 孕周 染色体 Y染色体 BMI 无创产前 检测时点 达标 删失 生存分析"
B26 = "干扰源 机器狗 测向 示向度 清除 频谱 定位区域 覆盖 楔形 半平面 交会 GDOP"
OTHER = "某城市空气质量预测与污染源治理成本优化，需要给出分级减排方案"


def test_registry_lists_three_playbooks_with_files():
    reg = pb.load_registry(BASE)
    assert len(reg.playbooks) == 3
    for p in reg.playbooks:
        assert p.path(reg.base).exists(), p.id
        assert len(p.strong) >= 6, f"{p.id} needs >=6 strong fingerprints"
        assert p.negative, f"{p.id} needs negative fingerprints"


def test_hits_each_playbook():
    for text, expected in ((C26, "cumcm-2026-c"), (C25, "cumcm-2025-c"), (B26, "cumcm-2026-b")):
        doc = pb.match_text(text, BASE)
        assert doc["mode"] == "hit", (expected, doc)
        assert doc["playbook"] == expected
        assert doc["score"] >= doc["threshold"]
        assert doc["must_recompute"] is True
        assert doc["reuse_policy"] == "structure-and-language-only"
        assert len(doc["strong_hits"]) >= 2


def test_unrelated_problem_falls_back_to_common():
    doc = pb.match_text(OTHER, BASE)
    assert doc["mode"] == "common"
    assert doc["playbook"] == "_common"
    assert doc["candidates"]


def test_negative_fingerprints_suppress_confident_matches():
    mixed = "微网 光伏 储能 购电 NIPT 胎儿 BMI 孕周"
    doc = pb.match_text(mixed, BASE)
    assert doc["mode"] == "common", doc
    top = doc["candidates"][0]
    assert top["negative_hits"], "mixed text must register negative hits"


def test_explicit_year_problem_bonus():
    doc = pb.match_text("2026 年 C 题，请完成下列任务", BASE)
    assert doc["candidates"][0]["playbook"] == "cumcm-2026-c"
    assert doc["candidates"][0]["explicit"] is True


def test_match_is_deterministic():
    a = pb.match_text(C26, BASE)
    b = pb.match_text(C26, BASE)
    for k in ("mode", "playbook", "score", "strong_hits", "reason"):
        assert a[k] == b[k]


def test_show_returns_playbook_body():
    meta, body = pb.load_playbook("cumcm-2026-c", BASE)
    assert meta is not None and meta.id == "cumcm-2026-c"
    assert "建模主线" in body and "章节配置" in body
    meta2, common = pb.load_playbook("_common", BASE)
    assert meta2 is None and "公共推进顺序" in common


def test_list_is_json_serialisable():
    rows = pb.list_playbooks(BASE)
    json.dumps(rows, ensure_ascii=False)
    assert all(r["exists"] for r in rows)


def test_forced_activation_is_honest():
    doc = pb.forced_activation("cumcm-2026-b", BASE)
    assert doc["mode"] == "hit" and doc["playbook"] == "cumcm-2026-b"
    assert doc.get("forced") is True
    assert "用户显式指定" in doc["reason"]
    assert doc["must_recompute"] is True


def test_forced_activation_of_unknown_id_falls_back():
    doc = pb.forced_activation("cumcm-2099-z", BASE)
    assert doc["mode"] == "common"
    assert "not found" in doc["reason"]
