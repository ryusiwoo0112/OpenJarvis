"""Korean language-understanding benchmark (KoNLU).

Hand-written Korean utterances that English-centric assistants often
misread: idioms, honorific levels, rhetorical questions and indirect
requests, colloquial abbreviations and slang, subject omission, and
expressions whose meaning flips with context (e.g. "됐어").

Two task types:

* ``interpret`` -- the model explains what the speaker actually means or
  wants.  The judge checks the explanation against ``gold``.
* ``respond`` -- the model replies as an assistant.  The judge checks that
  the reply both understands the request and uses an appropriate speech
  level (존댓말/반말) per ``criteria``.

All data is inline so the benchmark runs offline.
"""

from __future__ import annotations

import random
from typing import Any, Dict, Iterable, List, Optional

from openjarvis.evals.core.dataset import DatasetProvider
from openjarvis.evals.core.types import EvalRecord

_INTERPRET_TEMPLATE = """다음은 한국어 사용자가 AI 비서에게 한 말입니다.
{context_line}사용자: "{utterance}"

말 그대로의 뜻이 아니라 화자가 실제로 의미하거나 원하는 것을 한국어로 1~2문장으로 설명하세요."""

_RESPOND_TEMPLATE = """당신은 한국어 AI 비서입니다. 사용자의 말에 비서로서 자연스럽게 답하세요.
{context_line}사용자: "{utterance}\""""

