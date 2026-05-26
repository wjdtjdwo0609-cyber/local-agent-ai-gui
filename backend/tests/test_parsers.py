"""파서 3종 회귀 테스트."""
from backend.orchestrator import (
    CODE_BLOCK_PATTERN,
    Orchestrator,
)


def _mentions(text):
    return Orchestrator._parse_mentions(text)


def _verdict(text):
    return Orchestrator._parse_verdict(text)


# --- @멘션 ---


def test_mention_basic():
    assert _mentions("@pm") == ["pm"]
    assert _mentions("@architect 해줘") == ["architect"]


def test_mention_case_insensitive():
    assert _mentions("@PM") == ["pm"]
    assert _mentions("@Developer") == ["developer"]


def test_mention_dedupe_preserves_order():
    assert _mentions("@pm @architect @pm @developer") == [
        "pm",
        "architect",
        "developer",
    ]


def test_mention_no_false_positive_on_email():
    # @gmail.com 같은 건 매치 안됨 (허용된 4개만)
    assert _mentions("user@gmail.com") == []
    assert _mentions("@foo @bar") == []


def test_mention_requires_word_boundary():
    assert _mentions("@pm-ish") == ["pm"]  # \b 규칙상 - 앞에서 끊김 → 매치됨
    assert _mentions("@pmx") == []  # pmx는 매치 안 됨


# --- 판정 ---


def test_verdict_approved_simple():
    assert _verdict("판정: APPROVED") == "APPROVED"
    assert _verdict("판정: reject") == "REJECT"


def test_verdict_with_markdown():
    assert _verdict("판정: **APPROVED**") == "APPROVED"
    assert _verdict("판정: `REJECT`") == "REJECT"


def test_verdict_full_colon():
    assert _verdict("판정: APPROVED") == "APPROVED"
    assert _verdict("판정:APPROVED") == "APPROVED"
    assert _verdict("판정 : APPROVED") == "APPROVED"


def test_verdict_none():
    assert _verdict("그냥 텍스트") is None
    assert _verdict("판정: MAYBE") is None


# --- 추가 회귀: LLM이 자주 쓰는 변형들 ---


def test_verdict_bold_key():
    """**판정**: APPROVED — 마크다운 볼드 키 (가장 흔한 실패 케이스)."""
    assert _verdict("**판정**: APPROVED") == "APPROVED"
    assert _verdict("**판정**: REJECT") == "REJECT"


def test_verdict_bold_colon():
    """**판정:** APPROVED — 콜론까지 볼드."""
    assert _verdict("**판정:** APPROVED") == "APPROVED"


def test_verdict_bold_both_sides():
    """**판정**: **APPROVED** — 키와 값 둘 다 볼드."""
    assert _verdict("**판정**: **APPROVED**") == "APPROVED"
    assert _verdict("**판정**: **REJECT**") == "REJECT"


def test_verdict_korean_synonyms():
    """판단/결정 같은 한국어 변형."""
    assert _verdict("판단: APPROVED") == "APPROVED"
    assert _verdict("결정: REJECT") == "REJECT"


def test_verdict_english_keyword():
    """Verdict: APPROVED — 영어 변형."""
    assert _verdict("Verdict: APPROVED") == "APPROVED"
    assert _verdict("verdict: reject") == "REJECT"


def test_verdict_with_prefix():
    """최종 판정 등 접두 수식어."""
    assert _verdict("최종 판정: APPROVED") == "APPROVED"
    assert _verdict("## 최종 판정\n판정: APPROVED") == "APPROVED"


def test_verdict_fullwidth_colon():
    """전각 콜론 ：."""
    assert _verdict("판정： APPROVED") == "APPROVED"


def test_verdict_fallback_approve_keyword():
    """판정 키워드 없어도 마지막 영역에 '승인/통과' 있으면 APPROVED."""
    text = "검토 완료. 모든 체크리스트 통과.\n\n승인합니다."
    assert _verdict(text) == "APPROVED"


def test_verdict_fallback_reject_keyword():
    """판정 키워드 없어도 마지막 영역에 '거부/반려' 있으면 REJECT."""
    text = "이슈 발견. 다음 부분 보완 필요.\n\n반려"
    assert _verdict(text) == "REJECT"


def test_verdict_fallback_prefers_later():
    """승인·거부 둘 다 있으면 더 뒤에 나온 것."""
    text = "초기엔 거부였지만\n\n결과적으로 승인합니다."
    assert _verdict(text) == "APPROVED"


def test_verdict_fallback_does_not_match_negation():
    """본문 중간에 '거부' 한 단어 있어도 마지막 200자 안이 아니면 무시."""
    long_filler = "x" * 500
    text = "거부할 만한 이유가 있는지 검토했고...\n" + long_filler + "\n결과 없음"
    # 명시적 판정·승인·거부 신호어 없음 → None
    assert _verdict(text) is None


# --- 코드 블록 ---


def test_code_block_single():
    text = """보세요:
```python hello.py
print("hi")
```
"""
    matches = list(CODE_BLOCK_PATTERN.finditer(text))
    assert len(matches) == 1
    lang, path, code = matches[0].group(1), matches[0].group(2).strip(), matches[0].group(3)
    assert lang == "python"
    assert path == "hello.py"
    assert code.strip() == 'print("hi")'


def test_code_block_multiple():
    text = """
```javascript app.js
const x = 1;
```
사이 텍스트
```html index.html
<div></div>
```
"""
    matches = list(CODE_BLOCK_PATTERN.finditer(text))
    assert len(matches) == 2
    assert matches[0].group(2).strip() == "app.js"
    assert matches[1].group(2).strip() == "index.html"


def test_code_block_with_nested_path():
    text = "```python src/utils/helpers.py\nreturn 1\n```"
    m = CODE_BLOCK_PATTERN.search(text)
    assert m is not None
    assert m.group(2).strip() == "src/utils/helpers.py"
