#!/usr/bin/env bash
# 新机器复现实验。只管理指定数据盘上的独立目录，环境变量不写入 shell 配置。
set -euo pipefail
umask 077
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd -P)
cd "$ROOT"
B="$ROOT/scripts/behavior"
case ${1:-} in
  verify) exec python3 -B artifacts/acceptance/behavior-pickup/verify.py ;;
  plan) exec python3 -B "$B/run.py" plan ;;
  install|data|check|smoke|dev|formal|report|review) ;;
  *) echo "用法 bash scripts/behavior/reproduce/run.sh verify|plan|install|data|check|smoke|dev|formal|report|review" >&2; exit 2 ;;
esac
: "${P:?指定数据盘上已创建的独立目录 P}"
P=$(realpath -e "$P")
[[ -d $P && -O $P && -w $P && $(stat -c %d "$P") != "$(stat -c %d /)" ]] || { echo "请使用当前用户拥有的非系统盘目录" >&2; exit 1; }
export P
series=${SERIES:-repro1}
[[ $series =~ ^[a-zA-Z0-9]+$ ]] || exit 2
export CODEX_HOME="${CODEX_HOME:-$HOME/.codex}"
export HOME="$P/home" TMPDIR="$P/tmp" HF_HOME="$P/cache/hf" XDG_CACHE_HOME="$P/cache"
export PIP_CACHE_DIR="$P/cache/pip" UV_CACHE_DIR="$P/cache/uv" UV_LINK_MODE=copy UV_HTTP_TIMEOUT=1800
export TORCH_HOME="$P/cache/torch" CUDA_CACHE_PATH="$P/cache/cuda" PYTHONPYCACHEPREFIX="$P/cache/pycache"
export NUMBA_CACHE_DIR="$P/cache/numba" MPLCONFIGDIR="$P/cache/mpl" NLTK_DATA="$P/cache/nltk"
export TORCH_EXTENSIONS_DIR="$P/cache/extensions62" OMNIGIBSON_DATA_PATH="$P/data" OMNIGIBSON_APPDATA_PATH="$P/kit62"
export OMNIGIBSON_GPU_ID="${GPU_ID:-0}" OMNIGIBSON_HEADLESS=1
mkdir -p "$P"/{home,tmp,cache/hf,data,kit62,runs,downloads}
export CUDA_HOME="${CUDA_HOME:-$P/downloads/toolkit13/cuda}"
export PATH="$CUDA_HOME/bin:$P/sim62/bin:$PATH"
export CPATH="$P/sim62/lib/python3.12/site-packages/nvidia/cu13/include${CPATH:+:$CPATH}"
export TORCH_CUDA_ARCH_LIST="${TORCH_CUDA_ARCH_LIST:-8.9}" MAX_JOBS="${MAX_JOBS:-3}"
export SETUPTOOLS_SCM_PRETEND_VERSION=0.7.8+78612f4
export PYTHONPATH="$ROOT/src:$ROOT/scripts:${HARNESS:-$P/harness}/src:$P/b62/OmniGibson:$P/b62/bddl3:$P/lr62/src"
py="$P/sim62/bin/python"
ulimit -c 0
checkout() {
    local repo=$1 ref=$2 dest=$3
    if [[ ! -e $dest ]]; then
        git init -q "$dest"
        git -C "$dest" remote add origin "https://github.com/$repo.git"
    fi
    if ! git -C "$dest" rev-parse --verify HEAD >/dev/null 2>&1; then
        git -C "$dest" fetch --filter=blob:none --depth=1 origin "$ref"
        if [[ $repo == StanfordVL/BEHAVIOR-1K ]]; then
            git -C "$dest" sparse-checkout set OmniGibson/omnigibson bddl3 docs/assets
        fi
        git -C "$dest" checkout --detach "$ref"
    fi
    [[ $(git -C "$dest" rev-parse HEAD) == "$ref" ]]
    git -C "$dest" diff --quiet HEAD --
}
if [[ $1 == install ]]; then
    [[ -x "$CUDA_HOME/bin/nvcc" ]] || { echo "请设置 CUDA_HOME 指向 CUDA 13.0 工具链" >&2; exit 1; }
    command -v uv git >/dev/null
    [[ ! -e "$P/sim62" || -f "$P/.roz-repro" ]] || { echo "拒绝覆盖现有环境" >&2; exit 1; }
    touch "$P/.roz-repro"
    checkout NVlabs/ASPIRE fa00f0ef2bc1d91d594b9aa502c22133c9f538f7 "$P/harness"
    checkout StanfordVL/BEHAVIOR-1K cd28eb2f978d3120c9ef8fd6ec0d4e3b25741def "$P/b62"
    checkout wensi-ai/lerobot bcbfa2e33eba607279ebdf472c4181a2123bed34 "$P/lr62"
    checkout StanfordVL/curobo 78612f45cef52c3fa0298de243a54cd7ca614414 "$P/curobo62"
    [[ -x "$py" ]] || uv venv --python python3.12 "$P/sim62"
    # 分开处理 NVIDIA 轮子、完整快照与本地编译扩展，避免重新解析上游冲突。
    grep '^isaacsim' "$B/runtime-versions.txt" > "$P/tmp/isaac.txt"
    grep -vE '^(isaacsim|nvidia-curobo )' "$B/runtime-versions.txt" > "$P/tmp/other.txt"
    uv pip install --python "$py" --no-deps --index-url https://pypi.nvidia.com -r "$P/tmp/isaac.txt"
    uv pip install --python "$py" --no-deps -r "$P/tmp/other.txt"
    for d in "$P"/sim62/lib/python3.12/site-packages/isaacsim/extscache/*/pip_prebundle/{packaging,websockets}; do
        if [[ -d $d && ! -e $d.disabled ]]; then mv "$d" "$d.disabled"; fi
    done
    uv pip install --python "$py" --no-deps -e "$P/b62/bddl3"
    uv pip install --python "$py" --no-deps --no-build-isolation "$P/curobo62"
    exit 0
fi
[[ -x $py ]] || { echo "请先运行 install" >&2; exit 1; }
case $1 in
    data) exec "$py" "$B/reproduce/data.py" ;;
    check)
        "$py" "$B/test_behavior.py"
        "$py" -c 'import warp; warp.init(); import torch, omnigibson; from curobo.curobolib import geom_cu, lbfgs_step_cu; assert torch.cuda.is_available() and omnigibson.__version__=="3.9.3"'
        command -v codex >/dev/null
        codex --version
        [[ -r "$CODEX_HOME/auth.json" && -d ${XDG_RUNTIME_DIR:-} ]] || { echo "需要已登录的 Codex CLI 与用户运行目录" >&2; exit 1; }
        ;;
    review) exec "$py" artifacts/acceptance/behavior-pickup/review.py "$P/runs/$series/formal" ;;
esac
exec "$py" "$B/run.py" "$1" --series "$series"
