"""
Skill Loader - 按需加载 skill 的完整定义
"""
import re
import json
from pathlib import Path
from typing import Dict, List, Optional
from skill_registry import SkillMetadata


class SkillLoader:
    """动态加载 skill 的完整定义"""

    def __init__(self):
        self.loaded_skills: Dict[str, dict] = {}

    def load_skill(self, metadata: SkillMetadata) -> dict:
        """加载完整的 skill 定义"""
        if metadata.name in self.loaded_skills:
            return self.loaded_skills[metadata.name]

        skill_file = metadata.path / "SKILL.md"
        if not skill_file.exists():
            raise FileNotFoundError(f"SKILL.md not found at {skill_file}")

        with open(skill_file, 'r', encoding='utf-8') as f:
            content = f.read()

        # 提取 instructions（去掉 frontmatter）
        instructions = self._extract_instructions(content)

        # 提取 tool definitions
        tools = self._extract_tools(content)

        skill_def = {
            'name': metadata.name,
            'description': metadata.description,
            'instructions': instructions,
            'tools': tools,
            'metadata': metadata
        }

        self.loaded_skills[metadata.name] = skill_def
        print(f"✅ Loaded skill: {metadata.name}")

        return skill_def

    def _extract_instructions(self, content: str) -> str:
        """提取 SKILL.md 的 instructions 部分（去掉 frontmatter）"""
        # 移除 YAML frontmatter
        match = re.match(r'^---\s*\n.*?\n---\s*\n', content, re.DOTALL)
        if match:
            instructions = content[match.end():].strip()
        else:
            instructions = content.strip()

        return instructions

    def _extract_tools(self, content: str) -> List[dict]:
        """从 SKILL.md 中提取 tool definitions（JSON schema）"""
        tools = []

        # 查找 JSON code blocks
        json_blocks = re.findall(r'```json\s*\n(.*?)\n```', content, re.DOTALL)

        for block in json_blocks:
            try:
                tool_def = json.loads(block)
                if 'type' in tool_def and tool_def['type'] == 'function':
                    tools.append(tool_def)
            except json.JSONDecodeError:
                continue

        return tools
