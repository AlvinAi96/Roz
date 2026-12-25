"""冻结任务、环境和版本，检查开发集与评测集隔离。"""

import importlib.metadata
import importlib.util
import json
import os
import platform
import re
import shutil
import sys
import time
from dataclasses import asdict
from pathlib import Path

from roz.contracts import Limits
from roz.envs.registry import libero_profile, scene_family
from roz.eval.evidence import load_plan, verify_results
from roz.memory.library import ExperienceStore, file_hash
from roz.records.accounting import load_run_report
from roz.records.store import atomic_json, digest, dumps
from roz.runtime.access import AccessPolicy

ENV_KEYS = {
    "ROZ_POLICY_MODE",
    "__EGL_VENDOR_LIBRARY_FILENAMES",
    "MUJOCO_GL",
    "PYOPENGL_PLATFORM",
    "MUJOCO_EGL_DEVICE_ID",
    "CUDA_VISIBLE_DEVICES",
    "OMP_NUM_THREADS",
}


def run_metadata(path):
    """Evaluator-only provenance; the agent/UI never receive private scene IDs."""
    from roz.records.store import evaluator_metadata

    meta = evaluator_metadata(path)
    # 直接创建会话的早期开发记录未写 provenance.json。只有独立场景文件明确给出
    # 与注册表一致的任务、控制器和初态时才采纳，缺失仍按未知布局处理。
    profile = libero_profile(meta.get("backend"))
    scenario = Path(path).parent / "private/scenario.json"
    if profile and scenario.is_file():
        saved = json.loads(scenario.read_text())
        if (
            saved.get("suite") != "LIBERO-PRO"
            or saved.get("task") != profile.get("task")
            or ("controller" in saved and saved["controller"] != profile.get("controller"))
        ):
            raise ValueError("私有场景与环境登记不符")
        seed = saved.get("initial_state_index")
        if seed is not None and ("controller" in saved or "seed" in meta):
            if (
                type(seed) is not int
                or not 0 <= seed < 50
                or ("seed" in meta and meta["seed"] != seed)
            ):
                raise ValueError("私有场景初态与运行记录不一致")
            meta["seed"] = seed
    return meta


def scene_key(meta):
    backend, seed = meta.get("backend"), meta.get("seed")
    family = scene_family(backend)
    if family is None or isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("source scenario needs a supported backend and nonnegative integer seed")
    if family.startswith("LIBERO-PRO/") and seed >= 50:
        raise ValueError("LIBERO seed must identify a canonical state in 0..49")
    return family + ":seed=" + str(seed)


def tree_hash(root):
    root = Path(root).resolve()
    rows = {}
    for path in sorted(root.rglob("*")):
        if (
            path.is_file()
            and "__pycache__" not in path.parts
            and path.suffix not in (".pyc", ".pyo")
        ):
            rows[str(path.relative_to(root))] = file_hash(path)
    return digest(rows)


def fingerprint(backends, environment, learned=False, codex=None, *, codex_model_config=None):
    from roz.records.provenance import provenance

    project = Path(__file__).resolve().parents[3]
    files = {}
    for path in [
        project / "AGENTS.md",
        project / "pyproject.toml",
        project / "LICENSE",
        *sorted((project / ".agents/skills").rglob("*.md")),
    ]:
        if path.is_file():
            files[str(path)] = file_hash(path)
    critical = {}
    packages = set()
    if any(backend.startswith("robosuite-") for backend in backends):
        packages.update(("numpy", "mujoco", "robosuite"))
    if learned:
        packages.add("numpy")
    if any(backend.startswith("libero-") for backend in backends):
        packages.update(("numpy", "mujoco", "robosuite", "libero", "bddl"))
    if packages:
        for name in sorted(packages):
            spec = importlib.util.find_spec(name)
            if spec is None or spec.origin is None:
                raise ValueError("evaluation backend requires installed " + name)
            root = Path(spec.origin).resolve().parent
            critical[name] = {"path": str(root), "tree_sha256": tree_hash(root)}
    versions = sorted(
        [dist.metadata.get("Name", ""), dist.version] for dist in importlib.metadata.distributions()
    )
    from roz.agent.provider import launcher_fingerprint

    return {
        "runtime": provenance(),
        "project_files": files,
        "critical_packages": critical,
        "codex_provider": launcher_fingerprint(codex, model_config=codex_model_config)
        if codex is not None
        else None,
        "distributions": versions,
        "python": sys.version,
        "python_executable": str(Path(sys.executable).resolve()),
        "python_sha256": file_hash(Path(sys.executable).resolve()),
        "platform": platform.platform(),
        "environment": environment,
    }


