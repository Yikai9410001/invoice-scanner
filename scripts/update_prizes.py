
import json
import re
import urllib.request
from datetime import datetime, timezone, timedelta
from html.parser import HTMLParser
from pathlib import Path

URL = "https://invoice.etax.nat.gov.tw/index.html"
OUTPUT = Path("data/prizes.json")


class PrizeTableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None
        self.in_cell = False
        self.all_text = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
            self.in_cell = True

    def handle_data(self, data):
        self.all_text.append(data)
        if self.in_cell and self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.in_cell:
            value = " ".join(self.cell).strip()
            self.row.append(value)
            self.cell = None
            self.in_cell = False
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.rows.append(self.row)
            self.row = None


def fetch_page():
    request = urllib.request.Request(
        URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def extract_number(text):
    # 只接受一組完整的八位數號碼
    matches = re.findall(r"(?<!\d)\d{8}(?!\d)", text)
    if len(matches) != 1:
        raise ValueError("無法確認唯一的八位數號碼")
    return matches[0]


def extract_first_prizes(text):
    # 官方網頁可能將八位數分成兩段顯示
    prefix = text.split("同期")[0]
    digits = re.sub(r"\D", "", prefix)
    if len(digits) != 24:
        raise ValueError("頭獎號碼不是完整的三組八位數")
    numbers = [digits[i:i + 8] for i in range(0, 24, 8)]
    if len(set(numbers)) != 3:
        raise ValueError("頭獎號碼重複")
    return numbers


def main():
    html = fetch_page()
    parser = PrizeTableParser()
    parser.feed(html)

    full_text = " ".join(parser.all_text)
    periods = re.findall(
        r"(\d{3})年\s*(\d{2})\s*[-~～至]\s*(\d{2})月",
        full_text
    )
    if not periods:
        raise RuntimeError("無法辨識官方開獎期別")

    year, start_month, end_month = periods[0]
    if int(start_month) % 2 != 1:
        raise RuntimeError("開獎期別月份異常")
    if int(end_month) != int(start_month) + 1:
        raise RuntimeError("開獎期別不連續")

    # 僅從同一張完整獎號表取得資料
    required = ("特別獎", "特獎", "頭獎")
    candidates = []

    for i, row in enumerate(parser.rows):
        if len(row) < 2 or row[0] != "特別獎":
            continue

        found = {}
        for next_row in parser.rows[i:i + 10]:
            if len(next_row) >= 2:
                label = next_row[0].strip()
                if label in required and label not in found:
                    found[label] = next_row[1]

        if all(label in found for label in required):
            candidates.append(found)

    if not candidates:
        raise RuntimeError(
            "官方網頁獎號表格式無法辨識，停止更新"
        )

    parsed_results = []
    for candidate in candidates:
        try:
            result = {
                "special_prize": extract_number(
                    candidate["特別獎"]
                ),
                "grand_prize": extract_number(
                    candidate["特獎"]
                ),
                "first_prizes": extract_first_prizes(
                    candidate["頭獎"]
                )
            }
            parsed_results.append(result)
        except ValueError:
            continue

    if not parsed_results:
        raise RuntimeError("獎號驗證失敗，停止更新")

    if any(item != parsed_results[0] for item in parsed_results):
        raise RuntimeError("官方網頁出現不一致的獎號")

    prizes = parsed_results[0]
    all_numbers = [
        prizes["special_prize"],
        prizes["grand_prize"],
        *prizes["first_prizes"]
    ]

    if len(set(all_numbers)) != 5:
        raise RuntimeError("獎號有重複，停止更新")

    period = f"{year}{start_month}{end_month}"

    # 避免覆蓋較新的期別資料
    if OUTPUT.exists():
        existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
        old_period = existing.get("period", "")
        if old_period and old_period > period:
            raise RuntimeError("現有資料期別較新，停止覆蓋")

    now = datetime.now(timezone(timedelta(hours=8)))

    data = {
        "period": period,
        "roc_year": int(year),
        "start_month": int(start_month),
        "end_month": int(end_month),
        "special_prize": prizes["special_prize"],
        "grand_prize": prizes["grand_prize"],
        "first_prizes": prizes["first_prizes"],
        "source": URL,
        "updated_at": now.isoformat()
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print("官方中獎號碼資料更新成功")
    print("期別：", period)
    print("特別獎：", prizes["special_prize"])
    print("特獎：", prizes["grand_prize"])
    print("頭獎：", ", ".join(prizes["first_prizes"]))
    print("儲存位置：", OUTPUT)


if __name__ == "__main__":
    main()
