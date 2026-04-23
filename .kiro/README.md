# Kiro 项目配置

本目录包含 Kiro AI 助手的项目级配置。

## 目录结构

- `steering/` - 项目特定的指导规则和最佳实践
  - `project-skills.md` - Skills 使用规范和验证清单
- `settings/` - Kiro 设置（如 MCP 配置）

## 已启用的 Skills ✅

本项目已启用 3 个 Kiro Skills，存储在 `~/.kiro/skills/` 中：

### 1. superpowers
元技能，确保在执行任何任务前先检查并调用相关的 skills。

### 2. frontend-design
用于前端界面的设计审查、可访问性审计、UI 代码审查等。

### 3. work-verification
**最重要的 skill**，确保每次工作完成后进行全面检查：
- 架构一致性检查（五层架构验证）
- 业务逻辑检查（状态机流转、数据流）
- 代码质量检查（类型注解、文档、错误处理）
- 数据库操作检查（事务管理、JSON字段）
- 集成测试验证
- 性能和安全检查

## 使用方式

这些 skills 会自动在相关任务中被激活：
- 当进行前端开发时，会自动使用 `frontend-design`
- 当完成任何代码实现后，会自动使用 `work-verification` 进行验证
- `superpowers` 会确保不遗漏任何相关的 skill

详细使用规范请查看 `steering/project-skills.md`。

## 项目架构规范

本项目采用五层架构：
- Layer 1 (感知层): 数据获取，调用外部API/MCP
- Layer 2 (智能层): 数据分析，洞察提炼
- Layer 3 (创作层): 内容生成，质量评审
- Layer 4 (执行层): 发布管理，评论互动
- Layer 5 (学习层): 效果复盘，规律提炼

所有代码必须符合这个架构规范，详见 `work-verification` skill。

## 快速开始

1. 开发新功能前，Kiro 会自动检查相关 skills
2. 完成代码后，Kiro 会自动运行 work-verification 验证
3. 查看 `steering/project-skills.md` 了解详细的验证清单