def development_ledger(roots, consumed_evaluations=()):
    rows = []
    seen = set()
    for root in roots:
        root = Path(root).resolve()
        if not root.is_dir():
            raise ValueError("development root does not exist: " + str(root))
        for path in sorted(root.rglob("run.json")):
            if path.is_symlink() or str(path) in seen:
                continue
            seen.add(str(path))
            meta = run_metadata(path)
            if meta.get("phase") != "development":
                continue
            # Missing development layout evidence excludes the entire known task family.
            # Never infer a seed or silently discard this development feedback.
            family = scene_family(meta.get("backend"))
            unknown_layout = meta.get("seed") is None and family is not None
            key = family + ":seed=*" if unknown_layout else scene_key(meta)
            try:
                report = load_run_report(path.parent)
            except (OSError, ValueError, KeyError):
                report = None
            rows.append(
                {
                    "path": str(path),
                    "sha256": file_hash(path),
                    "scene_key": key,
                    "layout_evidence": "unknown; entire task family excluded"
                    if unknown_layout
                    else "recorded seed",
                    "scenario_sha256": file_hash(path.parent / "private/scenario.json")
                    if (path.parent / "private/scenario.json").is_file()
                    else None,
                    "private_sha256": file_hash(path.parent / "private/provenance.json")
                    if (path.parent / "private/provenance.json").is_file()
                    else None,
                    "source_group": meta.get("source_group", key),
                    "metadata": meta,
                    "report": report,
                }
            )
    # Once evaluation feedback informs development, retain its sealed evidence
    # and explicitly include those scenarios in the next development split.
    # Never rewrite the original evaluation phase to pretend it was development.
    for plan_path in consumed_evaluations:
        previous, results = verify_results(plan_path)
        for result in results:
            case = result["case"]
            source = Path(plan_path).resolve().parent / "cases" / case["id"] / "run" / "run.json"
            if result["execution_status"] != "not_run" and source.exists():
                meta = run_metadata(source)
                if meta.get("backend") != case["backend"] or meta.get("seed") != case["seed"]:
                    raise ValueError("consumed evaluation metadata disagrees with its sealed case")
            else:
                # Active cases are not sealed feedback. Their runtime/provenance
                # files may still be being initialized or updated by the host.
                meta = {
                    **case,
                    "phase": "evaluation",
                    "evidence_scope": "declared case; sealed run metadata unavailable",
                }
            # Case identity must survive pending -> active -> sealed. A run
            # file appears only after launch and its metadata evolves until
            # termination; neither is an immutable identity for a declared case.
            # verify_results above independently checks every sealed result and
            # all of its artifacts, so this does not weaken evidence integrity.
            identity = str(Path(plan_path).resolve()) + "::" + case["id"]
            checksum = digest(case)
            if identity in seen:
                continue
            seen.add(identity)
            rows.append(
                {
                    "path": identity,
                    "sha256": checksum,
                    "scene_key": scene_key(case),
                    "source_group": case["source_group"],
                    "metadata": meta,
                    "report": result.get("report"),
                    "source_kind": "consumed evaluation feedback",
                    "source_plan_id": previous["plan_id"],
                    "sha256_scope": "immutable declared case JSON; sealed evidence separately verified",
                    "source_execution_status": result["execution_status"],
                }
            )
    return rows


