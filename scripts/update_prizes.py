
import json
import re
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

URL = "https://invoice.etax.nat.gov.tw/index.html"
OUTPUT = Path("data/prizes.json")

def fetch_official_page():
    request = urllib.request.Request(
        URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")

def main():
    html = fetch_official_page()

    if "中獎號碼" not in html:
        raise RuntimeError("官方網頁內容異常，停止更新")

    # 官方網站可能以 JavaScript 動態載入資料。
    # 在確認可可靠解析期別及獎號前，不寫入正式資料。
    period_matches = re.findall(
        r"(\d{3})年\s*(\d{2})\s*[-~～]\s*(\d{2})月",
        html
    )

    if not period_matches:
        raise RuntimeError("無法確認官方開獎期別，保留舊資料")

    print("官方網站連線成功")
    print("找到的期別：", period_matches)
    print("安全檢查完成；目前尚未啟用獎號寫入")
    print("原有 data/prizes.json 不會被修改")

if __name__ == "__main__":
    main()