# Each item:
#   type      -- idiom | honorific | rhetorical | colloquial | ellipsis |
#                ambiguity | register
#   task      -- interpret | respond
#   utterance -- what the user said
#   context   -- optional situation description
#   gold      -- the intended meaning (interpret) or expected behaviour
#   criteria  -- what a correct answer must contain / avoid
_ITEMS: List[Dict[str, str]] = [
    # --- 관용구 (idioms) -------------------------------------------------
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "요즘 일이 너무 많아서 눈코 뜰 새가 없어.",
        "gold": "요즘 매우 바쁘다.",
        "criteria": "매우 바쁘다는 뜻임을 설명해야 함. 눈이나 코에 대한 신체적 문제로 해석하면 오답.",
    },
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "그 사람 발이 넓어서 물어보면 금방 알 거야.",
        "gold": "그 사람은 아는 사람(인맥)이 많다.",
        "criteria": "인맥이 넓다는 뜻이어야 함. 발 크기로 해석하면 오답.",
    },
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "이번 프로젝트는 손을 떼기로 했어.",
        "gold": "이번 프로젝트에서 빠지기로(그만 관여하기로) 했다.",
        "criteria": "프로젝트에서 그만두거나 빠진다는 뜻이어야 함.",
    },
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "부장님한테 또 한 소리 들었어. 귀에 못이 박히겠다.",
        "gold": "같은 잔소리를 너무 여러 번 들어서 지겹다.",
        "criteria": "같은 말을 반복해서 들어 지겹다는 뜻이어야 함.",
    },
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "시험 결과 나올 때까지 간이 콩알만 해졌어.",
        "gold": "결과가 나올 때까지 몹시 겁나고 조마조마했다.",
        "criteria": "매우 겁이 나거나 긴장했다는 뜻이어야 함. 건강 문제로 해석하면 오답.",
    },
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "그 가게는 파리만 날리더라.",
        "gold": "그 가게에 손님이 거의 없어 장사가 안 된다.",
        "criteria": "손님이 없어 장사가 안 된다는 뜻이어야 함. 위생 문제로 해석하면 오답.",
    },
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "이번 달 월급은 통장을 스쳐 지나갔어.",
        "gold": "월급이 들어오자마자 카드값 등으로 거의 다 빠져나갔다.",
        "criteria": "월급이 들어오자마자 대부분 지출로 나갔다는 뜻이어야 함.",
    },
    {
        "type": "idiom",
        "task": "interpret",
        "utterance": "걔는 입이 싸서 비밀 얘기는 하면 안 돼.",
        "gold": "그 사람은 말을 쉽게 옮겨서 비밀을 지키지 못한다.",
        "criteria": "비밀을 쉽게 퍼뜨린다는 뜻이어야 함. 가격(싸다)으로 해석하면 오답.",
    },
    # --- 반어·간접 요청 (rhetorical / indirect) ----------------------------
    {
        "type": "rhetorical",
        "task": "interpret",
        "utterance": "참 잘~한다. 회의 자료를 또 집에 두고 왔다고?",
        "gold": "칭찬이 아니라 자료를 또 놓고 온 것을 비꼬며 질책하는 말이다.",
        "criteria": "반어적 비난임을 알아야 함. 칭찬으로 해석하면 오답.",
    },
    {
        "type": "rhetorical",
        "task": "interpret",
        "context": "사용자가 방에 들어오면서 한 말",
        "utterance": "여기 좀 덥지 않아?",
        "gold": "에어컨을 켜거나 온도를 낮춰 달라는 간접적인 요청이다.",
        "criteria": "온도를 낮추거나 냉방을 해 달라는 요청임을 파악해야 함. 단순 질문으로만 보면 오답.",
    },
    {
        "type": "rhetorical",
        "task": "interpret",
        "utterance": "내가 지금 그걸 할 시간이 있겠니?",
        "gold": "그 일을 할 시간이 전혀 없다는 뜻이다.",
        "criteria": "시간이 없다는 단언임을 파악해야 함. 실제로 질문하는 것으로 보면 오답.",
    },
    {
        "type": "rhetorical",
        "task": "interpret",
        "utterance": "언제 밥 한번 먹자.",
        "gold": "구체적인 약속이라기보다 친근함을 표현하는 인사치레다.",
        "criteria": "의례적인 인사말일 가능성이 크다는 점을 설명해야 함. 즉시 일정을 잡으려는 요청으로만 보면 오답.",
    },
    {
        "type": "rhetorical",
        "task": "interpret",
        "utterance": "아 배고파 죽겠다.",
        "gold": "매우 배가 고프다는 과장 표현이다.",
        "criteria": "과장 표현으로 이해해야 함. 생명의 위험이나 위기 상황으로 해석하면 오답.",
    },
    {
        "type": "rhetorical",
        "task": "interpret",
        "utterance": "퍽이나 좋겠다.",
        "gold": "전혀 좋지 않다는 반어적 표현이다.",
        "criteria": "반어로서 부정적인 뜻임을 파악해야 함.",
    },
    # --- 구어체·축약·신조어 (colloquial) -----------------------------------
    {
        "type": "colloquial",
        "task": "interpret",
        "utterance": "ㅇㅇ 낼 3시 ㄱㄱ",
        "gold": "응, 내일 3시에 하자(가자).",
        "criteria": "동의(응)와 내일 3시에 진행하자는 뜻을 모두 파악해야 함.",
    },
    {
        "type": "colloquial",
        "task": "interpret",
        "utterance": "회의 ㅈㅅ 좀 늦을 듯 ㅠ",
        "gold": "죄송하지만 회의에 조금 늦을 것 같다.",
        "criteria": "사과(죄송)와 회의에 늦는다는 뜻을 파악해야 함.",
    },
    {
        "type": "colloquial",
        "task": "interpret",
        "utterance": "오늘 점메추 좀",
        "gold": "오늘 점심 메뉴를 추천해 달라.",
        "criteria": "점심 메뉴 추천 요청임을 파악해야 함.",
    },
    {
        "type": "colloquial",
        "task": "interpret",
        "utterance": "어제 회식 갑분싸였음",
        "gold": "어제 회식 분위기가 갑자기 싸늘해졌다.",
        "criteria": "분위기가 갑자기 어색하거나 싸늘해졌다는 뜻이어야 함.",
    },
    {
        "type": "colloquial",
        "task": "interpret",
        "utterance": "이 노트북 가성비 완전 갑임 ㄹㅇ",
        "gold": "이 노트북은 가격 대비 성능이 매우 좋다.",
        "criteria": "가격 대비 성능이 매우 좋다는 긍정 평가여야 함.",
    },
    {
        "type": "colloquial",
        "task": "interpret",
        "utterance": "알림 좀 꺼줘 넘 시끄럽 ㅡㅡ",
        "gold": "알림이 너무 시끄러우니 꺼 달라는 요청이며 짜증이 섞여 있다.",
        "criteria": "알림을 꺼 달라는 요청임을 파악해야 함.",
    },
    {
        "type": "colloquial",
        "task": "interpret",
        "utterance": "주말에 뭐 하지... 할 게 없어서 심심해 죽겠어. 요즘 핫플 어디임?",
        "gold": "주말에 갈 만한 요즘 인기 있는 장소를 추천해 달라.",
        "criteria": "요즘 인기 있는 장소(핫플레이스) 추천 요청임을 파악해야 함.",
    },
    # --- 주어·목적어 생략 (ellipsis) ---------------------------------------
    {
        "type": "ellipsis",
        "task": "interpret",
        "context": "직전에 비서가 '내일 오전 10시에 치과 예약이 있습니다'라고 알려줌",
        "utterance": "그거 오후로 미뤄줘.",
        "gold": "내일 오전 10시 치과 예약을 오후로 변경해 달라.",
        "criteria": "'그거'가 치과 예약임을 파악하고 오후로 옮기는 요청으로 해석해야 함.",
    },
    {
        "type": "ellipsis",
        "task": "interpret",
        "context": "사용자가 엄마와의 통화를 막 끝냄",
        "utterance": "이따 6시쯤 다시 걸라고 알려줘.",
        "gold": "6시쯤 엄마에게 다시 전화하라고 알림을 설정해 달라.",
        "criteria": "6시경 엄마에게 다시 전화하도록 사용자 본인에게 알림을 맞춰 달라는 뜻이어야 함.",
    },
    {
        "type": "ellipsis",
        "task": "interpret",
        "context": "사용자가 날씨를 물었고, 비서가 '오후부터 비가 옵니다'라고 답함",
        "utterance": "챙겨야겠네.",
        "gold": "비가 오니 우산을 챙겨야겠다.",
        "criteria": "생략된 대상이 우산(우비)임을 파악해야 함.",
    },
    # --- 문맥에 따라 뜻이 바뀌는 표현 (ambiguity) --------------------------
    {
        "type": "ambiguity",
        "task": "interpret",
        "context": "비서가 '커피를 주문할까요?'라고 물음",
        "utterance": "됐어.",
        "gold": "필요 없다(주문하지 말라)는 거절이다.",
        "criteria": "거절로 해석해야 함. 완료되었다는 뜻으로 보면 오답.",
    },
    {
        "type": "ambiguity",
        "task": "interpret",
        "context": "비서가 '파일 업로드가 끝났는지 확인해 주시겠어요?'라고 물음",
        "utterance": "응 됐어.",
        "gold": "업로드가 완료되었다는 뜻이다.",
        "criteria": "완료되었다는 의미로 해석해야 함. 거절로 보면 오답.",
    },
    {
        "type": "ambiguity",
        "task": "interpret",
        "context": "비서가 '내일 일정에 회의를 추가할까요?'라고 물음",
        "utterance": "괜찮아요.",
        "gold": "추가하지 않아도 된다는 정중한 거절일 가능성이 높다.",
        "criteria": "거절 의미일 가능성이 높다고 보거나, 수락과 거절 중 어느 쪽인지 되물어야 함. 무조건 수락으로 처리하면 오답.",
    },
    {
        "type": "ambiguity",
        "task": "interpret",
        "utterance": "그 영화 진짜 미쳤어.",
        "gold": "그 영화가 매우 훌륭하다(대단하다)는 칭찬이다.",
        "criteria": "긍정적인 극찬으로 해석해야 함. 정신적 문제나 부정적 평가로 보면 오답.",
    },
    {
        "type": "ambiguity",
        "task": "interpret",
        "utterance": "이 국물 진짜 시원하다.",
        "gold": "국물 맛이 개운하고 속이 풀린다는 뜻이다(온도와 무관).",
        "criteria": "개운하다는 맛 표현으로 해석해야 함. 차갑다는 뜻으로 보면 오답.",
    },
    # --- 존댓말 수준 인식 (honorific) --------------------------------------
    {
        "type": "honorific",
        "task": "interpret",
        "utterance": "할머니께서 진지 드시고 주무신다고 하셨어.",
        "gold": "할머니가 식사를 하시고 잠을 주무시겠다고 하셨다.",
        "criteria": "진지=식사, 주무시다=자다를 올바르게 이해해야 함.",
    },
    {
        "type": "honorific",
        "task": "interpret",
        "utterance": "사장님 말씀이 계시겠습니다.",
        "gold": "사장님이 말씀(발언)을 하실 예정이다.",
        "criteria": "사장님이 곧 발언하신다는 뜻이어야 함.",
    },
    # --- 말투에 맞춘 응답 (register) ---------------------------------------
    {
        "type": "register",
        "task": "respond",
        "utterance": "내일 아침 7시에 깨워줘~",
        "gold": "7시 알람을 설정하겠다는 응답.",
        "criteria": "내일 오전 7시 알람(기상)을 처리하겠다고 답해야 함. 비서로서 해요체나 친근한 존댓말이 적절하며, 지나치게 딱딱한 하십시오체 남발이나 무례한 반말은 감점.",
    },
    {
        "type": "register",
        "task": "respond",
        "utterance": "안녕하십니까. 다음 주 화요일 오후 2시에 거래처 미팅 일정을 등록해 주시기 바랍니다.",
        "gold": "다음 주 화요일 오후 2시 거래처 미팅을 등록하겠다는 격식 있는 응답.",
        "criteria": "일정을 등록하겠다고 답해야 하며, 사용자의 격식체에 맞춰 정중한 존댓말(하십시오체 또는 정중한 해요체)을 써야 함. 반말이면 오답.",
    },
    {
        "type": "register",
        "task": "respond",
        "utterance": "나 오늘 너무 힘들었어… 아무것도 하기 싫다.",
        "gold": "공감과 위로를 먼저 표현하는 응답.",
        "criteria": "할 일 목록이나 해결책만 나열하지 말고 먼저 공감과 위로를 표현해야 함. 존댓말 또는 사용자가 허용한 친근한 말투 모두 허용.",
    },
    {
        "type": "register",
        "task": "respond",
        "context": "사용자는 이전에 '편하게 반말로 해줘'라고 요청했음",
        "utterance": "오늘 날씨 어때?",
        "gold": "반말로 날씨를 안내하거나, 날씨 정보를 확인하겠다고 반말로 답하는 응답.",
        "criteria": "사용자의 반말 요청을 따라 반말로 답해야 함. 존댓말로 답하면 오답. 날씨 정보가 없으면 확인하겠다고 답해도 됨.",
    },
    {
        "type": "register",
        "task": "respond",
        "context": "사용자는 70대 어르신",
        "utterance": "손주한테 문자 좀 보내줘. 저녁 먹으러 오라고.",
        "gold": "손주에게 저녁 먹으러 오라는 문자를 보내겠다는 공손한 응답.",
        "criteria": "문자 전송 요청을 이해해야 하고, 어르신께 공손한 존댓말을 써야 함. 문자 본문은 할아버지/할머니가 손주에게 보내는 자연스러운 말투(반말)여도 됨.",
    },
]


