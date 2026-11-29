"""
symbolReplace.py — 커서 직전의 키워드를 특수기호로 치환
repowiz.py 에서 Ctrl+. 로 호출.

    from symbolReplace import replace_symbol_at_cursor
    replace_symbol_at_cursor(hwp)

사용법:
    문장 중 '가운데점' 이라고 입력한 직후(커서가 바로 뒤에 있는 상태)
    Ctrl+Alt+. → '가운데점' 이 지워지고 그 자리에 ‧ 삽입
"""

# 키워드 → 치환 기호 매핑 (긴 키워드부터 매칭되도록 자동 정렬해서 사용)
SYMBOL_MAP = {
    "가운데점": "‧",
    ".": "‧",
    "꺽쇠": "｢｣",
    "화살표": "→",
    "->": "→",
    "=>": "⇒",
    ">": "▷",
    ">.": "▶",
    "별": "☆",
    "별.": "★",
    "당구장": "※",
    "ㅇ1": "①",
    "ㅇ2": "②",
    "ㅇ3": "③",
    "ㅇ4": "④",
    "ㅇ5": "⑤",
    "ㅇ6": "⑥",
    "ㅇ7": "⑦",
    "ㅇ8": "⑧",
    "ㅇ9": "⑨",
    "ㅇ10": "⑩",
    "ㅇ1.": "❶",
    "ㅇ2.": "❷",
    "ㅇ3.": "❸",
    "ㅇ4.": "❹",
    "ㅇ5.": "❺",
    "ㅇ6.": "❻",
    "ㅇ7.": "❼",
    "ㅇ8.": "❽",
    "ㅇ9.": "❾",
    "ㅁ1": "󰊱",
    "ㅁ2": "󰊲",
    "ㅁ3": "󰊳",
    "ㅁ4": "󰊴",
    "ㅁ5": "󰊵",
    "ㅁ6" : "󰊶",
    "ㅁ7": "󰊷",
    "ㅁ8": "󰊸",
    "ㅁ9": "󰊹",
    "ㅁ1.": "󰋎",
    "ㅁ2.": "󰋏",
    "ㅁ3.": "󰋐",
    "ㅁ4.": "󰋑",
    "ㅁ5.": "󰋒",
    "ㅁ6.": "󰋓",
    "ㅁ7.": "󰋔",
    "ㅁ8.": "󰋕",
    "ㅁ9.": "󰋖",
}


# 매칭 시도 시 긴 키워드부터 검사 (짧은 키워드가 긴 키워드의 일부일 경우 오작동 방지)
_SORTED_KEYWORDS = sorted(SYMBOL_MAP, key=len, reverse=True)

# 커서 직전에서 한 번에 읽어올 최대 글자 수 (등록된 키워드 중 가장 긴 것보다 넉넉하게)
MAX_READ_LEN = 10


def _read_before_cursor(hwp, list_id, para, pos, length):
    """(list_id, para, pos) 앞쪽으로 length 글자를 읽어서 반환.
    문단 처음을 넘어가면 있는 만큼만 읽는다."""
    start = max(pos - length, 0)
    if start >= pos:
        return ""
    hwp.set_pos(list_id, para, start)
    for _ in range(pos - start):
        hwp.MoveSelNextChar()
    text = hwp.get_selected_text()
    hwp.Cancel()
    return text


def replace_symbol_at_cursor(hwp):
    """커서 바로 앞의 텍스트가 등록된 키워드와 일치하면, 그 부분을 기호로 치환한다."""
    try:
        pos = hwp.get_pos()          # (list_id, para, char_pos)
        list_id, para, char_pos = pos[0], pos[1], pos[2]
    except Exception as e:
        print(f"❌ 커서 위치를 읽지 못했습니다: {e}")
        return False

    # 문서에서는 한 번만 읽어오고(최대 MAX_READ_LEN 글자), 키워드 비교는
    # 그 결과를 메모리에서 슬라이싱하는 방식으로 처리한다.
    read_len = min(MAX_READ_LEN, char_pos)
    text_before = _read_before_cursor(hwp, list_id, para, char_pos, read_len)

    for keyword in _SORTED_KEYWORDS:
        klen = len(keyword)
        if klen > len(text_before):
            continue
        if text_before[-klen:] == keyword:
            symbol = SYMBOL_MAP[keyword]

            # 키워드 부분 선택 후 삭제
            hwp.set_pos(list_id, para, char_pos - klen)
            for _ in range(klen):
                hwp.MoveSelNextChar()
            hwp.Delete()

            # 기호 삽입
            hwp.insert_text(symbol)
            print(f"✅ '{keyword}' → '{symbol}' 치환 완료")
            return True

    print("ℹ️  커서 직전에 등록된 키워드가 없습니다.")
    return False