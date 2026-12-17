#!/usr/bin/env bash
set -euo pipefail

hook_input=$(cat)
tool_name=$(jq -r '.tool_name // empty' <<<"$hook_input")

case "$tool_name" in
  Edit|Write) ;;
  *) exit 0 ;;
esac

target_path=$(jq -r '.tool_input.file_path // .tool_input.path // empty' <<<"$hook_input")
[[ -n "$target_path" ]] || exit 0

if [[ "$target_path" != /* ]]; then
  working_dir=$(jq -r '.cwd // empty' <<<"$hook_input")
  [[ -n "$working_dir" ]] || exit 0
  target_path="$working_dir/$target_path"
fi

lower_path=${target_path,,}
if [[ "$lower_path" != *.md && "$lower_path" != *.markdown ]]; then
  exit 0
fi

if [[ -e "$target_path" ]]; then
  exit 0
fi

target_dir=$(dirname "$target_path")
target_name=$(basename "$target_path")
case "$target_name" in
  PRD.md|ARCHITECTURE.md|RULES.md|DESIGN.md|TASKS.md|MEMORY.md) allowed_doc=1 ;;
  *) allowed_doc=0 ;;
esac

probe_dir="$target_dir"
while [[ ! -d "$probe_dir" && "$probe_dir" != "/" ]]; do
  probe_dir=$(dirname "$probe_dir")
done
repo_root=$(git -C "$probe_dir" rev-parse --show-toplevel 2>/dev/null || true)
if [[ "$allowed_doc" -eq 1 && -n "$repo_root" && "$repo_root" != "/home/okymi" && "$target_dir" == "$repo_root/docs" ]]; then
  serious_project=0
  for marker in package.json pyproject.toml Cargo.toml go.mod pom.xml build.gradle Makefile CMakeLists.txt docker-compose.yml compose.yml; do
    if [[ -e "$repo_root/$marker" ]]; then
      serious_project=1
      break
    fi
  done

  if [[ "$serious_project" -eq 0 ]]; then
    source_sample=$(find "$repo_root" -path "$repo_root/.git" -prune -o -type f \
      \( -name '*.c' -o -name '*.cc' -o -name '*.cpp' -o -name '*.cs' -o -name '*.go' -o -name '*.java' -o -name '*.js' -o -name '*.jsx' -o -name '*.py' -o -name '*.rs' -o -name '*.ts' -o -name '*.tsx' \) \
      -print 2>/dev/null | sed -n '10p')
    [[ -n "$source_sample" ]] && serious_project=1
  fi

  if [[ "$serious_project" -eq 1 ]]; then
    exit 0
  fi
fi

jq -n --arg path "$target_path" '{
  hookSpecificOutput: {
    hookEventName: "PreToolUse",
    permissionDecision: "ask",
    permissionDecisionReason: ("Claude is trying to create a new Markdown file: " + $path + ". Automatic creation is limited to the approved docs pack inside a substantial Git project. Approve only when this exact artifact was explicitly requested; otherwise keep the content in the conversation.")
  }
}'