def split_check(cases, ledger, experience_documents, require_task_disjoint=False):
    eval_keys = {scene_key(case) for case in cases}
    eval_groups = {case["source_group"] for case in cases}
    sources = [
        {"scene_key": row["scene_key"], "source_group": row["source_group"]} for row in ledger
    ]
    for doc in experience_documents:
        meta = doc["source"]["metadata"]
        key = scene_key(meta)
        sources.append({"scene_key": key, "source_group": meta.get("source_group", key)})
    overlap_keys = eval_keys & {row["scene_key"] for row in sources}
    overlap_groups = eval_groups & {row["source_group"] for row in sources}
    task_overlap = {key.rsplit(":seed=", 1)[0] for key in eval_keys} & {
        row["scene_key"].rsplit(":seed=", 1)[0] for row in sources
    }
    uncertain_families = {
        row["scene_key"].rsplit(":seed=", 1)[0]
        for row in sources
        if row["scene_key"].endswith(":seed=*")
    }
    uncertain_overlap = uncertain_families & {key.rsplit(":seed=", 1)[0] for key in eval_keys}
    if uncertain_overlap:
        raise ValueError(
            "unknown development layout excludes evaluation task family: "
            + dumps(sorted(uncertain_overlap))
        )
    if require_task_disjoint and task_overlap:
        raise ValueError(
            "development/evaluation task-family leakage: " + dumps(sorted(task_overlap))
        )
    if overlap_keys or overlap_groups:
        raise ValueError(
            "development/evaluation leakage: "
            + dumps({"scene_keys": sorted(overlap_keys), "source_groups": sorted(overlap_groups)})
        )
    return {
        "scene_key_disjoint": True,
        "declared_source_group_disjoint": True,
        "task_family_disjoint": not bool(task_overlap),
        "require_task_disjoint": require_task_disjoint,
        "scope": "declared development roots and selected experience sources only; no provider-pretraining attestation",
        "development_records": len(ledger),
        "experience_cases": len(experience_documents),
        "evaluation_cases": len(cases),
        "evaluation_groups": len(eval_groups),
    }


def evaluation_access(spec):
    """正式评测拒绝特权与跨题经验；仅本地桌面测试用例例外。"""
    access = AccessPolicy(**spec.get("information_access", {}))
    cases = spec.get("cases") or []
    fixture = bool(cases) and all(isinstance(c, dict) and c.get("backend") == "tabletop" for c in cases)
    if not fixture and (access.privileged or access.task_prior or access.trusted_code):
        from roz.checks.common.access import AccessConflict

        raise AccessConflict("正式评测禁止 privileged、task_prior 和 trusted_code")
    return access


