# gitlab-issue-mr-workflow

用于在 Codex 中复用 GitLab 日常研发流转，包括：

- 创建 issue
- 按 GitLab `Create merge request and branch` 的效果创建远程分支和 MR
- 切换本地分支
- 生成约定格式的中文 commit message

该 skill 目前按 Codex 的 skill 目录结构组织并验证。
理论上，只要其他大模型代理也支持“通过目录中的 `SKILL.md` 加载技能”这类机制，这套内容也可以复用；但目前未对其他模型或代理产品做兼容性测试。

脚本入口现已优先提供 Python 版本，兼容 macOS / Linux / Windows。
在 Windows 上可使用 `python` 或 `py -3` 调用；`.sh` 入口仅适用于类 Unix 环境。

## 安装

将本目录安装到 `$CODEX_HOME/skills` 下，目录名保持为 `gitlab-issue-mr-workflow`。

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R ./gitlab-issue-mr-workflow "${CODEX_HOME:-$HOME/.codex}/skills/"
```

如果你当前就在该 skill 仓库的父目录，也可以直接执行：

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R ./.codex/skills/gitlab-issue-mr-workflow "${CODEX_HOME:-$HOME/.codex}/skills/"
```

安装完成后，Codex 会从下面路径发现该 skill：

```bash
${CODEX_HOME:-$HOME/.codex}/skills/gitlab-issue-mr-workflow/SKILL.md
```

## 让 AI 自己安装

如果你的 AI 代理本身支持文件复制、命令执行和本地目录编辑，也可以直接让它完成安装。以 Codex 为例，可以直接说：

- “帮我把当前仓库里的 `gitlab-issue-mr-workflow` 安装到 `$CODEX_HOME/skills`”
- “把这个 skill 安装到 Codex，并顺手初始化 `gitlab.env.local`”

Codex 理论上会执行以下动作：

1. 复制目录到 `${CODEX_HOME:-$HOME/.codex}/skills/gitlab-issue-mr-workflow`
2. 检查 `${CODEX_HOME:-$HOME/.codex}/skills/gitlab-issue-mr-workflow/SKILL.md` 是否存在
3. 从 `gitlab.env.example` 复制出 `gitlab.env.local`
4. 提醒你补充 GitLab Token 和基础配置

如果你希望它一步到位，提示词可以写得更明确一些，例如：

```text
把当前目录下的 gitlab-issue-mr-workflow 安装到我的 Codex skills 目录。
如果目录不存在就创建。
安装后复制 gitlab.env.example 为 gitlab.env.local。
不要回显 token，只告诉我还需要补哪些配置。
```

## 配置

先复制环境变量模板：

```bash
cp "${CODEX_HOME:-$HOME/.codex}/skills/gitlab-issue-mr-workflow/gitlab.env.example" \
   "${CODEX_HOME:-$HOME/.codex}/skills/gitlab-issue-mr-workflow/gitlab.env.local"
```

然后在 `gitlab.env.local` 中至少配置：

- `GITLAB_BASE_URL`
- `GITLAB_TOKEN` 或 `GITLAB_PRIVATE_TOKEN`

可选配置：

- `GITLAB_PROJECT_ID`
- `GITLAB_TARGET_BRANCH`
- `GITLAB_ASSIGNEE_ID`

## 使用

安装后，在 Codex 中表达以下意图即可触发该 skill：

- “帮我在 GitLab 创建 issue”
- “根据当前修改建 MR / 建 branch”
- “按 issue 创建分支并切换本地分支”
- “按规范生成 commit message 并提交”

如果你想手动执行脚本，优先使用以下跨平台入口：

```bash
python .codex/skills/gitlab-issue-mr-workflow/scripts/run_full_flow.py --help
python .codex/skills/gitlab-issue-mr-workflow/scripts/switch_local_branch.py --help
python .codex/skills/gitlab-issue-mr-workflow/scripts/create_issue_and_mr.py --help
python .codex/skills/gitlab-issue-mr-workflow/scripts/generate_commit_message.py --help
```

完整工作流和脚本说明见 [SKILL.md](/Users/dingqi/projects/java/work/cbb-pki/common-base-config/.codex/skills/gitlab-issue-mr-workflow/SKILL.md)。
