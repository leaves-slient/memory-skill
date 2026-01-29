# Dynamic Skills Agent

一个借鉴 Claude Code Skills 设计思路的**两级动态加载系统**，支持任何 OpenAI 兼容的 LLM API。

## 特性

- **两级加载机制**：启动时只加载 metadata，LLM 按需请求加载完整 skills
- **LLM 自主决策**：由 LLM 自己决定何时加载和使用哪个 skill（非关键词匹配）
- **通用性**：支持任何 OpenAI 格式的 API（不限于 Claude）
- **可扩展**：添加新 skill 只需在 `.claude/skills/` 目录下创建新文件夹
- **标准化**：遵循 Claude Code Skills 的规范和最佳实践

## 项目结构

```
memory-try/
├── .claude/
│   └── skills/
│       └── memory/              # Memory skill
│           ├── SKILL.md         # Skill 定义
│           └── memory_backend.py # 后端实现
├── agent.py                     # 主程序
├── skill_registry.py            # Skill 注册表
├── skill_loader.py              # Skill 加载器
└── requirements.txt             # 依赖
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 LLM API

设置环境变量（可选）：

```bash
export LLM_BASE_URL="http://your-api-endpoint/v1"
```

### 3. 运行 Agent

```bash
python agent.py
```

### 4. 体验 Memory Skill

```
You: 记住我喜欢用 Python 写代码

[🔧 Loading Skill] memory
✅ Loaded skill: memory
🧠 Memory backend initialized
[🔧 Tool Call] memory: create user_preferences.txt

AI: 好的，我已经记住了你喜欢用Python写代码。
```

## 两级加载机制

借鉴 [Claude Code Skills 的官方设计](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)：

### Level 1: Metadata 加载（启动时）

启动时只加载 skill 的 **name** 和 **description**：

```python
registry = SkillRegistry()
registry.scan_skills()  # 只读取 YAML frontmatter
# 📚 Loaded 1 skill(s): ['memory']
```

**优势**：
- 快速启动
- 最小化 context 使用（每个 skill ~100 tokens）
- LLM 能看到所有可用 skills 的概览

### Level 2: 完整加载（按需）

LLM 通过 `load_skill` tool **主动请求**加载完整的 skill：

```
用户说 "记住我喜欢Python"
  ↓
LLM 分析：需要存储信息
  ↓
LLM 调用: load_skill(skill_name="memory")
  ↓
加载完整 SKILL.md + tool definitions
  ↓
LLM 使用 memory tool 存储信息
```

**关键点**：
- ✅ **LLM 自己决定**何时加载（不是关键词匹配）
- ✅ 只有被使用的 skills 占用 context
- ✅ 符合 Claude 官方设计理念

## 工作流程

```
┌─────────────────────────────────────────────────┐
│                启动 Agent                        │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│        扫描 .claude/skills/ 目录                 │
│        只加载 metadata (name + description)      │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│            构造 System Prompt                    │
│    包含所有 skills 的简短描述 + load_skill tool  │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│               用户输入问题                        │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│          发送给 LLM (OpenAI API)                 │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│     LLM 决定：我需要 memory skill！              │
│     调用 load_skill(skill_name="memory")         │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│        加载完整 SKILL.md                         │
│        返回 instructions + tool definitions      │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│     LLM 阅读完整 instructions                    │
│     调用 memory tool 执行操作                    │
└────────────────────┬────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────┐
│            返回结果给用户                         │
└─────────────────────────────────────────────────┘
```

## 创建新 Skill

### 1. 创建目录结构

```bash
mkdir -p .claude/skills/your-skill
```

### 2. 编写 SKILL.md

**重要**：description 要写清楚，让 LLM 知道何时使用这个 skill。

```markdown
---
name: your-skill
description: Clear description of what this skill does and when to use it. Include natural keywords users might say.
---

# Your Skill

## When to Use

Explain when the LLM should use this skill...

## Tool Schema

\`\`\`json
{
  "type": "function",
  "function": {
    "name": "your_tool",
    "description": "Tool description",
    "parameters": {
      "type": "object",
      "properties": {
        "param": {
          "type": "string",
          "description": "Parameter description"
        }
      },
      "required": ["param"]
    }
  }
}
\`\`\`

## Usage Protocol

1. Step-by-step guide for the LLM...
2. Best practices...
3. Examples...
```

### 3. 实现后端逻辑

在 `.claude/skills/your-skill/` 下创建 backend：

```python
# your_skill_backend.py
class YourSkillBackend:
    def execute(self, args):
        # 实现你的逻辑
        return "result"
```

在 `agent.py` 的 `_load_skill_backend()` 中注册：

```python
def _load_skill_backend(self, skill_name: str):
    if skill_name == "your-skill":
        from your_skill_backend import YourSkillBackend
        self.tool_backends["your-tool"] = YourSkillBackend()
```

