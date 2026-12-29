"""Public tool discovery archives; semantic selection stays in the Agent."""

import hashlib
import json
import re
import unicodedata
from datetime import datetime

from pydantic import ValidationError
from sqlmodel import select

from core.auth.actor import Actor, require_scope
from core.database import db_manager
from core.settings import settings
from models.tool import Tool, ToolVersion
from models.tool_discovery import (
    CapabilityPayload,
    ContributionPayload,
    ReviewPayload,
    ToolCapability,
    ToolContribution,
    ToolDiscoveryRevision,
)
from service.access_control_service import allowed_projects


class DiscoveryError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(message)


def normalize_requirement(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def _actor_name(actor: Actor) -> str:
    prefix = "user" if actor.type in {"user", "token"} else actor.type
    return f"{prefix}:{actor.id}"


def _session():
    if db_manager is None:
        raise DiscoveryError(503, "数据库连接不可用")
    return db_manager.session_scope()


def _check(actor: Actor, scope: str, *, read_only=False) -> None:
    if not read_only and settings.get_env_config_selection().env_type != "prod":
        raise DiscoveryError(409, "公共检索档案维护仅在正式服开放")
    try:
        require_scope(actor, scope)
    except PermissionError as exc:
        raise DiscoveryError(403, str(exc)) from exc


def _published_query(user):
    statement = select(Tool, ToolVersion.content_sha256).join(
        ToolVersion,
        (ToolVersion.tool_id == Tool.id)
        & (ToolVersion.version == Tool.current_version)
        & Tool.filename.endswith(".nt")
        & (ToolVersion.status == "published"),
    )
    projects = allowed_projects(user)
    if projects is not None:
        statement = statement.where(Tool.project.in_(projects))
    return statement


def _find(session, user, project: str, name: str, *, lock=False):
    statement = _published_query(user).where(
        Tool.project == project,
        Tool.filename == f"{name}.nt",
    )
    if lock:
        statement = statement.with_for_update()
    row = session.exec(statement).first()
    if row is None:
        raise DiscoveryError(404, "工具不存在或没有访问权限")
    return row


def _card(session, tool_id):
    return session.exec(
        select(ToolCapability).where(ToolCapability.tool_id == tool_id)
    ).first()


def _revision(card):
    return (
        hashlib.sha256(card.description_json.encode()).hexdigest()
        if card
        else "missing"
    )


def _snapshot(card):
    if card is None:
        return None
    return {
        "source_sha256": card.source_sha256,
        "capability": json.loads(card.description_json),
    }


def _record(
    session, tool_id, actor, action, before, after, reason, contribution_id=None
):
    session.add(
        ToolDiscoveryRevision(
            tool_id=tool_id,
            action=action,
            actor=_actor_name(actor),
            contribution_id=contribution_id,
            before_json=json.dumps(before, ensure_ascii=False),
            after_json=json.dumps(after, ensure_ascii=False),
            reason=reason,
        )
    )


def _store(
    session,
    tool,
    source,
    actor,
    payload,
    expected,
    *,
    action,
    reason,
    contribution_id=None,
):
    if payload.source_sha256 != source:
        raise DiscoveryError(409, "源码已变化，请重新核验档案")
    card = _card(session, tool.id)
    if _revision(card) != expected:
        raise DiscoveryError(409, "公共档案已被修改，请读取最新档案后重试")
    keys = [
        normalize_requirement(item.requirement) for item in payload.verified_requests
    ]
    if len(keys) != len(set(keys)):
        raise DiscoveryError(400, "同一已验证需求只能有一条记录，请合并适用条件")
    before = _snapshot(card)
    content = payload.model_dump_json(exclude={"expected_revision"})
    changed = (
        card is None or card.description_json != content or card.source_sha256 != source
    )
    if card is None:
        card = ToolCapability(
            tool_id=tool.id,
            source_sha256=source,
            description_json=content,
            updated_by=_actor_name(actor),
        )
    if changed:
        card.description_json = content
        card.source_sha256 = source
        card.updated_by = _actor_name(actor)
        card.updated_at = datetime.now()
        session.add(card)
    if changed or contribution_id is not None:
        _record(
            session,
            tool.id,
            actor,
            action,
            before,
            _snapshot(card),
            reason,
            contribution_id,
        )
    return {
        "success": True,
        "tool": f"{tool.project}/{tool.filename[:-3]}",
        "source_sha256": source,
        "archive_revision": _revision(card),
    }


def _tokens(query: str) -> set[str]:
    text = normalize_requirement(query)
    tokens = set(re.findall(r"[a-z0-9_-]+", text))
    for segment in re.findall(r"[\u3400-\u9fff]+", text):
        tokens.update(segment[i : i + 2] for i in range(max(1, len(segment) - 1)))
    return tokens


def search_tools(user, actor: Actor, *, query="", project=None, offset=0, limit=20):
    _check(actor, "tool:read", read_only=True)
    with _session() as session:
        statement = _published_query(user)
        if project:
            statement = statement.where(Tool.project == project)
        tools = session.exec(statement.order_by(Tool.project, Tool.filename)).all()
        ids = [tool.id for tool, _ in tools]
        cards = (
            {
                card.tool_id: card
                for card in session.exec(
                    select(ToolCapability).where(ToolCapability.tool_id.in_(ids))
                ).all()
            }
            if ids
            else {}
        )
        normalized, tokens = normalize_requirement(query), _tokens(query)
        results = []
        for tool, source in tools:
            card = cards.get(tool.id)
            current = card is not None and card.source_sha256 == source
            archive = json.loads(card.description_json) if current else {}
            verified = archive.get("verified_requests", [])
            matches = [
                item
                for item in verified
                if normalized
                and normalize_requirement(item["requirement"]) == normalized
            ]
            identity = f"{tool.project}/{tool.filename[:-3]}"
            # Limitations are returned in detail, never positive retrieval evidence.
            text = normalize_requirement(
                " ".join(
                    [
                        identity,
                        tool.display_name,
                        tool.description or "",
                        tool.tags or "",
                        archive.get("summary", ""),
                        *archive.get("use_cases", []),
                        *archive.get("inputs", []),
                        *archive.get("outputs", []),
                        *archive.get("example_requests", []),
                        *(item["requirement"] for item in verified),
                    ]
                )
            )
            score = sum(token in text for token in tokens)
            if normalized and normalized in text:
                score += 3
            if normalized and not score and not matches:
                continue
            results.append(
                {
                    "tool": identity,
                    "title": tool.display_name or tool.filename[:-3],
                    "summary": archive.get("summary", tool.description or "")[:500],
                    "url": settings.path_for(f"/user/tools/{identity}"),
                    "source_sha256": source,
                    "archive_revision": _revision(card),
                    "capability_status": "current"
                    if current
                    else "stale"
                    if card
                    else "missing",
                    "exact_verified_match": bool(matches),
                    "matched_requests": matches,
                    "text_score": score,
                }
            )
        results.sort(
            key=lambda item: (
                -item["exact_verified_match"],
                -item["text_score"],
                item["tool"],
            )
        )
        end = offset + limit
        return {
            "tools": results[offset:end],
            "total": len(results),
            "next_offset": end if end < len(results) else None,
            "ranking": "lexical_not_semantic",
        }


def get_capability(user, actor: Actor, project: str, name: str):
    _check(actor, "tool:read", read_only=True)
    with _session() as session:
        tool, source = _find(session, user, project, name)
        card = _card(session, tool.id)
        status = (
            "missing"
            if card is None
            else "current"
            if card.source_sha256 == source
            else "stale"
        )
        capability = json.loads(card.description_json) if status == "current" else None
        if capability is not None:
            capability.setdefault("verified_requests", [])
        return {
            "tool": f"{project}/{name}",
            "source_sha256": source,
            "archive_revision": _revision(card),
            "capability_status": status,
            "capability": capability,
            "url": settings.path_for(f"/user/tools/{project}/{name}"),
        }


def save_capability(
    user, actor: Actor, project: str, name: str, payload: CapabilityPayload
):
    _check(actor, "tool:publish")
    with _session() as session:
        tool, source = _find(session, user, project, name, lock=True)
        return _store(
            session,
            tool,
            source,
            actor,
            payload,
            payload.expected_revision,
            action="replace",
            reason="维护者保存公共检索档案",
        )


def _contribution_dict(row):
    return {
        "id": row.id,
        "tool_id": row.tool_id,
        "payload": json.loads(row.payload_json),
        "status": row.status,
        "created_by": row.created_by,
        "created_at": row.created_at,
        "reviewed_by": row.reviewed_by,
        "reviewed_at": row.reviewed_at,
        "review_reason": row.review_reason,
    }


def submit_contribution(
    user, actor: Actor, project: str, name: str, payload: ContributionPayload
):
    _check(actor, "tool:read")
    with _session() as session:
        tool, source = _find(session, user, project, name, lock=True)
        if source != payload.source_sha256:
            raise DiscoveryError(409, "源码已变化，请重新核验补充内容")
        # Deduplicate identical pending suggestions across contributors, not per-user cases.
        pending = session.exec(
            select(ToolContribution).where(
                ToolContribution.tool_id == tool.id,
                ToolContribution.status == "pending",
                ToolContribution.source_sha256 == source,
            )
        ).all()
        content = payload.model_dump_json()
        for row in pending:
            if json.loads(row.payload_json) == payload.model_dump():
                prior = session.exec(
                    select(ToolDiscoveryRevision).where(
                        ToolDiscoveryRevision.contribution_id == row.id,
                        ToolDiscoveryRevision.actor == _actor_name(actor),
                        ToolDiscoveryRevision.action.in_(["suggest", "support"]),
                    )
                ).first()
                if prior is None:
                    _record(
                        session,
                        tool.id,
                        actor,
                        "support",
                        None,
                        payload.model_dump(),
                        "成员认可已有补充",
                        row.id,
                    )
                return {
                    "success": True,
                    "contribution": _contribution_dict(row),
                    "deduplicated": True,
                }
        row = ToolContribution(
            tool_id=tool.id,
            source_sha256=source,
            payload_json=content,
            created_by=_actor_name(actor),
        )
        session.add(row)
        session.flush()
        _record(
            session,
            tool.id,
            actor,
            "suggest",
            None,
            payload.model_dump(),
            "成员补充公共档案",
            row.id,
        )
        return {
            "success": True,
            "contribution": _contribution_dict(row),
            "deduplicated": False,
        }


def review_contribution(
    user,
    actor: Actor,
    project: str,
    name: str,
    contribution_id: int,
    payload: ReviewPayload,
):
    _check(actor, "tool:publish")
    with _session() as session:
        tool, source = _find(session, user, project, name, lock=True)
        row = session.get(ToolContribution, contribution_id)
        if row is None or row.tool_id != tool.id:
            raise DiscoveryError(404, "补充记录不存在")
        if row.status != "pending":
            raise DiscoveryError(409, "补充记录已审核，请重新读取")
        card = _card(session, tool.id)
        if _revision(card) != payload.expected_revision:
            raise DiscoveryError(409, "档案已变化，请重新读取后审核")
        if payload.decision == "approve":
            if (
                row.source_sha256 != source
                or card is None
                or card.source_sha256 != source
            ):
                raise DiscoveryError(409, "源码或档案已过期，请重新核验后提交补充")
            data = json.loads(card.description_json)
            suggestion = ContributionPayload.model_validate_json(row.payload_json)
            if suggestion.kind == "verified_request":
                values = data.setdefault("verified_requests", [])
                if any(
                    normalize_requirement(x["requirement"])
                    == normalize_requirement(suggestion.text)
                    for x in values
                ):
                    raise DiscoveryError(
                        409, "该需求已存在，请由维护者合并条件并修订档案"
                    )
                values.append(
                    {
                        "requirement": suggestion.text,
                        "conditions": suggestion.conditions,
                        "evidence": suggestion.evidence,
                    }
                )
            else:
                key = "use_cases" if suggestion.kind == "use_case" else "limitations"
                values = data.setdefault(key, [])
                if not any(
                    normalize_requirement(value)
                    == normalize_requirement(suggestion.text)
                    for value in values
                ):
                    values.append(suggestion.text)
            try:
                replacement = CapabilityPayload(
                    **data, expected_revision=payload.expected_revision
                )
            except ValidationError as exc:
                raise DiscoveryError(
                    400, "档案条目超过限制，请由维护者整理后再合并"
                ) from exc
            _store(
                session,
                tool,
                source,
                actor,
                replacement,
                payload.expected_revision,
                action="approve",
                reason=payload.reason,
                contribution_id=row.id,
            )
            row.status = "approved"
        else:
            row.status = "rejected"
            _record(
                session,
                tool.id,
                actor,
                "reject",
                _snapshot(card),
                _snapshot(card),
                payload.reason,
                row.id,
            )
        row.reviewed_by = _actor_name(actor)
        row.reviewed_at = datetime.now()
        row.review_reason = payload.reason
        session.add(row)
        return {"success": True, "contribution": _contribution_dict(row)}


def list_contributions(user, actor, project, name, *, offset=0, limit=20):
    _check(actor, "tool:read")
    with _session() as session:
        tool, _ = _find(session, user, project, name)
        rows = session.exec(
            select(ToolContribution)
            .where(ToolContribution.tool_id == tool.id)
            .order_by(ToolContribution.id.desc())
            .offset(offset)
            .limit(limit + 1)
        ).all()
        return {
            "contributions": [_contribution_dict(row) for row in rows[:limit]],
            "next_offset": offset + limit if len(rows) > limit else None,
        }


def list_revisions(user, actor, project, name, *, offset=0, limit=20):
    _check(actor, "tool:read")
    with _session() as session:
        tool, _ = _find(session, user, project, name)
        rows = session.exec(
            select(ToolDiscoveryRevision)
            .where(ToolDiscoveryRevision.tool_id == tool.id)
            .order_by(ToolDiscoveryRevision.id.desc())
            .offset(offset)
            .limit(limit + 1)
        ).all()
        return {
            "revisions": [
                {
                    "id": row.id,
                    "action": row.action,
                    "actor": row.actor,
                    "contribution_id": row.contribution_id,
                    "before": json.loads(row.before_json),
                    "after": json.loads(row.after_json),
                    "reason": row.reason,
                    "created_at": row.created_at,
                }
                for row in rows[:limit]
            ],
            "next_offset": offset + limit if len(rows) > limit else None,
        }
