"""管理当前会话的经验检索。评测仅使用事先冻结的快照。"""

import copy
import json
import shutil

from roz.memory.library import (
    EvidenceError,
    ExperienceStore,
    rank_cases,
    strings_map,
    verify_bundle,
)
from roz.memory.skills import SkillLibrary
from roz.records.store import digest


class ExperienceSession:
    def __init__(self, runtime, path=None, skill_library=None, frozen_skills=None):
        self.runtime = runtime
        self.skills = SkillLibrary(skill_library, frozen_skills) if skill_library else None
        if frozen_skills is not None:
            runtime.meta["frozen_skill_versions"] = dict(frozen_skills)
        self.store = ExperienceStore(
            path or runtime.records.root.parent / "experiences.sqlite3",
            readonly=runtime.meta["phase"] == "evaluation",
        )
        self.frozen = None
        self.snapshot_rejected = []
        if runtime.meta["phase"] == "evaluation":
            docs, rejected = self.store.documents(runtime.backend.name)
            self.frozen = []
            for document in docs:
                if not self.permitted(document):
                    continue
                relative = self.detach(document, "experience_snapshot")
                self.frozen.append(
                    {"id": document["id"], "document_hash": digest(document), "artifact": relative}
                )
            self.snapshot_rejected = rejected
            manifest = {
                "schema": 1,
                "entries": self.frozen,
                "rejected": rejected,
                "backend": runtime.backend.name,
            }
            runtime.records.artifact("experience_snapshot.json", manifest)
            runtime.meta["experience_snapshot_sha256"] = digest(manifest)
        runtime.meta["experience"] = {
            "store": str(self.store.path),
            "mode": "frozen" if self.frozen is not None else "live",
        }

    def permitted(self, document):
        access = document.get("source", {}).get("metadata", {}).get("information_access", {})
        return self.runtime.access.privileged or access.get("privileged") is False

    def detach(self, document, prefix):
        if not self.permitted(document):
            raise ValueError(
                "privileged or legacy experience is not admitted by this observation policy"
            )
        expected = digest(document)
        relative = f"artifacts/{prefix}/{document['id']}"
        target = self.runtime.records.root / relative
        if not target.exists():
            target.parent.mkdir(exist_ok=True)
            # Revalidate before copying; SQLite and the evidence tree are separate.
            verify_bundle(self.store.blobs / document["id"], expected)
            shutil.copytree(self.store.blobs / document["id"], target)
        verify_bundle(target, expected)
        return relative + "/evidence.json"

    def save(
        self,
        summary,
        conditions,
        evidence_events,
        approach="",
        possible_cause="",
        caveats="",
        scope="backend",
    ):
        if self.runtime.meta["phase"] != "development":
            raise ValueError("evaluation cannot promote or update shared experience")
        result = self.store.add(
            self.runtime.records.root,
            {
                "summary": summary,
                "conditions": conditions,
                "evidence_events": evidence_events,
                "approach": approach,
                "possible_cause": possible_cause,
                "caveats": caveats,
                "scope": scope,
            },
        )
        result["evidence_event"] = self.runtime.event("experience_saved", experience=result)["id"]
        return result

    def search(self, query, context=None, limit=5):
        r = self.runtime
        context = strings_map(context or {}, "context")
        reserved = {
            "backend": r.backend.name,
            "task": r.meta["instruction"],
            **r.meta.get("robot_spec", {}),
        }
        if any(key in context and context[key] != value for key, value in reserved.items()):
            raise ValueError("context cannot override the active backend or task")
        context = {**context, **reserved}
        rejected = []
        if self.frozen is None:
            docs, rejected = self.store.documents(r.backend.name)
            paths = {}
        else:
            manifest = json.loads((r.records.root / "experience_snapshot.json").read_text())
            if digest(manifest) != r.meta["experience_snapshot_sha256"]:
                raise EvidenceError("evaluation experience snapshot manifest changed")
            docs = []
            paths = {}
            rejected = copy.deepcopy(self.snapshot_rejected)
            for entry in self.frozen:
                try:
                    doc = verify_bundle(
                        (r.records.root / entry["artifact"]).parent, entry["document_hash"]
                    )
                    docs.append(doc)
                    paths[doc["id"]] = entry["artifact"]
                except (OSError, ValueError, KeyError) as error:
                    rejected.append({"id": entry["id"], "reason": str(error)})
        ranked = rank_cases([doc for doc in docs if self.permitted(doc)], query, context, limit)
        matches = []
        for match in ranked:
            doc = match["document"]
            try:
                relative = paths.get(doc["id"]) or self.detach(doc, "experience_reuse")
            except (OSError, ValueError, KeyError) as error:
                rejected.append({"id": doc["id"], "reason": str(error)})
                continue
            matches.append(
                {
                    "id": doc["id"],
                    "summary": doc["summary"],
                    "approach": doc["approach"],
                    "possible_cause": doc["possible_cause"],
                    "caveats": doc["caveats"],
                    "conditions": doc["conditions"],
                    "outcomes": doc["outcomes"],
                    "selected_task_status": doc["selected_task_status"],
                    "selected_task_check": doc["selected_task_check"],
                    "outcome_scope": doc["outcome_scope"],
                    "content_kind": doc["content_kind"],
                    "source": (
                        {k: doc["source"][k] for k in ("run_id", "backend", "phase", "instruction")}
                        if r.access.privileged
                        else {
                            **{k: doc["source"][k] for k in ("backend", "phase", "instruction")},
                            "opaque_source_id": doc["id"],
                        }
                    ),
                    "applicability_scope": doc.get("applicability_scope", "backend"),
                    "document_hash": digest(doc),
                    "artifact": relative,
                    "evidence_integrity": "PASS",
                    "matched_terms": match["matched_terms"],
                    "applicability_basis": "host declared hardware/backend/task plus caller extra conditions; transfer benefit not independently established",
                }
            )
            if not any(use["id"] == doc["id"] for use in r.memory["experience_uses"]):
                r.memory["experience_uses"].append(
                    {
                        "id": doc["id"],
                        "document_hash": digest(doc),
                        "artifact": relative,
                        "retrieved_on_branch": r.branch,
                        "matched_terms": match["matched_terms"],
                    }
                )
        approved = {"matches": [], "rejected": []}
        if self.skills is not None:
            approved = self.skills.search(query, context, limit)
            approved["matches"] = [
                self.skills.materialize(version) for version in approved["matches"]
            ]
        result = {
            "verified_skills": approved,
            "matches": matches,
            "rejected": rejected,
            "mode": "frozen" if self.frozen is not None else "live",
            "retrieval_method": "lexical overlap with exact condition filtering; not semantic confidence",
        }
        result["evidence_event"] = r.event(
            "experience_retrieved", query=query, context=context, result=result
        )["id"]
        r.persist()
        return result
