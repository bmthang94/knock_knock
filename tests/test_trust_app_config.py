"""信赖邀约配置项测试（需要 OD venv：one_dragon YamlOperator）。

绕过 ApplicationConfig.__init__（它会触碰 OD config 目录做迁移拷贝），
直接 YamlOperator.__init__ 到 tmp_path —— 测试不在 OD checkout 里写任何文件。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

OD_ROOT = Path(os.environ.get('OD_ROOT', '/Volumes/ExternalSSD/Developer/ZenlessZoneZero-OneDragon-mac'))
OD_SRC = OD_ROOT / 'src'
if str(OD_SRC) not in sys.path:
    sys.path.insert(0, str(OD_SRC))
if not OD_SRC.is_dir():
    pytest.skip('missing_prereq: OD src 不存在', allow_module_level=True)

from one_dragon.base.config.yaml_operator import YamlOperator

from knock_knock_mac.config import KnockKnockConfig


def _make_config(tmp_path: Path) -> KnockKnockConfig:
    config = KnockKnockConfig.__new__(KnockKnockConfig)
    YamlOperator.__init__(config, file_path=str(tmp_path / 'knock_knock_mac.yml'))
    return config


def test_defaults(tmp_path):
    config = _make_config(tmp_path)
    assert config.ben_trust_enabled is False
    assert config.ben_trust_period == '上午'


def test_roundtrip(tmp_path):
    config = _make_config(tmp_path)
    config.ben_trust_enabled = True
    config.ben_trust_period = '下午'
    config2 = _make_config(tmp_path)
    assert config2.ben_trust_enabled is True
    assert config2.ben_trust_period == '下午'


def test_invalid_period_returns_empty(tmp_path):
    config = _make_config(tmp_path)
    config.update('ben_trust_period', '半夜')  # 不在 BEN.periods 里
    assert config.ben_trust_period == ''


def test_default_config_unchanged_behavior(tmp_path):
    """默认配置不写任何东西也有 0.1.6 的原值。"""
    config = _make_config(tmp_path)
    assert config.daily_invite_limit == 3
    assert config.max_invite_attempts == 5
    assert config.continue_after_trust_full is False
