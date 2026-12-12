"""测试公共路径设置：只负责把插件 checkout 根目录加入 sys.path。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def _default_language_zh():
    """界面语言重置为 zh：生产里 OD 启动时按用户设置 apply_ui_language，测试进程没有这个
    启动步骤，但个别用例可能间接把全局语言切成非中文（系统语言探测），导致断言中文的
    既有测试受执行顺序影响。需要其他语言的用例在自己内部显式设置即可。"""
    try:
        from one_dragon.utils import i18_utils
        i18_utils.update_default_lang('zh')
    except Exception:
        pass
    yield