### 4. 重启 Agent

新 skill 会自动被发现！

```bash
python agent.py
# 📚 Loaded 2 skill(s): ['memory', 'your-skill']
```

## Memory Skill 详解

### 可用命令

- `view` - 查看文件或目录
- `create` - 创建新文件
- `str_replace` - 替换文本
- `insert` - 插入文本
- `delete` - 删除文件
- `rename` - 重命名文件

### 完整示例对话

```
You: 记住我喜欢 Python 写代码

[🔧 Loading Skill] memory           ← LLM 主动加载 memory skill
✅ Loaded skill: memory
🧠 Memory backend initialized

[🔧 Tool Call] memory: view         ← LLM 先检查现有记忆
[📄 Result] Directory listing for :

[🔧 Tool Call] memory: create user_preferences.txt  ← LLM 创建文件
[📄 Result] File created: user_preferences.txt

AI: 没问题！我已经记住了你喜欢用Python写代码。这个信息已经保存在我的记忆系统中。

---

You: 我之前说过什么？

[🔧 Tool Call] memory: view user_preferences.txt   ← LLM 读取记忆
[📄 Result] 用户偏好设置
================
编程语言偏好：
- Python (主要编程语言)

AI: 你之前告诉我你喜欢用 Python 写代码。
```

## 与 Claude Code Skills 的对比

| 特性 | Claude Code Skills | 本实现 |
|------|-------------------|--------|
| **Level 1 加载** | Metadata (name + description) | ✅ 相同 |
| **Level 2 加载** | 用户确认后加载完整 SKILL.md | LLM 通过 tool 自动加载 |
| **Level 3 资源** | Bash 执行脚本，不占 context | 未实现（可扩展） |
| **加载决策** | Claude 语义匹配 | LLM function calling 决策 |
| **Tool Calling** | Claude API | 任何 OpenAI 兼容 API |
| **适用模型** | Claude | 所有支持 function calling 的 LLM |

## 配置选项

### 修改 API Endpoint

```python
agent = DynamicSkillsAgent(
    base_url="http://your-api.com/v1",
    api_key="your-api-key"
)
```

### 查看加载的 Skills

启动时会显示：

```
📚 Loaded 1 skill(s): ['memory']
🔗 Connected to: http://10.80.12.219:30000/v1
🤖 Dynamic Skills Agent Ready
```

## 命令

- `quit` / `exit` - 退出程序
- `reset` - 清空对话历史

## 注意事项

1. **LLM 兼容性**：您的 LLM 必须支持 OpenAI 的 function calling 格式
2. **Context 优化**：两级加载机制大幅减少 context 使用
3. **Skill Description**：写清楚 description，帮助 LLM 决定何时加载
4. **安全性**：Memory skill 有路径验证，防止目录遍历攻击

## 设计理念

### 为什么不用关键词匹配？

❌ **错误方案**（最初的设计）：
```python
# 代码根据关键词匹配决定加载哪个 skill
if "记住" in user_input:
    load_skill("memory")
```

**问题**：
- 限制了 LLM 的智能
- 无法处理语义相似但用词不同的情况
- 维护关键词列表很麻烦

✅ **正确方案**（当前实现）：
```python
# LLM 看到所有 skills 的描述，自己决定用哪个
system_prompt += """
Available Skills:
- memory: Store and retrieve user preferences and context
"""

# LLM 自己调用 load_skill("memory")
```

**优势**：
- LLM 根据语义理解决策
- 更灵活、更智能
- 符合 Claude 官方设计

## 技术栈

- Python 3.7+
- OpenAI Python SDK
- 任何支持 OpenAI 格式的 LLM API

## 扩展示例

可以添加的其他 skills：

- **Calculator Skill**: 复杂数学计算
- **Web Search Skill**: 联网搜索
- **Code Execution Skill**: 安全执行代码
- **Database Skill**: 查询数据库
- **API Integration Skill**: 调用外部 API

每个 skill 只需：
1. 创建 `.claude/skills/skill-name/SKILL.md`
2. 实现 backend
3. 在 `agent.py` 中注册

## 下一步

- [ ] 实现 Level 3 资源加载（脚本执行）
- [ ] 添加更多预置 skills
- [ ] 支持 skill 热重载
- [ ] 添加 skill 使用统计
- [ ] Web UI 界面

## License

MIT

## 参考

- [Claude Agent Skills Overview](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview)
- [Claude Code Skills Documentation](https://code.claude.com/docs/en/skills.md)
- [OpenAI Function Calling](https://platform.openai.com/docs/guides/function-calling)

---

**🌟 核心思想**：让 LLM 自己决定何时需要什么能力，而不是由代码替它做决定。
