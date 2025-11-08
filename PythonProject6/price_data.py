
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime


def get_price_data(symbols, start="2022-12-01", end="2024-07-15"):
    all_data = []

    for sym in symbols:
        print(f"Đang tải dữ liệu: {sym}.VN")

        ticker = f"{sym}.VN"  # format theo Yahoo Finance
        df = yf.download(ticker, start=start, end=end, progress=False)[["Close", "Volume"]].reset_index()

        # Đổi tên cột
        df.columns = ["date", "close", "volume"]

        # Tính log return
        df["return"] = np.log(df["close"] / df["close"].shift(1))

        # Thêm biến log volume, log market cap (xấp xỉ)
        df["log_volume"] = np.log1p(df["volume"])
        df["log_mktcap"] = np.log(df["close"] * df["volume"])

        # Gắn tên công ty
        df["firm"] = sym

        all_data.append(df)

    # Gộp tất cả công ty lại
    price_data = pd.concat(all_data, ignore_index=True)

    # ========================================
    # Lấy dữ liệu VNINDEX
    # ========================================
    print("Đang tải dữ liệu VNINDEX (market return)...")

    vnindex_tickers = ["^VNINDEX", "VNINDEX", "000001.SS"]
    vnindex = None

    for ticker in vnindex_tickers:
        try:
            temp = yf.download(ticker, start=start, end=end, progress=False)[["Close"]]
            if not temp.empty:
                vnindex = temp.reset_index()
                print(f"Tải thành công từ ticker: {ticker}")
                break
        except:
            continue

    if vnindex is None or vnindex.empty:
        print("CẢNH BÁO: Không tải được VNINDEX, sử dụng market return = 0")
        price_data["market_return"] = 0.0
    else:
        vnindex.columns = ["date", "vnindex_close"]
        vnindex["market_return"] = np.log(vnindex["vnindex_close"] / vnindex["vnindex_close"].shift(1))

        print(f"VNINDEX có {len(vnindex)} ngày giao dịch")
        print(f"Có {vnindex['market_return'].notna().sum()} giá trị market_return hợp lệ")

        price_data = price_data.merge(
            vnindex[["date", "market_return"]],
            on="date",
            how="left"
        )

        missing_count = price_data["market_return"].isna().sum()
        if missing_count > 0:
            print(f"Có {missing_count} dòng thiếu market_return, đang fill = 0")
            price_data["market_return"].fillna(0, inplace=True)

    # Loại bỏ hàng trống cho return
    before_drop = len(price_data)
    price_data.dropna(subset=["return"], inplace=True)
    after_drop = len(price_data)

    print(f"Đã xóa {before_drop - after_drop} dòng có return = NaN")

    # Lưu ra CSV
    filename = "panel_data.csv"
    price_data.to_csv(filename, index=False, encoding="utf-8-sig")

    print(f"\nĐã lưu {filename} ({len(price_data)} dòng)")
    print(f"\nThống kê market_return:")
    print(price_data["market_return"].describe())
    print(f"\nKiểm tra 5 dòng đầu:")
    print(price_data[["date", "firm", "return", "market_return"]].head(10))

    return price_data


# =============================
# DEMO chạy trực tiếp
# =============================
if __name__ == "__main__":
    symbols = ["FPT", "VNM", "TCB", "GAS", "VIB"]
    start_date = "2022-12-01"
    end_date = "2024-07-15"

    df = get_price_data(symbols, start=start_date, end=end_date)
