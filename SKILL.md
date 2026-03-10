---
name: gitlab-issue-mr-workflow
description: 当用户希望基于当前上下文在 GitLab 创建 issue、按“Create merge request and branch”效果创建远程分支和 MR、切换本地分支并按约定生成中文 commit message 时使用。
---

# GitLab Issue/MR Workflow

这个 skill 适用于当前仓库的 GitLab 日常开发流转：

- 基于当前上下文整理 issue 标题和描述
- 在 GitLab 创建 issue
- 模拟 GitLab Issue 页面上的 `Create merge request and branch`
- 在 GitLab 上先创建 branch，再创建指向目标分支的 MR
- 本地切换到对应分支
- 生成符合约定的中文 commit message
- 本地提交并推送

## 何时使用

当用户明确提到以下任一意图时触发：

- “帮我在 gitlab 创建 issue”
- “根据当前修改建 mr / 建 branch”
- “按 issue 创建分支并切换本地分支”
- “按规范生成 commit message 并提交”

## 前置要求

1. GitLab 凭据文件放在 skill 目录下的本地文件中，不要提交到仓库。
2. 推荐使用：

```bash
.codex/skills/gitlab-issue-mr-workflow/gitlab.env.local
```

3. 先按模板创建该文件：

```bash
cp .codex/skills/gitlab-issue-mr-workflow/gitlab.env.example \
   .codex/skills/gitlab-issue-mr-workflow/gitlab.env.local
```

4. 只在需要时读取该文件；不要在响应里回显 token。

5. 优先使用 Python 脚本入口，兼容 macOS / Linux / Windows。
   在 Windows 上可用 `python` 或 `py -3` 执行；保留的 `.sh` 脚本仅适用于类 Unix 环境。

## 环境变量文件

优先读取 `gitlab.env.local`。模板见：

- `gitlab.env.example`

必须包含：

- `GITLAB_BASE_URL`
- `GITLAB_TOKEN` 或 `GITLAB_PRIVATE_TOKEN`

可选：

- `GITLAB_PROJECT_ID`
- `GITLAB_TARGET_BRANCH`
- `GITLAB_ASSIGNEE_ID`

说明：

- `GITLAB_PROJECT_ID` 优先从 `git remote get-url origin` 自动推断
- 只有本地无法解析仓库路径时，才回退读取环境变量里的 `GITLAB_PROJECT_ID`
- MR 的目标分支按以下顺序解析：`--target-branch` > 本地当前分支的 upstream 分支 > `GITLAB_TARGET_BRANCH` > GitLab 项目默认分支
- assignee 优先根据本地 `git config user.email` / `git config user.name` 到 GitLab 检索
- 只有 GitLab 用户检索失败时，才回退读取 `GITLAB_ASSIGNEE_ID`

## 工作流

### 0. 一键执行完整流程

优先使用总控脚本：

```bash
python .codex/skills/gitlab-issue-mr-workflow/scripts/run_full_flow.py \
  --env-file .codex/skills/gitlab-issue-mr-workflow/gitlab.env.local \
  --issue-title "这里放 issue 标题"
```

如需附带 issue / MR 描述，可继续传：

```bash
python .codex/skills/gitlab-issue-mr-workflow/scripts/run_full_flow.py \
  --env-file .codex/skills/gitlab-issue-mr-workflow/gitlab.env.local \
  --issue-title "这里放 issue 标题" \
  --issue-description-file /path/to/issue.md \
  --mr-title "这里放 MR 标题"
```

该脚本默认会完成：

- 创建 issue
- 创建远程 branch
- 创建 MR
- 切换本地分支

如果还希望它顺手提交代码，可继续传：

```bash
--commit-type fix \
--commit-scope db \
--commit-subject "禁止灾备站点修改受保护配置" \
--auto-stage \
--push
```

说明：

- `--auto-stage` 会执行 `git add -A`
- `--push` 会在 commit 后执行 `git push -u origin <branch>`
- 如果不传 commit 参数，总控脚本只做 GitLab 资源创建和本地切分支

### 1. 生成 issue / branch / MR

根据当前上下文先整理：

- issue 标题
- issue 描述
- MR 标题
- MR 描述
- branch suffix（可选）

