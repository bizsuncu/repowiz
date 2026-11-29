import os
from settings import get_setting, register_on_change   # ← register_on_change 추가
import paraStyle                                       # 문단 서식 유형(기호·글꼴·크기·색)


def _build_markers():
    """지금 고른 문단 서식 유형(paraStyle)을 반영해 MARKERS 리스트를 새로 만든다.
    (예전에는 settings.txt 의 글꼴·색만 썼다 — 이제 크기와 ㅇ 문단 기호도 유형에서 온다)"""
    lv = paraStyle.get_active_style()["levels"]
    # 글자색 '적용 안 함'이면 색은 None → outlineNumber.set_char_shape 가 색을 건드리지 않는다
    col = paraStyle.level_color
    mieum_font, mieum_size, mieum_color = lv["mieum"]["font"], lv["mieum"]["size"], col(lv["mieum"])
    ieung_font, ieung_size, ieung_color = lv["ieung"]["font"], lv["ieung"]["size"], col(lv["ieung"])
    dash_font, dash_size, dash_color = lv["dash"]["font"], lv["dash"]["size"], col(lv["dash"])
    asterisk_font, asterisk_size, asterisk_color = (lv["asterisk"]["font"], lv["asterisk"]["size"],
                                                    col(lv["asterisk"]))
    ieung_symbol = lv["ieung"].get("symbol", "ㅇ")   # "ㅇ"(이응)·"◦"(작은 동그라미)·"○"(큰 동그라미)

    # 기호 앞 띄어쓰기 — 문단 서식 유형의 '앞 칸' 값(ㅁ 0 · ㅇ 1 · - 3 이 기본)
    sp_m = " " * paraStyle.level_indent(lv, "mieum")
    sp_i = " " * paraStyle.level_indent(lv, "ieung")
    sp_d = " " * paraStyle.level_indent(lv, "dash")

    markers = [
        ("ㅁ1.", sp_m + "󰋎", mieum_font, mieum_size, mieum_color),
        ("ㅁ2.", sp_m + "󰋏", mieum_font, mieum_size, mieum_color),
        ("ㅁ3.", sp_m + "󰋐", mieum_font, mieum_size, mieum_color),
        ("ㅁ4.", sp_m + "󰋑", mieum_font, mieum_size, mieum_color),
        ("ㅁ5.", sp_m + "󰋒", mieum_font, mieum_size, mieum_color),
        ("ㅁ6.", sp_m + "󰋓", mieum_font, mieum_size, mieum_color),
        ("ㅁ7.", sp_m + "󰋔", mieum_font, mieum_size, mieum_color),
        ("ㅁ8.", sp_m + "󰋕", mieum_font, mieum_size, mieum_color),
        ("ㅁ9.", sp_m + "󰋖", mieum_font, mieum_size, mieum_color),

        ("ㅁ1", sp_m + "󰊱", mieum_font, mieum_size, mieum_color),
        ("ㅁ2", sp_m + "󰊲", mieum_font, mieum_size, mieum_color),
        ("ㅁ3", sp_m + "󰊳", mieum_font, mieum_size, mieum_color),
        ("ㅁ4", sp_m + "󰊴", mieum_font, mieum_size, mieum_color),
        ("ㅁ5", sp_m + "󰊵", mieum_font, mieum_size, mieum_color),
        ("ㅁ6", sp_m + "󰊶", mieum_font, mieum_size, mieum_color),
        ("ㅁ7", sp_m + "󰊷", mieum_font, mieum_size, mieum_color),
        ("ㅁ8", sp_m + "󰊸", mieum_font, mieum_size, mieum_color),
        ("ㅁ9", sp_m + "󰊹", mieum_font, mieum_size, mieum_color),

        ("󰊱", sp_m + "󰊱", mieum_font, mieum_size, mieum_color),
        ("󰊲", sp_m + "󰊲", mieum_font, mieum_size, mieum_color),
        ("󰊳", sp_m + "󰊳", mieum_font, mieum_size, mieum_color),
        ("󰊴", sp_m + "󰊴", mieum_font, mieum_size, mieum_color),
        ("󰊵", sp_m + "󰊵", mieum_font, mieum_size, mieum_color),
        ("󰊶", sp_m + "󰊶", mieum_font, mieum_size, mieum_color),
        ("󰊷", sp_m + "󰊷", mieum_font, mieum_size, mieum_color),
        ("󰊸", sp_m + "󰊸", mieum_font, mieum_size, mieum_color),
        ("󰊹", sp_m + "󰊹", mieum_font, mieum_size, mieum_color),

        ("󰋎", sp_m + "󰋎", mieum_font, mieum_size, mieum_color),
        ("󰋏", sp_m + "󰋏", mieum_font, mieum_size, mieum_color),
        ("󰋐", sp_m + "󰋐", mieum_font, mieum_size, mieum_color),
        ("󰋑", sp_m + "󰋑", mieum_font, mieum_size, mieum_color),
        ("󰋒", sp_m + "󰋒", mieum_font, mieum_size, mieum_color),
        ("󰋓", sp_m + "󰋓", mieum_font, mieum_size, mieum_color),
        ("󰋔", sp_m + "󰋔", mieum_font, mieum_size, mieum_color),
        ("󰋕", sp_m + "󰋕", mieum_font, mieum_size, mieum_color),
        ("󰋖", sp_m + "󰋖", mieum_font, mieum_size, mieum_color),

        ("ㅁ", sp_m + "□",  mieum_font, mieum_size, mieum_color),
        ("□", sp_m + "□",  mieum_font, mieum_size, mieum_color),

        ("ㅇ1.", sp_i + "❶", ieung_font, ieung_size, ieung_color),
        ("ㅇ2.", sp_i + "❷", ieung_font, ieung_size, ieung_color),
        ("ㅇ3.", sp_i + "❸", ieung_font, ieung_size, ieung_color),
        ("ㅇ4.", sp_i + "❹", ieung_font, ieung_size, ieung_color),
        ("ㅇ5.", sp_i + "❺", ieung_font, ieung_size, ieung_color),
        ("ㅇ6.", sp_i + "❻", ieung_font, ieung_size, ieung_color),
        ("ㅇ7.", sp_i + "❼", ieung_font, ieung_size, ieung_color),
        ("ㅇ8.", sp_i + "❽", ieung_font, ieung_size, ieung_color),
        ("ㅇ9.", sp_i + "❾", ieung_font, ieung_size, ieung_color),

        ("ㅇ1", sp_i + "①", ieung_font, ieung_size, ieung_color),
        ("ㅇ2", sp_i + "②", ieung_font, ieung_size, ieung_color),
        ("ㅇ3", sp_i + "③", ieung_font, ieung_size, ieung_color),
        ("ㅇ4", sp_i + "④", ieung_font, ieung_size, ieung_color),
        ("ㅇ5", sp_i + "⑤", ieung_font, ieung_size, ieung_color),
        ("ㅇ6", sp_i + "⑥", ieung_font, ieung_size, ieung_color),
        ("ㅇ7", sp_i + "⑦", ieung_font, ieung_size, ieung_color),
        ("ㅇ8", sp_i + "⑧", ieung_font, ieung_size, ieung_color),
        ("ㅇ9", sp_i + "⑨", ieung_font, ieung_size, ieung_color),

        # ㅇ 문단 — 'ㅇ'(이응)·'◦'(작은 동그라미)·'○'(큰 동그라미) 중 무엇을 입력해도
        # 고른 유형의 기호로 바꾼다.
        ("ㅇ", sp_i + ieung_symbol,  ieung_font, ieung_size, ieung_color),
        ("◦", sp_i + ieung_symbol,  ieung_font, ieung_size, ieung_color),
        ("○", sp_i + ieung_symbol,  ieung_font, ieung_size, ieung_color),

        ("①", sp_i + "①", ieung_font, ieung_size, ieung_color),
        ("②", sp_i + "②", ieung_font, ieung_size, ieung_color),
        ("③", sp_i + "③", ieung_font, ieung_size, ieung_color),
        ("④", sp_i + "④", ieung_font, ieung_size, ieung_color),
        ("⑤", sp_i + "⑤", ieung_font, ieung_size, ieung_color),
        ("⑥", sp_i + "⑥", ieung_font, ieung_size, ieung_color),
        ("⑦", sp_i + "⑦", ieung_font, ieung_size, ieung_color),
        ("⑧", sp_i + "⑧", ieung_font, ieung_size, ieung_color),
        ("⑨", sp_i + "⑨", ieung_font, ieung_size, ieung_color),

        ("❶", sp_i + "❶", ieung_font, ieung_size, ieung_color),
        ("❷", sp_i + "❷", ieung_font, ieung_size, ieung_color),
        ("❸", sp_i + "❸", ieung_font, ieung_size, ieung_color),
        ("❹", sp_i + "❹", ieung_font, ieung_size, ieung_color),
        ("❺", sp_i + "❺", ieung_font, ieung_size, ieung_color),
        ("❻", sp_i + "❻", ieung_font, ieung_size, ieung_color),
        ("❼", sp_i + "❼", ieung_font, ieung_size, ieung_color),
        ("❽", sp_i + "❽", ieung_font, ieung_size, ieung_color),
        ("❾", sp_i + "❾", ieung_font, ieung_size, ieung_color),

        ("-",  sp_d + "-",   dash_font,  dash_size, dash_color),
        ("*",  "*",   asterisk_font, asterisk_size, asterisk_color),
    ]
    return markers


