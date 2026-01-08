import pandas as pd
from datetime import datetime

def normalize_date(date_str):
    if not isinstance(date_str, str):
        return ""
    date_str = date_str.strip()
    try:
        return datetime.strptime(date_str, "%d/%m/%Y").strftime("%Y-%m-%d")
    except:
        return date_str  # không đổi nếu parse lỗi

# ---------------------
# ĐỌC FILE VÀ CHUẨN HÓA
# ---------------------
df = pd.read_csv("stock_news_vietstock.csv")

# Nếu cột tên là "date"
df["date"] = df["date"].astype(str).apply(normalize_date)

# Lưu lại
df.to_csv("stock_news_vietstock_final.csv", index=False, encoding="utf-8-sig")

print("✔ Đã chuẩn hoá xong! File mới: stock_news_vietstock_final.csv")
