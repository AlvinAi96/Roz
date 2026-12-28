set -e
if [[ "$1" = fold_clothes ]]; then export SURFACE_TEST=1; else unset SURFACE_TEST; fi
export ORIGINAL_HOME="$HOME"
source "$CODE/isolate.sh"
export PATH="$S/bin:$(dirname "$SIM_PY"):$PATH"
export PYTHONPATH="$CODE/../../src:$S/bench:$S/bench/XPolicyLab:$R:$R/XPolicyLab:$R/third_party/curobo"
for item in "$S"/compat/source/isaaclab*; do export PYTHONPATH="$PYTHONPATH:$item"; done
export OPTIX_CACHE_PATH="$S/cache/optix" ROZ_CUROBO="$S/curobo.yml"
mkdir -p "$OPTIX_CACHE_PATH"
export EVAL_NUM=1 ROBODOJO_MAX_BASH_RETRIES=0 ROBODOJO_FATAL_RESTART_COUNT=3
cd "$S/bench"
entry=guard.py
if [[ "${4:-}" = debug ]]; then entry=replay.py; fi
exec timeout -k 15 "${ROZ_HOST_SECONDS:?}" taskset -c "${ROZ_CPUS:-0-15}" "$SIM_PY" -X faulthandler -u "$CODE/$entry" --task_name "$1" --env_cfg_type arx_x5 --num_envs 1 --enable_cameras --kit_args " --/UJITSO/enabled=false --/renderer/activeGpu=${ROZ_RENDER_GPU:-0} --/plugins/carb.tasking.plugin/threadCount=12 --/plugins/omni.tbb.globalcontrol/maxThreadCount=12 --/app/renderer/skipWhileMinimized=false --enable isaacsim.replicator.behavior --enable isaacsim.sensors.camera --/app/extensions/registryEnabled=false" --device_id 0 --policy_name "$2" --port "$3" --host 127.0.0.1 --additional_info roz6 --seed 0 --headless
