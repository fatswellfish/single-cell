"""启动指令 —— 唯一真源

三套入口（desktop / dashboard / CLI）都必须调这里，不许各自拼一份。
之前两处副本靠验证脚本比对防漂移，现在是同一个函数，从结构上消除漂移。

文案全部来自 locales/<lang>.yaml，代码里不出现自然语言。
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import i18n  # noqa: E402

SKILL_HINT = "single-cell-builder"

_STEP_KEYS = ("prompt.step1", "prompt.step2", "prompt.step3",
              "prompt.step4", "prompt.step5",
              "prompt.step6", "prompt.step7", "prompt.step8")


def build_prompt(name: str, lang: str | None = None) -> str:
    """生成投给 agent 的启动指令。"""
    L = i18n.t
    parts = [
        L("prompt.intro", lang=lang, name=name, skill=SKILL_HINT),
        "",
        L("prompt.steps_header", lang=lang),
    ]
    parts += [L(k, lang=lang) for k in _STEP_KEYS]
    parts += ["", L("prompt.discipline", lang=lang)]
    return "\n".join(parts)


def unnamed(lang: str | None = None) -> str:
    return i18n.t("prompt.unnamed", lang=lang)