def freeze(spec_path, output):
    spec_path = Path(spec_path).resolve()
    from roz.eval.schedule import deployment
    from roz.runtime.config import load_yaml

    spec = (
        load_yaml(spec_path)
        if spec_path.suffix in (".yaml", ".yml")
        else json.loads(spec_path.read_text())
    )
    if not isinstance(spec, dict):
        raise ValueError("评测配置需要键值映射")
    access = evaluation_access(spec)
    failure_checkpoints = spec.get("failure_checkpoints", False)
    if type(failure_checkpoints) is not bool:
        raise ValueError("failure_checkpoints 需要布尔值")
    from roz.eval.quota import validate_policy

    quota_policy = validate_policy(spec.get("quota_policy"))
    from roz.tools.perception.common.sensor_profile import DepthNoise

    depth_noise = DepthNoise(**spec.get("depth_noise", {}))
    base = spec_path.parent
    output = Path(output).resolve()
    if output.exists():
        raise ValueError("evaluation directory already exists; do not overwrite a sealed plan")
    cases = spec.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("cases must be a nonempty explicit list")
    limits = asdict(Limits(**spec.get("limits", {})))
    normalized = []
    ids = set()
    keys = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) - {"id", "backend", "seed", "source_group"}:
            raise ValueError("case supports only id/backend/seed/source_group")
        cid = case.get("id")
        if not isinstance(cid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", cid) or cid in ids:
            raise ValueError("case ids must be unique safe names")
        key = scene_key(case)
        if key in keys:
            raise ValueError("duplicate scenario, including controller aliases")
        group = case.get("source_group", key)
        if not isinstance(group, str) or not group or len(group) > 200:
            raise ValueError("source_group must be nonempty short text")
        ids.add(cid)
        keys.add(key)
        normalized.append({**case, "source_group": group})
    from roz.memory.validation import admission_spec

    schedule = deployment(spec, normalized)
    skill_admission = admission_spec(spec.get("skill_admission"))
    roots = spec.get("development_roots")
    if not isinstance(roots, list) or not roots or not all(isinstance(path, str) for path in roots):
        raise ValueError("declare at least one development root, even if empty")
    roots = [str((base / path).resolve()) for path in roots]
    consumed = spec.get("development_evaluations", [])
    if not isinstance(consumed, list) or not all(isinstance(path, str) for path in consumed):
        raise ValueError("development_evaluations must list prior sealed plan paths")
    consumed = [str((base / path).resolve()) for path in consumed]
    ledger = development_ledger(roots, consumed)
    from roz.eval.skill_snapshot import prepare, write_snapshot

    skill_selection = prepare(base, spec, access, consumed, ledger)
    policy = spec.get("policy", {})
    if policy.get("kind") == "restricted_program" and access.trusted_code:
        raise ValueError("受限脚本不能启用可信代码执行")
    if policy.get("kind") not in (
        "scripted_reference",
        "external_coding_agent",
        "restricted_program",
    ):
        raise ValueError("policy.kind must explicitly classify the policy")
    coverage = policy.get("model_usage")
    if coverage not in ("not_used", "reported", "unavailable") or (
        policy["kind"] == "external_coding_agent" and coverage == "not_used"
    ):
        raise ValueError("policy.model_usage must declare its reporting coverage")
    models = policy.get("model_versions", {})
    if not isinstance(models, dict) or any(
        not isinstance(k, str) or not isinstance(v, str) or not v for k, v in models.items()
    ):
        raise ValueError("model_versions maps provider names to declared version ids")
    if policy["kind"] == "external_coding_agent" and not models:
        raise ValueError("external agents must declare model version ids")
    source = (base / policy.get("file", "")).resolve()
    if not source.is_file() or source.suffix != ".py":
        raise ValueError("policy.file 必须指向 Python 策略或受限程序")
    policy_files = {source.name: source}
    for relative in policy.get("support_files", []):
        path = Path(relative)
        target = (source.parent / path).resolve()
        if (
            path.is_absolute()
            or ".." in path.parts
            or source.parent not in target.parents
            or not target.is_file()
        ):
            raise ValueError("policy support files must stay inside its directory")
        if relative == source.name:
            raise ValueError("duplicate policy support file")
        policy_files[relative] = target
    environment = spec.get("environment", {})
    if (
        not isinstance(environment, dict)
        or set(environment) - ENV_KEYS
        or any(not isinstance(v, str) for v in environment.values())
    ):
        raise ValueError("only declared policy/renderer/resource environment variables are supported")
    enforced = {key: environment.get(key, os.environ.get(key)) for key in sorted(ENV_KEYS)}
    from roz.runtime.policy import validate_mode

    selected = enforced["ROZ_POLICY_MODE"]
    enforced["ROZ_POLICY_MODE"] = validate_mode("hybrid" if selected is None else selected)
    backends = sorted({case["backend"] for case in normalized})
    learned_sources = spec.get("learned_policies", [])
    if not isinstance(learned_sources, list) or not all(
        isinstance(path, str) for path in learned_sources
    ):
        raise ValueError("learned_policies must list model JSON paths")
    from roz.tools.action.single.learned import load as load_learned

    learned = []
    model_ids = set()
    for relative in learned_sources:
        path = (base / relative).resolve()
        model = load_learned(path)
        if model["id"] in model_ids or not set(model["backends"]) & set(backends):
            raise ValueError("duplicate learned id or no compatible evaluation case")
        model_ids.add(model["id"])
        learned.append((path, model))
    codex = policy.get("codex", "codex") if "codex-cli" in models else None
    requested_model_config = policy.get("codex_model_config")
    if requested_model_config is not None and codex is None:
        raise ValueError("codex_model_config 需要在 model_versions 中声明 codex-cli")
    inventory = fingerprint(
        backends,
        enforced,
        learned=bool(learned),
        codex=codex,
        codex_model_config=requested_model_config,
    )
    effective_model_config = None
    if codex is not None:
        effective_model_config = inventory["codex_provider"]["public_model_config"]
        if effective_model_config.get("model") != models["codex-cli"]:
            raise ValueError("冻结的 Codex 模型与 model_versions 声明不一致")
    experience_source = spec.get("experience_store")
    if experience_source is not None and not access.task_prior:
        raise ValueError("experience_store requires task_prior=true")
    source_store = None
    documents = []
    if experience_source is not None:
        source_store = ExperienceStore(base / experience_source, readonly=True)
        for backend in backends:
            docs, rejected = source_store.documents(backend)
            if rejected:
                raise ValueError("cannot freeze corrupted experience: " + dumps(rejected))
            documents.extend(docs)
    documents = list({doc["id"]: doc for doc in documents}.values())
    rejected_privileged = []
    if not access.privileged:
        rejected_privileged = [
            doc["id"]
            for doc in documents
            if doc.get("source", {})
            .get("metadata", {})
            .get("information_access", {})
            .get("privileged")
            is not False
        ]
        documents = [doc for doc in documents if doc["id"] not in rejected_privileged]
    require_task_disjoint = spec.get("require_task_disjoint", False)
    if type(require_task_disjoint) is not bool:
        raise ValueError("require_task_disjoint must be boolean")
    split = split_check(normalized, ledger, documents, require_task_disjoint)
    output.mkdir(parents=True)
    for relative, path in policy_files.items():
        target = output / "policy" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    learned_entries = []
    for model_source, model in learned:
        relative = "learned_policies/" + model["id"] + ".json"
        target = output / relative
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(model_source, target)
        learned_entries.append(
            {
                "path": relative,
                "sha256": file_hash(target),
                "id": model["id"],
                "content_sha256": model["content_sha256"],
            }
        )
    frozen_store = ExperienceStore(output / "experience.sqlite3")
    for doc in documents:
        target = frozen_store.blobs / doc["id"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source_store.blobs / doc["id"], target)
        with frozen_store.connect() as db:
            db.execute(
                "INSERT INTO cases VALUES (?,?,?,?,?)",
                (
                    doc["id"],
                    doc["conditions"].get("backend", "*"),
                    time.time(),
                    digest(doc),
                    dumps(doc),
                ),
            )
    plan = {
        "schema": 1,
        "name": spec.get("name", "evaluation"),
        "created": time.time(),
        "config_sha256": file_hash(spec_path),
        "deployment": schedule,
        "skill_admission": skill_admission,
        "scenarios": {
            c["id"]: dict(
                backend=c["backend"],
                initial_state_index=c["seed"],
                seed=c["seed"],
                profile=libero_profile(c["backend"]),
                restore=False,
            )
            for c in normalized
        },
        "cases": normalized,
        "limits": limits,
        "information_access": {
            key: value for key, value in access.json().items() if key != "scope"
        },
        "quota_policy": quota_policy,
        "depth_noise": asdict(depth_noise),
        "development_roots": roots,
        "development_evaluations": consumed,
        "development_ledger": ledger,
        "split": split,
        "fingerprint": inventory,
        "policy": {
            "entry": "policy/" + source.name,
            "kind": policy["kind"],
            "model_usage": coverage,
            "model_versions": models,
            "codex_launcher": inventory["codex_provider"]["launcher"]
            if inventory.get("codex_provider")
            else None,
            "codex_model_config": effective_model_config,
            "files": {
                "policy/" + relative: file_hash(output / "policy" / relative)
                for relative in policy_files
            },
        },
        "learned_policies": learned_entries,
        "experience": {
            "path": "experience.sqlite3",
            "cases": {doc["id"]: digest(doc) for doc in documents},
            "rejected_privileged_or_legacy": rejected_privileged,
        },
        "claims": {
            "policy_kind": policy["kind"],
            "model_versions": "declared, not provider-attested",
            "information_access": access.json(),
            "depth_noise": depth_noise.public(),
            "fixture_only": all(case["backend"] == "tabletop" for case in normalized),
            "unseen_task_generalization": False,
            "security_sandbox": False,
        },
    }
    if skill_selection is not None:
        plan["frozen_skills"] = write_snapshot(output, skill_selection)
    if failure_checkpoints:
        plan["failure_checkpoints"] = True
    plan["plan_id"] = digest(plan)
    atomic_json(output / "plan.json", plan)
    return plan


def verify_plan(path):
    path = Path(path).resolve()
    plan = load_plan(path)
    for relative, expected in plan["policy"]["files"].items():
        if file_hash(path.parent / relative) != expected:
            raise ValueError("frozen policy file changed: " + relative)
    actual = fingerprint(
        sorted({case["backend"] for case in plan["cases"]}),
        plan["fingerprint"]["environment"],
        learned=bool(plan.get("learned_policies")),
        codex=plan["policy"].get("codex_launcher"),
        codex_model_config=plan["policy"].get("codex_model_config"),
    )
    if actual != plan["fingerprint"]:
        raise ValueError("runtime, skills, dependencies or interpreter drifted after freeze")
    if snapshot := plan.get("frozen_skills"):
        from roz.eval.skill_snapshot import verify_snapshot

        verify_snapshot(path.parent, snapshot)
    from roz.tools.action.single.learned import load as load_learned

    for entry in plan.get("learned_policies", []):
        target = path.parent / entry["path"]
        if file_hash(target) != entry["sha256"]:
            raise ValueError("frozen learned policy changed")
        model = load_learned(target)
        if model["id"] != entry["id"] or model["content_sha256"] != entry["content_sha256"]:
            raise ValueError("frozen learned policy identity mismatch")
    store = ExperienceStore(path.parent / plan["experience"]["path"], readonly=True)
    docs, rejected = store.documents()
    if rejected or {doc["id"]: digest(doc) for doc in docs} != plan["experience"]["cases"]:
        raise ValueError("frozen experience store changed")
    current = development_ledger(plan["development_roots"], plan.get("development_evaluations", []))
    current_by_path = {row["path"]: row for row in current}
    for original in plan["development_ledger"]:
        if (
            original["path"] not in current_by_path
            or current_by_path[original["path"]]["sha256"] != original["sha256"]
        ):
            raise ValueError("sealed development metadata changed")
        if current_by_path[original["path"]].get("scenario_sha256") != original.get(
            "scenario_sha256"
        ):
            raise ValueError("已冻结的开发场景发生变化")
        if current_by_path[original["path"]].get("private_sha256") != original.get(
            "private_sha256"
        ):
            raise ValueError("sealed private development provenance changed")
    split_check(
        plan["cases"], current, docs, plan.get("split", {}).get("require_task_disjoint", False)
    )
    return plan
