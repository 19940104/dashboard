# 可放共用的小工具/資料轉換，目前暫留，之後有需要再擴充。
def factory_alias(code: str) -> str:
    mapping = {"A1":"一廠","A2":"二廠","AB":"四廠","AK":"泰國","AF":"宜蘭"}
    return mapping.get(code, code)