然后运行：

```bash
python .codex/skills/gitlab-issue-mr-workflow/scripts/create_issue_and_mr.py \
  --env-file .codex/skills/gitlab-issue-mr-workflow/gitlab.env.local \
  --issue-title "这里放 issue 标题" \
  --issue-description-file /path/to/issue.md \
  --mr-title "这里放 MR 标题"
```

说明：

- 该脚本会先创建 issue
- 再按 `<issueIid>-<slug>` 创建远程 branch
- 再创建指向目标分支的 MR
- 未显式传 `--branch-source-ref` 时，创建远程 branch 仍默认基于本地当前分支
- 未显式传 `--target-branch` 时，MR 目标分支按“本地当前分支的 upstream > `GITLAB_TARGET_BRANCH` > GitLab 项目默认分支”回退
- MR 描述会自动补 `Closes #<issueIid>`，确保合并后自动关闭 issue
- MR 默认开启 `Delete source branch when merge request is accepted`

如果需要自定义分支后缀或来源分支，可额外传：

```bash
--branch-suffix "db-sync-readonly"
--branch-source-ref develop
--target-branch develop
```

补充：

- source branch 的名称默认是 `<issueIid>-<slug>`，其中 `slug` 默认来自 issue 标题
- 如果你希望 AI 根据当前修改上下文决定分支名，应由 AI 在创建 issue / MR 前生成更合适的 issue 标题，或显式传 `--branch-suffix` / `--branch-name`

### 2. 切换本地分支

读取脚本输出里的 `branch` 字段，然后执行：

```bash
python .codex/skills/gitlab-issue-mr-workflow/scripts/switch_local_branch.py <branch>
```

该脚本会：

- `git fetch origin <branch>`
- 如果本地不存在该分支，则基于远程跟踪分支创建
- 如果本地已存在，则直接切换并补 upstream

### 3. 修改代码并生成 commit message

先根据当前修改确定：

- `type`: `feature` / `fix` / `docs` / `style` / `refactor` / `test` / `chore`
- `scope`: 可选
- `subject`: 中文，简洁，不超过 50 字，不以句号结尾

然后运行：

```bash
python .codex/skills/gitlab-issue-mr-workflow/scripts/generate_commit_message.py \
  --type fix \
  --scope db \
  --subject "禁止灾备站点修改受保护配置"
```

规则：

- 会自动执行 `git branch --show-current`
- 如果分支名以数字开头，则自动带上 `#issueId`
- `feature` 必须使用完整单词，不用 `feat`
- `subject` 必须为中文

### 4. 本地提交并推送

生成提交信息后，执行：

```bash
git add <files>
git commit -m "<generated-message>"
git push -u origin <branch>
```

## 约束

- 如果工作树里有用户未说明用途的脏改动，先看清楚再提交，不要直接打包进 commit。
- 除非用户明确要求，不要自动关闭 issue、不要自动 merge MR。
- 如果 issue / branch / MR 任一步失败，停下来报告具体错误，不要继续后续步骤。
- 如果本地当前分支尚未推送到远端，而你又没有显式传 `--branch-source-ref`，GitLab 可能无法基于该分支创建远程分支；此时先推送当前分支或显式指定来源分支。
- 如果本地当前分支没有配置 upstream，而你又没有显式传 `--target-branch`，脚本会继续回退尝试 `GITLAB_TARGET_BRANCH`，再失败则使用 GitLab 项目默认分支。
- 如果用户只要生成 commit message，可以只使用 `generate_commit_message.py`，不必强行创建 GitLab 资源。

## 文件

- `scripts/run_full_flow.py`: 跨平台一键串联 issue、branch、MR、本地切分支、可选 commit/push
- `scripts/run_full_flow.sh`: 类 Unix 环境下的一键执行入口
- `scripts/create_issue_and_mr.py`: 创建 issue、branch、MR
- `scripts/switch_local_branch.py`: 跨平台切换本地分支
- `scripts/switch_local_branch.sh`: 类 Unix 环境下切换本地分支
- `scripts/generate_commit_message.py`: 生成符合规范的 commit message
- `gitlab.env.example`: GitLab 环境变量模板