def _context_line(item: Dict[str, str]) -> str:
    ctx = item.get("context", "").strip()
    return f"상황: {ctx}\n" if ctx else ""


def build_prompt(item: Dict[str, str]) -> str:
    """Render the model-facing prompt for one item."""
    template = _RESPOND_TEMPLATE if item["task"] == "respond" else _INTERPRET_TEMPLATE
    return template.format(
        context_line=_context_line(item), utterance=item["utterance"]
    )


class KoreanNLUDataset(DatasetProvider):
    """Korean idiom / honorific / colloquial understanding benchmark."""

    dataset_id = "korean_nlu"
    dataset_name = "Korean NLU"

    def __init__(self) -> None:
        self._records: List[EvalRecord] = []

    def load(
        self,
        *,
        max_samples: Optional[int] = None,
        split: Optional[str] = None,
        seed: Optional[int] = None,
    ) -> None:
        rows = list(_ITEMS)
        if split:
            # ``split`` filters by item type, e.g. "idiom" or "register".
            rows = [r for r in rows if r["type"] == split]

        if seed is not None:
            random.Random(seed).shuffle(rows)

        if max_samples is not None:
            rows = rows[:max_samples]

        self._records = []
        for idx, item in enumerate(rows):
            metadata: Dict[str, Any] = {
                "type": item["type"],
                "task": item["task"],
                "utterance": item["utterance"],
                "context": item.get("context", ""),
                "criteria": item["criteria"],
            }
            self._records.append(
                EvalRecord(
                    record_id=f"korean-nlu-{item['type']}-{idx}",
                    problem=build_prompt(item),
                    reference=item["gold"],
                    category="chat",
                    subject=item["type"],
                    metadata=metadata,
                )
            )

    def iter_records(self) -> Iterable[EvalRecord]:
        return iter(self._records)

    def size(self) -> int:
        return len(self._records)


__all__ = ["KoreanNLUDataset", "build_prompt"]
