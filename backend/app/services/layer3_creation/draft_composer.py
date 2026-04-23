"""
DraftComposer - 草稿创作器

基于角度、洞察、Persona人设生成小红书笔记草稿。
注入：PatternMatch.title_template + InsightBundle.key_facts + Persona.catchphrases
"""

from typing import Any, Dict, Optional

from ..external.deepseek_gateway import call_deepseek_json


def compose_draft(
    topic: str,
    angle: Dict[str, Any],
    insight_bundle: Dict[str, Any],
    use_ai: bool = True,
    persona: Optional[Dict[str, Any]] = None,
    pattern_match: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    创作笔记草稿

    Args:
        topic: 话题
        angle: 选定的角度（含hook/format/viral_pattern_match）
        insight_bundle: 洞察包（含key_facts/condensed_brief）
        use_ai: 是否使用AI
        persona: 账号人设（含tone/catchphrases/taboo_words）
        pattern_match: 匹配的爆款模式（含title_template）

    Returns:
        草稿内容（title, body, tags, images, format）
    """
    if not use_ai:
        hook = angle.get("hook", f"{topic}，我给你3个关键判断。")
        body = f"{hook}先看趋势，再看人设契合，最后看执行动作。按{angle.get('format', 'list')}结构发，收藏率通常更高。"
        return {
            "title": f"{_short_text(topic, 20)}：今天这条值得发",
            "body": body,
            "tags": [f"#{_short_text(topic, 8)}", "#运营", "#小红书"],
            "images": [],
            "format": angle.get("format", "list"),
        }

    # 构建 Persona 注入信息
    persona_section = ""
    if isinstance(persona, dict):
        tone = persona.get("tone", "")
        catchphrases = persona.get("catchphrases", [])
        taboo_words = persona.get("taboo_words", [])
        content_pillars = persona.get("content_pillars", [])
        if tone or catchphrases or taboo_words:
            persona_section = f"""
账号人设要求（必须遵守）：
- 语气风格：{tone}
- 固定口头语（必须在正文中自然使用1-2个）：{catchphrases}
- 禁忌词（绝对不能出现）：{taboo_words}
- 内容支柱方向：{content_pillars}"""

    # 构建 PatternMatch 标题模板
    pattern_section = ""
    if isinstance(pattern_match, dict):
        title_template = pattern_match.get("title_template", "")
        pattern_name = pattern_match.get("pattern_name", "")
        if title_template:
            pattern_section = f"""
爆款模式参考：
- 模式名称：{pattern_name}
- 标题模板：{title_template}（参考结构，不要照抄）"""

    # 构建 InsightBundle 关键事实
    key_facts = insight_bundle.get("key_facts", [])
    condensed_brief = insight_bundle.get("condensed_brief", "")
    insight_section = ""
    if key_facts or condensed_brief:
        insight_section = f"""
洞察数据（至少引用1个硬事实）：
- 关键事实：{key_facts[:3]}
- 核心摘要：{condensed_brief}"""

    prompt = f"""为小红书创作一篇笔记草稿：

话题：{topic}
角度：{angle.get('angle', '')}
开头钩子（第一句直接使用）：{angle.get('hook', '')}
内容格式：{angle.get('format', 'list')}
目标情绪：{angle.get('target_emotion', '共鸣')}
{insight_section}
{pattern_section}
{persona_section}

创作要求：
1. title: 标题（≤20字，使用钩子，参考爆款模式结构）
2. body: 正文（100-200字，第一句直接用上面的钩子，结构清晰可执行）
3. tags: 标签列表（3-5个，带#号）
4. format: 内容格式（list/story/data/question/opinion）

返回JSON格式。"""

    system_prompt = """你是小红书爆款内容创作专家（DraftComposer）。
严格遵守账号人设要求，自然融入固定口头语，绝对避开禁忌词。
输出必须是有效的JSON格式，包含title, body, tags, format字段。"""

    try:
        result = call_deepseek_json(prompt, system_prompt, role="draft_composer", temperature=0.8)
        if "tags" in result and isinstance(result["tags"], list):
            result["tags"] = [f"#{tag.lstrip('#')}" for tag in result["tags"]]
        return result
    except Exception:
        return compose_draft(topic, angle, insight_bundle, use_ai=False)


def _short_text(text: str, limit: int = 100) -> str:
    raw = " ".join((text or "").split())
    return raw[: max(20, min(limit, 120))]
