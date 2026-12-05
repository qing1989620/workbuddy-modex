"""scientific-illustrator adapter: honest host reporting + canonical prompts."""
from __future__ import annotations

from pathlib import Path

from ommw import illustration as ill


def test_status_reports_fields_without_crashing():
    st = ill.status()
    d = st.as_dict()
    for key in ("available", "repo", "node", "drawio", "powerpoint", "wps",
                "mcp_registered", "mcp_config", "notes"):
        assert key in d
    assert isinstance(st.notes, list)


def test_available_requires_repo_and_node():
    st = ill.status()
    assert st.available == bool(st.repo and st.node)


def test_prompt_is_canonical_per_host():
    pp = ill.prompt_for("powerpoint", title="图1 研究框架", figure_goal="说明四问递进")
    assert "Microsoft PowerPoint" in pp
    assert "图1 研究框架" in pp and "四问递进" in pp
    assert "不得把整图当图片贴入" in pp

    wps = ill.prompt_for("wps")
    assert "host_application 明确设为 wps" in wps
    assert "microsoft_powerpoint_used=false" in wps

    drawio = ill.prompt_for("drawio")
    assert ".drawio" in drawio and "2000 px" in drawio


def test_unknown_host_falls_back_to_powerpoint():
    text = ill.prompt_for("illustrator-9000")
    assert "Microsoft PowerPoint" in text


def test_prompt_embeds_output_path_and_images():
    text = ill.prompt_for("drawio", output_path="figures/mech.drawio",
                          reference_images=["figures/ref.png"])
    assert "figures/mech.drawio" in text
    assert "figures/ref.png" in text


def test_mcp_config_path_is_user_scoped():
    p = ill.mcp_config_path()
    assert p.name == "mcp.json" and ".workbuddy" in str(p)


def test_install_dry_run_plans_without_touching_disk(tmp_path):
    target = tmp_path / "vendor" / "scientific-illustrator"
    res = ill.install(dest=target, dry_run=True, register_mcp=True)
    assert res["dry_run"] is True
    assert res["cloned"] is False
    assert not target.exists()
    assert any("clone" in step for step in res["plan"])
    assert any("mcp.json" in step for step in res["plan"])
