"""
Dynamic Skills Agent - 动态 skill 加载的 agent 实现
"""
import os
import sys
import json
from pathlib import Path
from openai import OpenAI
from typing import List, Dict

# 添加当前目录到 Python path
sys.path.insert(0, str(Path(__file__).parent))

from skill_registry import SkillRegistry
from skill_loader import SkillLoader

# 导入 memory backend（如果加载了 memory skill）
sys.path.insert(0, str(Path(__file__).parent / ".claude/skills/memory"))


BASE_SYSTEM_PROMPT = """You are a helpful AI assistant with access to dynamic skills.

## Available Skills

You have access to the following skills (name and description only):

{skill_metadata}

## How to Use Skills

When you need a skill's capabilities:
1. First call the `load_skill` tool with the skill name to load its full instructions
2. After loading, you'll receive the complete skill documentation
3. Then follow the skill's instructions to use its tools

Skills are loaded on-demand to optimize context usage. Only load skills when you actually need them."""


class DynamicSkillsAgent:
    """支持动态 skill 加载的 agent"""

    def __init__(self, base_url: str = None, api_key: str = "EMPTY"):
        # 初始化 OpenAI client
        self.base_url = base_url or os.environ.get("LLM_BASE_URL", "http://10.80.12.217:8012/v1")
        self.client = OpenAI(api_key=api_key, base_url=self.base_url)

        # 初始化 skill 系统
        self.registry = SkillRegistry()
        self.loader = SkillLoader()

        # 扫描所有 skills（只加载 metadata）
        self.registry.scan_skills()

        # 已加载的完整 skills
        self.loaded_skills: Dict[str, dict] = {}

        # 工具后端
        self.tool_backends = {}

        # 对话历史
        self.messages = []

        print(f"🔗 Connected to: {self.base_url}")
        print("🤖 Dynamic Skills Agent Ready")

    def _get_skill_metadata_text(self) -> str:
        """获取所有 skills 的 metadata 文本"""
        lines = []
        for name, skill in self.registry.skills.items():
            lines.append(f"- **{name}**: {skill.description}")
        return "\n".join(lines)

    def _load_skill_backend(self, skill_name: str):
        """加载 skill 的后端实现"""
        if skill_name == "memory":
            from memory_backend import MemoryToolBackend
            self.tool_backends["memory"] = MemoryToolBackend()
            print(f"🧠 Memory backend initialized")

    def _handle_load_skill(self, skill_name: str) -> str:
        """处理 load_skill tool 的调用"""
        # 检查 skill 是否存在
        skill_metadata = self.registry.get_skill(skill_name)
        if not skill_metadata:
            available = ", ".join(self.registry.skills.keys())
            return f"Error: Skill '{skill_name}' not found. Available skills: {available}"

        # 检查是否已加载
        if skill_name in self.loaded_skills:
            return f"Skill '{skill_name}' is already loaded. You can now use its tools."

        # 加载完整的 skill
        try:
            skill_def = self.loader.load_skill(skill_metadata)
            self.loaded_skills[skill_name] = skill_def

            # 加载对应的后端
            self._load_skill_backend(skill_name)

            # 返回完整的 skill instructions
            return f"Successfully loaded skill '{skill_name}'.\n\n{skill_def['instructions']}"

        except Exception as e:
            return f"Error loading skill '{skill_name}': {str(e)}"

    def _build_messages(self) -> List[Dict]:
        """构造消息（包含 metadata 和已加载 skills 的 instructions）"""
        # 构造 system prompt（包含 metadata）
        skill_metadata_text = self._get_skill_metadata_text()
        system_prompt = BASE_SYSTEM_PROMPT.format(skill_metadata=skill_metadata_text)

        # 如果有已加载的 skills，添加它们的 instructions
        if self.loaded_skills:
            system_prompt += "\n\n## Loaded Skills\n\n"
            system_prompt += "The following skills have been loaded and are ready to use:\n\n"
            for skill_name, skill_def in self.loaded_skills.items():
                system_prompt += f"### {skill_name.upper()} Skill\n\n"
                system_prompt += skill_def['instructions'] + "\n\n"

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(self.messages)

        return messages

    def _get_tools(self) -> List[Dict]:
        """获取当前可用的 tools（load_skill + 已加载 skills 的 tools）"""
        tools = []

        # 添加 load_skill tool
        tools.append({
            "type": "function",
            "function": {
                "name": "load_skill",
                "description": "Load a skill to access its full instructions and tools. Call this when you need a skill's capabilities.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "skill_name": {
                            "type": "string",
                            "description": "Name of the skill to load"
                        }
                    },
                    "required": ["skill_name"]
                }
            }
        })

        # 添加已加载 skills 的 tools
        for skill_def in self.loaded_skills.values():
            tools.extend(skill_def['tools'])

        return tools

    def _execute_tool(self, tool_name: str, args: Dict) -> str:
        """执行工具调用"""
        # 处理 load_skill tool
        if tool_name == "load_skill":
            return self._handle_load_skill(args.get("skill_name"))

        # 处理其他 tools
        if tool_name in self.tool_backends:
            return self.tool_backends[tool_name].execute(args)
        else:
            return f"Error: Tool backend '{tool_name}' not found"

    def chat(self, user_input: str) -> str:
        """处理用户输入"""
        # 添加用户消息
        self.messages.append({"role": "user", "content": user_input})

        # 进入 agent loop
        while True:
            # 构造请求
            messages = self._build_messages()
            tools = self._get_tools()

            # 发送请求
            try:
                if tools:
                    completion = self.client.chat.completions.create(
                        model="model-name",
                        messages=messages,
                        tools=tools,
                        tool_choice="auto"
                    )
                else:
                    completion = self.client.chat.completions.create(
                        model="model-name",
                        messages=messages
                    )
            except Exception as e:
                return f"❌ API Error: {e}"

            response_message = completion.choices[0].message

            # 如果没有 tool calls，返回结果
            if not response_message.tool_calls:
                self.messages.append({
                    "role": "assistant",
                    "content": response_message.content
                })
                return response_message.content

            # 处理 tool calls
            self.messages.append(response_message)

            for tool_call in response_message.tool_calls:
                tool_name = tool_call.function.name
                args = json.loads(tool_call.function.arguments)

                if tool_name == "load_skill":
                    print(f"\n[🔧 Loading Skill] {args.get('skill_name')}")
                else:
                    print(f"\n[🔧 Tool Call] {tool_name}: {args.get('command', '')} {args.get('path', '')}")

                # 执行工具
                result = self._execute_tool(tool_name, args)

                if tool_name == "load_skill":
                    print(f"[✅ Loaded] {args.get('skill_name')}")
                else:
                    print(f"[📄 Result] {result[:100]}{'...' if len(result) > 100 else ''}")

                # 添加工具结果
                self.messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": tool_name,
                    "content": result
                })

            # 继续循环，让 LLM 处理工具结果

    def run(self):
        """运行交互式会话"""
        print("\n💬 Type 'quit' to exit, 'reset' to clear conversation history\n")

        while True:
            try:
                user_input = input("\nYou: ").strip()

                if not user_input:
                    continue

                if user_input.lower() in ['quit', 'exit']:
                    print("👋 Goodbye!")
                    break

                if user_input.lower() == 'reset':
                    self.messages.clear()
                    print("🔄 Conversation reset")
                    continue

                # 处理消息
                response = self.chat(user_input)
                print(f"\nAI: {response}")

            except KeyboardInterrupt:
                print("\n\n👋 Interrupted. Goodbye!")
                break
            except Exception as e:
                print(f"\n❌ Error: {e}")


def main():
    """主函数"""
    agent = DynamicSkillsAgent()
    agent.run()


if __name__ == "__main__":
    main()
