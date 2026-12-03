"""单细胞插件入口。

本插件的主体是 dashboard 后端（core/engine.py + dashboard/plugin_api.py）。
这里提供 register(ctx) 让 Hermes 能把插件装起来：

- 注册一个 **skill**（把搭建方法论送到 agent 手上，任何会话都能加载）
- 不注册 tool / hook：本插件不改变 agent 的行为，只在被调用时才工作
"""

from __future__ import annotations

import os

__version__ = "0.1.0"

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(PLUGIN_DIR, "core")


def register(ctx):
    """Hermes 插件入口。只做一件必要的事：把方法论作为 skill 注册进去。

    为什么要注册成 skill：
    使用者的用法是「让 agent 读方法论 → agent 造细胞」。
    skill 是 agent 能主动加载的东西；注册进来它才知道这套方法论存在。
    """
    skill_dir = os.path.join(PLUGIN_DIR, "skills", "single-cell-builder")
    if os.path.isdir(skill_dir) and hasattr(ctx, "register_skill"):
        try:
            ctx.register_skill(skill_dir)
        except Exception:
            # 注册失败不应阻止插件加载；dashboard 仍可用
            pass
