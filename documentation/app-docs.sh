#!/usr/bin/env bash
# Assemble a Docusaurus site from the shared template and an app's docs and
# website overrides. Use this script to build the site locally or in CI and
# to serve it for local preview.
set -euo pipefail

fail() {
  printf 'docs: %s\n' "$*" >&2
  exit 1
}

[[ $# -eq 2 ]] || fail 'Usage: docs.sh fetch|sync|setup|build|serve|clean APP_ROOT'
action=$1
app_root=$(cd -- "$2" && pwd -P)
tool_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)

# This is the only setting that changes when the shared site moves.
template_path=documentation/boilerplate
template_dir="$tool_root/$template_path"

state_dir="$app_root/.docs_site"
site_dir="$state_dir/work"
owner_marker="$site_dir/.docs-workspace"
npm_bin=${NPM:-npm}

fetch_template() {
  git -C "$tool_root" sparse-checkout set -- documentation "$template_path"
  [[ -f "$template_dir/package.json" ]] || fail "No package.json in $template_dir"
}

check_workspace() {
  [[ ! -L "$state_dir" && ! -L "$site_dir" ]] || fail 'The docs workspace must not be a symlink.'
  if [[ -e "$site_dir" && ! -f "$owner_marker" ]]; then
    fail "The docs tool does not own $site_dir"
  fi
}

source_dir() {
  local source
  source=$(cd -- "$1" && pwd -P) || fail "Cannot read source directory: $1"
  case "$source/" in "$site_dir/"*) fail "Source is inside the docs workspace: $source" ;; esac
  case "$site_dir/" in "$source/"*) fail "Source contains the docs workspace: $source" ;; esac
  printf '%s\n' "$source"
}

sync_site() {
  command -v rsync >/dev/null || fail 'Install rsync to assemble the docs site.'
  check_workspace
  local docs_source
  docs_source=$(source_dir "${DOCS_CONTENT:-docs}") || exit 1

  mkdir -p -- "$site_dir"
  touch -- "$owner_marker"

  # Preserve the app docs and installed dependencies across template copies.
  local exclusions=(--exclude='/docs' --exclude='/node_modules' --exclude='/.docs-workspace')
  rsync -a --safe-links --delete "${exclusions[@]}" -- "$template_dir/" "$site_dir/"

  local overrides=${DOCS_LOCAL_DIR:-website}
  if [[ -d "$overrides" ]]; then
    overrides=$(source_dir "$overrides") || exit 1
    rsync -a --safe-links "${exclusions[@]}" -- "$overrides/" "$site_dir/"
  fi

  [[ ! -L "$site_dir/docs" ]] || fail 'The staged docs directory must not be a symlink.'
  mkdir -p -- "$site_dir/docs"
  rsync -a --safe-links --delete -- "$docs_source/" "$site_dir/docs/"
}

install_deps() (
  command -v node >/dev/null || fail 'Install the Node.js version required by the docs template.'
  command -v "$npm_bin" >/dev/null || fail "Cannot find npm executable: $npm_bin"
  cd -- "$site_dir"
  [[ ! -L node_modules ]] || fail 'The docs node_modules directory must not be a symlink.'

  local key stamp=node_modules/.docs-deps-key
  key=$(
    set -e
    cksum package.json
    if [[ -f package-lock.json ]]; then cksum package-lock.json; fi
    if [[ -f npm-shrinkwrap.json ]]; then cksum npm-shrinkwrap.json; fi
    if [[ -f .npmrc ]]; then cksum .npmrc; fi
    node --version
    "$npm_bin" --version
  )

  if [[ -x node_modules/.bin/docusaurus && -f "$stamp" && "$(< "$stamp")" = "$key" ]]; then
    return
  fi

  rm -f -- "$stamp"
  if [[ -f package-lock.json || -f npm-shrinkwrap.json ]]; then
    "$npm_bin" ci
  else
    "$npm_bin" install
  fi
  [[ -x node_modules/.bin/docusaurus ]] || fail 'Docusaurus is missing from the installed dependencies.'
  printf '%s\n' "$key" > "$stamp"
)

run_site() {
  DOCS_PATH=$(source_dir "${DOCS_CONTENT:-docs}") || exit 1
  export DOCS_PATH
  cd -- "$site_dir"
  exec ./node_modules/.bin/docusaurus "$@"
}

cd -- "$app_root"
case "$action" in
  fetch) fetch_template ;;
  sync) sync_site ;;
  setup) install_deps ;;
  build) run_site build ;;
  serve) run_site serve --host "${DOCS_HOST:-localhost}" --port "${DOCS_PORT:-3000}" ;;
  clean)
    check_workspace
    rm -rf -- "$site_dir"
    ;;
  *) fail "Unknown command: $action" ;;
esac
