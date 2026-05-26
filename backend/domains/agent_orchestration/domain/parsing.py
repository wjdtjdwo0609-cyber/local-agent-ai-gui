"""Mention, verdict, and code-block parsing rules for agent turns."""

from __future__ import annotations

import re

# 레거시 고정 정규식 (하위 호환 — dev 팀용). build_mention_pattern으로 팀마다 재생성.
MENTION_PATTERN = re.compile(r"@(pm|architect|developer|qa)\b", re.IGNORECASE)

# 판정 파서 — 다양한 변형 허용:
#   "판정: APPROVED"        기본
#   "**판정**: APPROVED"     볼드 키
#   "**판정:** APPROVED"     볼드 콜론
#   "판정:**APPROVED**"       볼드 값
#   "최종 판정: APPROVED"    접두 수식어
#   "판단: APPROVED" / "결정: APPROVED"  한국어 변형
#   "Verdict: APPROVED"      영어
VERDICT_PATTERN = re.compile(
    r"(?:판정|판단|결정|verdict)"
    r"[*_`\s]*"
    r"[:：]"
    r"[*_`\s]*"
    r"(APPROVED|REJECT)\b",
    re.IGNORECASE,
)

FALLBACK_APPROVE_RE = re.compile(
    r"(?:^|[\s\n*_`>·•\-])"
    r"(승인|통과|문제\s*없음|이상\s*없음|"
    r"(?:OK|PASS|approve[ds]?|accept(?:ed)?))",
    re.IGNORECASE,
)
FALLBACK_REJECT_RE = re.compile(
    r"(?:^|[\s\n*_`>·•\-])"
    r"(거부|반려|재작업|수정\s*필요|재검토|"
    r"(?:REJECT(?:ED)?|FAIL(?:ED)?|deny|denied))",
    re.IGNORECASE,
)

CODE_BLOCK_PATTERN = re.compile(r"```(\w+)\s+([^\n`]+)\n(.*?)```", re.DOTALL)


def build_mention_pattern(agent_ids: list[str]) -> re.Pattern:
    """팀 에이전트 ids로 @멘션 정규식 동적 빌드."""
    if not agent_ids:
        return MENTION_PATTERN
    esc = "|".join(re.escape(i) for i in agent_ids)
    return re.compile(rf"@({esc})\b", re.IGNORECASE)


def parse_mentions(text: str, pattern: re.Pattern = MENTION_PATTERN) -> list[str]:
    seen = set()
    result = []
    for match in pattern.finditer(text):
        name = match.group(1).lower()
        if name not in seen:
            seen.add(name)
            result.append(name)
    return result


def parse_verdict(text: str) -> str | None:
    """
    판정 추출 — 3단계 폴백:
      1) "판정/판단/결정/Verdict: APPROVED|REJECT" 패턴
      2) 마지막 400자에서 승인/거부 신호어 (REJECT 우선 — 보수적)
      3) 어떤 신호도 없으면 None
    """
    if match := VERDICT_PATTERN.search(text):
        return match.group(1).upper()
    tail = text[-400:]
    rej = FALLBACK_REJECT_RE.search(tail)
    appr = FALLBACK_APPROVE_RE.search(tail)
    if rej and appr:
        return "REJECT" if rej.start() > appr.start() else "APPROVED"
    if rej:
        return "REJECT"
    if appr:
        return "APPROVED"
    return None