MARKERS = _build_markers()      # 최초 1회 생성


def _build_number_style():
    """'1.' '2.' … 로 시작하는 문단의 글꼴·크기·글자색(문단 서식 유형의 '1. 문단')."""
    lv = paraStyle.get_active_style()["levels"]["number"]
    return {"font": lv["font"], "size": lv["size"], "color": paraStyle.level_color(lv)}


NUMBER_STYLE = _build_number_style()   # outlineNumber.classify 가 읽는다(내용만 갱신)
DEFAULT_COLOR_NAME = get_setting("numbox_color")


def _build_para_indent():
    """* 문단용 — '앞 문단 + N칸'의 N, 그리고 * 를 적용할 앞 문단 띄어쓰기 최대값
    (ㅁ·ㅇ·- 중 가장 큰 앞 칸. 그보다 깊으면 이미 * 문단으로 보고 건너뛴다)."""
    lv = paraStyle.get_active_style()["levels"]
    return {"asterisk": paraStyle.level_indent(lv, "asterisk"),
            "max_parent": max(paraStyle.level_indent(lv, k) for k in ("mieum", "ieung", "dash"))}


PARA_INDENT = _build_para_indent()


def _refresh_markers():
    """설정이 바뀌면(서식 유형 저장·변경 포함) 호출됨 — MARKERS 를 최신 값으로 재생성."""
    global DEFAULT_COLOR_NAME
    MARKERS[:] = _build_markers()          # 같은 리스트 객체 내용만 교체 (참조 유지)
    NUMBER_STYLE.clear()
    NUMBER_STYLE.update(_build_number_style())
    PARA_INDENT.clear()
    PARA_INDENT.update(_build_para_indent())
    DEFAULT_COLOR_NAME = get_setting("numbox_color")
    print("   🔄 constants.py 설정 갱신 완료")


register_on_change(_refresh_markers)       # ← 이 줄이 빠져 있던 핵심


# =================================================================================================
# 색상 관련 상수 (변경 없음)
# =================================================================================================

COLOR_NAMES = "기본|빨강|노랑|주황|초록|파랑|남색|보라"

TABLE_FILL_COLORS = {
    "파랑": (0xEA, 0xF2, 0xFB),
    "초록": (0xE9, 0xF6, 0xEC),
    "노랑": (0xFF, 0xFC, 0xE8),
    "주황": (0xFD, 0xF0, 0xE3),
    "남색": (0xE7, 0xEA, 0xF6),
    "보라": (0xF3, 0xEA, 0xF6),
    "빨강": (0xFC, 0xEC, 0xEC),
}
NUMBER_BOX_COLOR = {
    "파랑": (0x1F, 0x5E, 0x99),
    "초록": (0x33, 0x7A, 0x47),
    "남색": (0x1E, 0x35, 0x66),
    "빨강": (0xB8, 0x30, 0x30),
    "노랑": (0xC9, 0x9A, 0x0A),
    "주황": (0xC0, 0x63, 0x1F),
    "보라": (0x6B, 0x35, 0x82),
}