"""
Skill Registry - 扫描和索引 skills 的 metadata
"""
import re
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass


@dataclass
class SkillMetadata:
    """Skill 的元数据"""
    name: str
    description: str
    path: Path
    allowed_tools: Optional[List[str]] = None
    model: Optional[str] = None


class SkillRegistry:
    """管理 skills 的注册表"""

    def __init__(self, skills_dir: str = ".claude/skills"):
        self.skills_dir = Path(skills_dir)
        self.skills: Dict[str, SkillMetadata] = {}

    def scan_skills(self) -> Dict[str, SkillMetadata]:
        """扫描所有 skills 并提取 metadata"""
        if not self.skills_dir.exists():
            print(f"⚠️  Skills directory not found: {self.skills_dir}")
            return {}

        for skill_path in self.skills_dir.iterdir():
            if not skill_path.is_dir():
                continue

            skill_file = skill_path / "SKILL.md"
            if not skill_file.exists():
                continue

            metadata = self._parse_metadata(skill_file, skill_path)
            if metadata:
                self.skills[metadata.name] = metadata

        print(f"📚 Loaded {len(self.skills)} skill(s): {list(self.skills.keys())}")
        return self.skills

    def _parse_metadata(self, skill_file: Path, skill_path: Path) -> Optional[SkillMetadata]:
        """解析 SKILL.md 的 YAML frontmatter"""
        try:
            with open(skill_file, 'r', encoding='utf-8') as f:
                content = f.read()

            # 提取 YAML frontmatter
            match = re.match(r'^---\s*\n(.*?)\n---\s*\n', content, re.DOTALL)
            if not match:
                print(f"⚠️  No frontmatter found in {skill_file}")
                return None

            frontmatter = match.group(1)
            metadata = self._parse_yaml(frontmatter)

            if 'name' not in metadata or 'description' not in metadata:
                print(f"⚠️  Missing required fields in {skill_file}")
                return None

            return SkillMetadata(
                name=metadata['name'],
                description=metadata['description'],
                path=skill_path,
                allowed_tools=metadata.get('allowed-tools'),
                model=metadata.get('model')
            )

        except Exception as e:
            print(f"❌ Error parsing {skill_file}: {e}")
            return None

    def _parse_yaml(self, yaml_text: str) -> Dict[str, any]:
        """简单的 YAML 解析器（仅支持基本字段）"""
        result = {}
        current_key = None

        for line in yaml_text.split('\n'):
            line = line.strip()
            if not line:
                continue

            # 解析 key: value
            if ':' in line and not line.startswith('-'):
                key, value = line.split(':', 1)
                key = key.strip()
                value = value.strip()

                # 处理列表开始
                if value == '' or value.startswith('['):
                    if value.startswith('[') and value.endswith(']'):
                        # 内联列表: [item1, item2]
                        items = value[1:-1].split(',')
                        result[key] = [item.strip() for item in items]
                    else:
                        current_key = key
                        result[key] = []
                else:
                    result[key] = value
                    current_key = None

            # 解析列表项
            elif line.startswith('-') and current_key:
                item = line[1:].strip()
                if isinstance(result[current_key], list):
                    result[current_key].append(item)

        return result

    def get_skill(self, name: str) -> Optional[SkillMetadata]:
        """根据名称获取 skill"""
        return self.skills.get(name)
