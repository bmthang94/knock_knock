"""插件自带的界面翻译（机制与 bagel_mac/i18n.py 一致）。

主程序的 ``gt`` 只读主程序自己的文案目录，不认识插件的字符串，
所以插件另放一份 ``assets/i18n/<语言>.yml``（中文原文 → 译文）扁平词典。

查找顺序：语言是中文 → 返回原文；否则插件词典 → 主程序 ``gt`` → 原文。
词典缺失、语言不认识、OD 环境不可用都回退中文原文。

只在显示时调用 ``tr``，配置值、节点状态、OCR 目标等内部字符串保持中文原文。
"""

from __future__ import annotations

from pathlib import Path

import yaml

_catalog_cache: dict[str, dict[str, str]] = {}
"""已加载的词典缓存，键为语言代码。"""


def current_lang() -> str:
    """当前界面语言代码，跟随主程序的语言设置；OD 环境不可用时按中文处理。"""
    try:
        from one_dragon.utils import i18_utils
        return i18_utils.get_default_lang()
    except Exception:
        return 'zh'


def _is_zh(lang: str) -> bool:
    """判断语言代码是否中文（``zh`` 及 ``zh-CN`` 这类前缀）。"""
    return lang == 'zh' or lang.startswith('zh')


def _load_catalog(lang: str) -> dict[str, str]:
    """按语言代码加载插件词典；文件缺失或内容不是扁平字典时返回空表。"""
    if lang in _catalog_cache:
        return _catalog_cache[lang]
    catalog: dict[str, str] = {}
    path = Path(__file__).parent / 'assets' / 'i18n' / f'{lang}.yml'
    if path.is_file():
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
        if isinstance(data, dict):
            catalog = {str(k): str(v) for k, v in data.items() if v is not None}
    _catalog_cache[lang] = catalog
    return catalog


def tr(msg: str) -> str:
    """把插件的中文原文翻成当前语言；找不到译文时保持原文。

    Args:
        msg: 代码里的中文字符串原文。

    Returns:
        当前语言下应显示的文本。
    """
    if not msg:
        return msg
    lang = current_lang()
    if _is_zh(lang):
        return msg
    translated = _load_catalog(lang).get(msg)
    if translated:
        return translated
    try:
        from one_dragon.utils.i18_utils import gt
        return gt(msg)
    except Exception:
        return msg
