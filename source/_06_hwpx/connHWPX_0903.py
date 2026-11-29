import pyhwpx

# -------------------------------------------------
# 5) 한글(HWP) 연결 (메인 스레드 전용)
# -------------------------------------------------
def connect_hwp():
    try:
        hwp = pyhwpx.Hwp()
        print("✅ 한글 연결 성공")
        return hwp
    except Exception as e:
        print(f"❌ 한글 연결 실패: {e}")
        return None