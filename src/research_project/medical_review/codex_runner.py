"""Opt-in Codex attempt lifecycle and registered generation-to-import lineage."""

from __future__ import annotations

import base64
import binascii
import hashlib
import math
import shutil
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from research_project.medical_review.audit import recorded_artifact, validate_run_artifacts
from research_project.medical_review.bundle import load_bundle
from research_project.medical_review.codex_backend import (
    INSTRUCTIONS,
    MODEL,
    clean_environment,
    codex_command,
    execution_policy,
)
from research_project.medical_review.codex_citations import normalize_citations
from research_project.medical_review.codex_generation import (
    GENERATION_SCHEMA,
    bound_generation,
    derived_payload,
    observed_metadata,
    output_schema,
    reading_proposals,
    validate_generation,
)
from research_project.medical_review.codex_packet import validate_packet
from research_project.medical_review.codex_process import bounded_process, session_lock
from research_project.medical_review.codex_qualification import validate_qualification
from research_project.medical_review.context import build_study_context
from research_project.medical_review.importer import _coverage, import_reviewer
from research_project.medical_review.records import (
    PRIVATE_RUNS,
    PRIVATE_SOURCES,
    content_hash,
    identity,
    parse_json,
    private_path,
    read_json,
    write_json,
)
from research_project.medical_review.routing import build_review_plan
from research_project.medical_review.runner import _limits, validate_authorization
from research_project.run_manifest import create_run, update_run


def load_reading_layer(repo, run, manifest, result, dossier):
    """Reconstruct the scoped layer from registered raw output and immutable parent import."""

    def artifact(relative):
        return recorded_artifact(repo, run, manifest, relative)

    request = read_json(artifact("generated/medical_review/attempt_requested.json"))
    dependencies = request["dependencies"]
    if (
        request.get("schema_version") != "medical_execution_request_v2"
        or request.get("run_id") != run.name
        or result.get("run_id") != run.name
        or request.get("request_id")
        != identity("medicalrequest", {k: v for k, v in request.items() if k != "request_id"})
        or request.get("dependencies_sha256") != content_hash(dependencies)
        or any(manifest["effective_settings"].get(k) != v for k, v in dependencies.items())
        or result.get("request_id") != request["request_id"]
        or result.get("dependencies_sha256") != request["dependencies_sha256"]
        or result.get("status") != "completed"
        or result.get("coverage_available") is not False
    ):
        raise ValueError("Codex reading attempt binding changed.")
    plan = read_json(artifact("processed/medical_review/review_plan.json"))
    context = read_json(artifact("processed/medical_review/study_context.json"))
    if (
        content_hash(plan) != dependencies["plan_sha256"]
        or plan != dossier["review_plan"]
        or context != dossier["study_context"]
        or content_hash(context) != dependencies["context_sha256"]
        or plan.get("context_sha256") != dependencies["context_sha256"]
        or plan.get("bundle_sha256") != dependencies["bundle_sha256"]
    ):
        raise ValueError(
            "Historical review plan or study context differs from the generation request."
        )
    lineage = read_json(artifact("generated/medical_review/reading_lineage.json"))
    version = {"medical_codex_lineage_v1": 1, "medical_codex_lineage_v2": 2}.get(
        lineage.get("schema_version")
    )
    raw = artifact("generated/medical_review/raw/generation.json").read_bytes()
    envelope = parse_json(raw)
    bundle = dossier["bundle"]
    packet = lineage["packet"]
    packet_bytes = artifact("generated/medical_review/streams/stdin.txt").read_bytes()
    if (
        version is None
        or lineage.get("original_reviewer_executed") is not False
        or lineage["generation_sha256"] != hashlib.sha256(raw).hexdigest()
        or lineage["import_manifest_sha256"] != content_hash(dossier["manifest"])
        or lineage["packet_sha256"] != hashlib.sha256(packet_bytes).hexdigest()
        or lineage["packet_sha256"] != bundle["codex_packet"]["packet_sha256"]
        or parse_json(packet_bytes) != packet
        or any(
            lineage["runtime_observed"].get(k) != result.get(k) for k in lineage["runtime_observed"]
        )
    ):
        raise ValueError("Codex reading generation/import provenance changed.")
    schema = read_json(artifact("generated/medical_review/output_schema.json"))
    generation = bound_generation(schema, request["dependencies"])
    validate_generation(
        repo,
        envelope,
        bundle,
        packet,
        version=version,
        expected_generation=generation,
        registered_schema=schema,
    )
    if (
        version == 2
        and lineage.get("citation_transform")
        != normalize_citations(envelope["review"], content_hash(envelope))[1]
    ):
        raise ValueError("Citation transformation ledger changed.")
    imported_raw = (dossier["run_root"] / "generated/medical_review/raw/reviewer.json").read_bytes()
    if (
        derived_payload(envelope, version=version) != parse_json(imported_raw)
        or hashlib.sha256(imported_raw).hexdigest() != lineage["derived_payload_sha256"]
    ):
        raise ValueError("Codex derived import transformation changed.")
    expected = reading_proposals(
        dossier["proposals"],
        envelope,
        bundle,
        packet,
        envelope_sha256=lineage["generation_sha256"],
        packet_sha256=lineage["packet_sha256"],
        runtime=lineage["runtime_observed"],
        version=version,
    )
    if read_json(artifact("processed/medical_review/proposals.json")) != expected:
        raise ValueError("Codex scoped proposal layer changed.")
    dossier = {**dossier, "proposals": expected, "proposal_run_root": run}
    if generation == GENERATION_SCHEMA:
        from research_project.medical_review.claim_interval_records import (
            PROJECTION_CODE,
            PROJECTION_FILE,
            read_claim_results,
            restore_projection,
        )

        rows = read_claim_results(
            repo,
            run,
            manifest,
            envelope["claim_intervals"],
            dossier,
            request["dependencies"]["claim_interval_rule_sha256"],
        )
        dossier = restore_projection(
            dossier,
            rows,
            run,
            read_json(artifact(PROJECTION_FILE)),
            digest=result["claim_interval_projection_sha256"],
            code=artifact(PROJECTION_CODE).read_bytes(),
            code_sha256=request["dependencies"]["claim_interval_projection_code_sha256"],
            envelope=envelope,
        )
    return {
        **dossier,
        "reading_execution": {
            k: lineage[k]
            for k in (
                "requested",
                "runtime_observed",
                "generation_sha256",
                "derived_payload_sha256",
                "packet_sha256",
                "original_reviewer_executed",
            )
        },
    }


def _limits_codex(supplied: dict[str, Any] | None) -> dict[str, Any]:
    policy = execution_policy()
    limits = _limits({"max_duration_seconds": policy["max_duration_seconds"], **(supplied or {})})
    if (
        limits["max_duration_seconds"] > policy["max_duration_seconds"]
        or limits["max_source_bytes"] > policy["max_source_bytes"]
    ):
        raise ValueError("Codex limits cannot exceed the fixed execution policy.")
    return limits


def _launch(
    packet: bytes,
    catalogue: Path,
    generated: Path,
    schema: dict[str, Any],
    limits: dict[str, Any],
    lock_fd: int,
    *,
    executable: str,
) -> None:
    """Only the trusted controller handles authentication; reviewer workspace has no credentials."""
    auth_home = Path.home() / ".codex"
    # Do not inherit an alternate CODEX_HOME or API-key based provider from the environment.
    auth_file = auth_home / "auth.json"
    if auth_file.is_symlink():
        raise ValueError("Codex authentication symlink refused.")
    auth = read_json(auth_file)
    if (
        auth.get("auth_mode") != "chatgpt"
        or auth.get("OPENAI_API_KEY") is not None
        or not isinstance(auth.get("tokens"), dict)
    ):
        raise ValueError(
            "Codex backend requires file-backed ChatGPT authentication; API fallback refused."
        )
    snapshot = _authentication_snapshot(auth, limits["max_duration_seconds"])
    with tempfile.TemporaryDirectory(prefix="medical-codex-session-") as directory:
        root = Path(directory)
        home, workspace = root / "runtime", root / "sources"
        home.mkdir()
        workspace.mkdir()
        write_json(home / "auth.json", snapshot)
        (home / "auth.json").chmod(0o600)
        status = subprocess.run(
            [executable, "-c", 'cli_auth_credentials_store="file"', "login", "status"],
            env=clean_environment(home),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if status.returncode != 0 or "Logged in using ChatGPT" not in status.stdout + status.stderr:
            raise ValueError("Codex ChatGPT authentication is unavailable.")
        shutil.copyfile(catalogue, home / "models_cache.json")
        instructions, schema_path = root / "instructions.txt", root / "schema.json"
        instructions.write_text(INSTRUCTIONS, encoding="utf-8")
        write_json(schema_path, schema)
        source = workspace / "packet.json"
        with source.open("xb") as stream:
            stream.write(packet)
        source.chmod(0o444)
        workspace.chmod(0o555)
        final = generated / "raw/generation.json"
        final.parent.mkdir(parents=True, exist_ok=True)
        command = codex_command(executable, workspace, instructions, schema_path, final)
        try:
            code = bounded_process(
                command,
                cwd=workspace,
                env=clean_environment(home),
                prompt=packet,
                output=generated / "streams",
                final=final,
                duration=limits["max_duration_seconds"],
                event_bytes=execution_policy()["max_event_bytes"],
                stderr_bytes=execution_policy()["max_stderr_bytes"],
                final_bytes=execution_policy()["max_final_bytes"],
                lock_fd=lock_fd,
                cleanup_directory=root,
            )
            if code != 0:
                raise ValueError(
                    "Codex generation failed; private streams retained, no retry or fallback."
                )
        finally:
            workspace.chmod(0o700)


def _authentication_snapshot(auth: dict[str, Any], duration: float) -> dict[str, Any]:
    """Never lend the operator's rotating refresh token to a disposable CLI home."""
    tokens = auth["tokens"]
    try:
        access = tokens["access_token"]
        parts = access.split(".")
        if len(parts) != 3:
            raise ValueError("Malformed access token.")
        claims = parse_json(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
        expires = claims["exp"]
        if (
            type(expires) not in (int, float)
            or not math.isfinite(expires)
            or expires <= time.time() + duration + 30
            or any(
                not isinstance(tokens.get(k), str) or not tokens[k]
                for k in ("id_token", "account_id")
            )
        ):
            raise ValueError("Unknown or insufficient access token lifetime.")
    except (ValueError, TypeError, KeyError, AttributeError, binascii.Error) as error:
        raise ValueError(
            "ChatGPT access token must have a known lifetime beyond the session deadline; "
            "refresh the operator login separately before trying again."
        ) from error
    return {
        "auth_mode": "chatgptAuthTokens",
        "OPENAI_API_KEY": None,
        # Required by the native token loader, even in non-refreshing token mode.
        # This dates the snapshot; it does not refresh the operator's credentials.
        "last_refresh": datetime.now(UTC).isoformat(),
        "tokens": {
            **{k: tokens[k] for k in ("id_token", "access_token", "account_id")},
            "refresh_token": "",
        },
    }


def run_codex_review(
    repo_root: Path,
    bundle_path: Path,
    *,
    offline: bool,
    allow_llm: bool,
    allow_web_search: bool,
    authorization_path: Path | None,
    provider: str | None,
    model: str | None,
    limits: dict[str, Any] | None,
    resume_run: Path | None,
    output_root: Path | None,
    profiles: list[str] | None,
    qualification_path: Path | None,
    input_path: Path | None,
) -> Path:
    started = time.monotonic()
    repo = repo_root.resolve()
    limits = _limits_codex(limits)
    bundle, digest = load_bundle(repo, bundle_path)
    context = build_study_context(bundle, bundle.get("context_fields"))
    plan = build_review_plan(bundle, context, profiles, repo)
    auth = (
        read_json(
            private_path(
                repo, authorization_path, PRIVATE_SOURCES / bundle["study_id"] / "authorizations"
            )
        )
        if authorization_path
        else None
    )
    reason, preparation, qualification = None, None, None
    try:
        if offline:
            raise ValueError(
                "Application offline mode forbids Codex model transmission and search."
            )
        if not allow_llm:
            raise ValueError("Codex execution requires explicit allow-llm permission.")
        if allow_web_search:
            raise ValueError("Codex backend does not support web search.")
        if provider != "openai" or model != MODEL or input_path is not None:
            raise ValueError(
                "Codex requires provider openai, model gpt-6-astra and a prepared packet. "
                "Replay input is unsupported."
            )
        preparation = validate_packet(repo, bundle_path)
        if qualification_path is None:
            raise ValueError("Codex runtime qualification is absent.")
        qualification = validate_qualification(repo, qualification_path)
        if bundle["codex_packet"]["qualification_sha256"] != qualification["receipt_sha256"]:
            raise ValueError("Prepared packet qualification changed.")
        if auth is None:
            raise ValueError("Source-specific provider authorization is absent.")
        validate_authorization(
            auth,
            bundle,
            backend="codex_cli",
            provider=provider,
            model=model,
            allow_web_search=False,
            packet_sha256=bundle["codex_packet"]["packet_sha256"],
            execution_policy_sha256=content_hash(execution_policy()),
        )
        prepared_plan = build_review_plan(bundle, context, None, repo)
        if plan != prepared_plan:
            raise ValueError("Requested profiles differ from the prepared packet plan.")
        paths = {repo / d["path"] for d in bundle["documents"] if d["availability"] == "supplied"}
        if sum(p.stat().st_size for p in paths) > limits["max_source_bytes"]:
            raise ValueError("Declared Codex source-byte limit exceeded.")
    except ValueError as error:
        reason = str(error)
    from research_project.medical_review.claim_interval_records import (
        PROJECTION_CODE,
        PROJECTION_FILE,
        RULE_FILE,
        projection_bytes,
        register_claim_results,
        rule_bytes,
        rule_dependencies,
        snapshot_projection,
    )

    schema = output_schema(repo)
    archived_rule = rule_bytes()
    archived_deps = rule_dependencies()
    projection_code = projection_bytes()
    dependencies = {
        "generation_schema_sha256": content_hash(schema),
        "claim_interval_dependency_sha256": {
            n: hashlib.sha256(v).hexdigest() for n, v in archived_deps.items()
        },
        "claim_interval_rule_sha256": hashlib.sha256(archived_rule).hexdigest(),
        "claim_interval_projection_code_sha256": hashlib.sha256(projection_code).hexdigest(),
        "bundle_sha256": digest,
        "context_sha256": content_hash(context),
        "plan_sha256": content_hash(plan),
        "code_sha256": content_hash(
            {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(Path(__file__).parent.glob("*.py"))
            }
        ),
        "packet_sha256": bundle.get("codex_packet", {}).get("packet_sha256"),
        "policy_sha256": content_hash(execution_policy()),
        "qualification_sha256": qualification["receipt_sha256"] if qualification else None,
        "authorization_sha256": content_hash(auth) if auth else None,
        "backend": "codex_cli",
        "provider": provider,
        "requested_model": model,
        "offline": offline,
        "allow_llm": allow_llm,
        "allow_web_search": allow_web_search,
        "limits": limits,
    }
    if resume_run is not None:
        manifest = validate_run_artifacts(repo, resume_run)
        request = read_json(
            recorded_artifact(
                repo, resume_run, manifest, "generated/medical_review/attempt_requested.json"
            )
        )
        result = read_json(
            recorded_artifact(
                repo, resume_run, manifest, "generated/medical_review/attempt_result.json"
            )
        )
        if (
            reason
            or request.get("dependencies") != dependencies
            or result.get("status") != "completed"
        ):
            raise ValueError(
                "Codex resume requires validated success with matching dependencies; "
                "start a new explicit attempt."
            )
        from research_project.medical_review.audit import load_dossier

        load_dossier(repo, resume_run)
        return private_path(repo, resume_run, PRIVATE_RUNS)
    run, manifest = create_run(
        repo_root=repo,
        output_root=private_path(repo, output_root or PRIVATE_RUNS, PRIVATE_RUNS),
        study_id=bundle["study_id"],
        categories=["medical_review"],
        config_path=bundle_path,
        input_paths=[
            *([authorization_path] if authorization_path else []),
            *([qualification_path] if qualification_path else []),
        ],
        settings={
            **dependencies,
            "execution_mode": "codex_reading",
            "offline": bool(reason),
            "allow_llm": reason is None,
            "allow_web_search": False,
            "dependencies_sha256": content_hash(dependencies),
        },
    )
    generated = run / "generated/medical_review"
    request = {
        "schema_version": "medical_execution_request_v2",
        "run_id": run.name,
        "created_at": datetime.now(UTC).isoformat(),
        "dependencies": dependencies,
        "dependencies_sha256": content_hash(dependencies),
    }
    write_json(
        generated / "attempt_requested.json",
        {**request, "request_id": identity("medicalrequest", request)},
    )
    status, imported, runtime = (
        "blocked",
        None,
        {
            "effective_model": None,
            "model_calls": 0,
            "token_usage": None,
            "cost_estimate": None,
            "search_activity": [],
            "provider_fallbacks": [],
        },
    )
    rows, snapshot = None, None
    try:
        for name, value in [("bundle", bundle), ("study_context", context), ("review_plan", plan)]:
            write_json(run / f"processed/medical_review/{name}.json", value)
        if reason is None:
            with session_lock(
                private_path(repo, PRIVATE_SOURCES / "codex_session.lock", PRIVATE_SOURCES)
            ) as lock_fd:
                # Recheck inside the lock, before handling credentials or launching.
                qualification = validate_qualification(repo, qualification_path)
                validate_packet(repo, bundle_path)
                validate_authorization(
                    auth,
                    bundle,
                    backend="codex_cli",
                    provider=provider,
                    model=model,
                    allow_web_search=False,
                    packet_sha256=dependencies["packet_sha256"],
                    execution_policy_sha256=dependencies["policy_sha256"],
                )
                write_json(generated / "qualification.json", qualification)
                write_json(generated / "output_schema.json", schema)
                archive = run / RULE_FILE
                archive.parent.mkdir(parents=True)
                archive.write_bytes(archived_rule)
                for name, raw in archived_deps.items():
                    (archive.parent / name).write_bytes(raw)
                (run / PROJECTION_CODE).write_bytes(projection_code)
                runtime = {**runtime, "model_calls": None}
                _launch(
                    preparation["raw"],
                    private_path(repo, qualification_path, PRIVATE_SOURCES).parent
                    / "catalogue.json",
                    generated,
                    schema,
                    limits,
                    lock_fd,
                    executable=qualification["runtime"]["executable_path"],
                )
                runtime = observed_metadata(generated / "streams/events.jsonl")
                if (generated / "raw/generation.json").stat().st_size > execution_policy()[
                    "max_final_bytes"
                ]:
                    raise ValueError("Codex generation exceeds its final JSON byte limit.")
                envelope_bytes = (generated / "raw/generation.json").read_bytes()
                envelope = parse_json(envelope_bytes)
                generation = bound_generation(schema, dependencies)
                validate_generation(
                    repo,
                    envelope,
                    bundle,
                    preparation["packet"],
                    version=2,
                    expected_generation=generation,
                    registered_schema=schema,
                )
                if load_bundle(repo, bundle_path)[1] != digest:
                    raise ValueError("Codex source bundle changed during generation.")
                validate_packet(repo, bundle_path)
                validate_qualification(repo, qualification_path)
                if generation == GENERATION_SCHEMA:
                    rows = register_claim_results(
                        run, envelope["claim_intervals"], {"bundle": bundle, "review_plan": plan}
                    )
                    if (
                        rule_bytes() != archived_rule
                        or rule_dependencies() != archived_deps
                        or any(
                            r["rule_sha256"] != dependencies["claim_interval_rule_sha256"]
                            for r in rows
                        )
                    ):
                        raise ValueError("Claim interval rule changed during execution.")
                payload = derived_payload(envelope, version=2)
                incoming = private_path(
                    repo,
                    PRIVATE_SOURCES
                    / bundle["study_id"]
                    / "codex_outputs"
                    / (content_hash(payload) + ".json"),
                    PRIVATE_SOURCES,
                )
                if incoming.exists():
                    if read_json(incoming) != payload:
                        raise ValueError("Immutable Codex derived output changed.")
                else:
                    write_json(incoming, payload)
                imported = import_reviewer(repo, bundle_path, incoming, profiles=profiles)
                originals = read_json(imported / "processed/medical_review/proposals.json")
                proposals = reading_proposals(
                    originals,
                    envelope,
                    bundle,
                    preparation["packet"],
                    envelope_sha256=hashlib.sha256(envelope_bytes).hexdigest(),
                    packet_sha256=dependencies["packet_sha256"],
                    runtime=runtime,
                    version=2,
                )
                write_json(run / "processed/medical_review/proposals.json", proposals)
                if rows is not None:
                    snapshot = snapshot_projection(
                        {
                            "repo_root": repo,
                            "study_context": context,
                            "bundle": bundle,
                            "review_plan": plan,
                            "proposals": proposals,
                        },
                        rows,
                        run,
                        envelope=envelope,
                    )
                    if projection_bytes() != projection_code:
                        raise ValueError("Claim interval projection code changed during execution.")
                    write_json(run / PROJECTION_FILE, snapshot)
                write_json(
                    generated / "reading_lineage.json",
                    {
                        "schema_version": "medical_codex_lineage_v2",
                        "citation_transform": normalize_citations(
                            envelope["review"], content_hash(envelope)
                        )[1],
                        "generation_sha256": hashlib.sha256(envelope_bytes).hexdigest(),
                        "derived_payload_sha256": hashlib.sha256(
                            (imported / "generated/medical_review/raw/reviewer.json").read_bytes()
                        ).hexdigest(),
                        "import_manifest_sha256": content_hash(
                            read_json(imported / "run_manifest.json")
                        ),
                        "packet": preparation["packet"],
                        "packet_sha256": dependencies["packet_sha256"],
                        "runtime_observed": runtime,
                        "requested": {
                            "provider": "openai",
                            "backend": "codex_cli",
                            "model": MODEL,
                            "reasoning": "max",
                        },
                        "original_reviewer_executed": False,
                    },
                )
                status, reason = (
                    "completed",
                    "Codex reading imported; findings unverified and check coverage incomplete.",
                )
    except (Exception, KeyboardInterrupt) as error:
        status, imported = "failed", None
        reason = (
            "Codex interrupted; partial outputs retained, no retry."
            if isinstance(error, KeyboardInterrupt)
            else str(error)
        )
    coverage = _coverage(bundle, plan)
    if status != "completed":
        for row in coverage:
            row.update(execution=status, stop_reason=reason)
    write_json(run / "processed/medical_review/coverage.json", coverage)
    result = {
        "schema_version": "medical_execution_attempt_v2",
        "run_id": run.name,
        "request_id": identity("medicalrequest", request),
        "dependencies_sha256": content_hash(dependencies),
        "status": status,
        "reason": reason,
        **runtime,
        "effective_permissions": {
            "allow_llm": runtime["model_calls"] is None,
            "allow_web_search": False,
        },
        "authorization_sha256": dependencies["authorization_sha256"],
        "duration_seconds": time.monotonic() - started,
        "limits": limits,
        "coverage_available": False,
        **({"claim_interval_results_sha256": content_hash(rows)} if rows is not None else {}),
        **(
            {"claim_interval_projection_sha256": content_hash(snapshot)}
            if snapshot is not None
            else {}
        ),
        "live_isolation_status": "qualified" if qualification else "unqualified_no_backend_started",
        "import_run_id": imported.name if imported else None,
        "import_run_reference": imported.relative_to(repo).as_posix() if imported else None,
    }
    write_json(
        generated / "attempt_result.json",
        {**result, "attempt_id": identity("medicalattempt", result)},
    )
    for artifact in sorted(run.rglob("*")):
        if artifact.is_file() and artifact.name != "run_manifest.json":
            update_run(manifest, artifact=str(artifact))
    update_run(manifest, stage="medical-execution", status=status)
    update_run(
        manifest,
        status="completed" if status == "completed" else "failed",
        error=reason if status != "completed" else None,
    )
    return run
