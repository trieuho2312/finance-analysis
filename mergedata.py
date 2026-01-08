import pandas as pd
import numpy as np
from datetime import datetime
import os


def merge_financial_data():
    """
    Gộp dữ liệu giá và chỉ số tài chính, thêm các chỉ số cần thiết
    """

    # ========================================
    # 1. ĐỌC DỮ LIỆU
    # ========================================
    print("=" * 80)
    print("ĐANG TẢI DỮ LIỆU...")
    print("=" * 80)

    # Đọc dữ liệu giá
    price_df = pd.read_csv('panel_data.csv')
    price_df['date'] = pd.to_datetime(price_df['date'])
    print(f"✓ Đã tải panel_data.csv: {len(price_df)} dòng")

    # Đọc dữ liệu chỉ số tài chính
    financial_df = pd.read_excel('Financial_Indicators_2023_2024.xlsx')
    print(f"✓ Đã tải Financial_Indicators_2023_2024.xlsx: {len(financial_df)} dòng")

    # ========================================
    # 2. CHUẨN BỊ DỮ LIỆU TÀI CHÍNH
    # ========================================
    print("\n" + "=" * 80)
    print("CHUẨN BỊ DỮ LIỆU TÀI CHÍNH...")
    print("=" * 80)

    # Chuyển đổi các cột sang numeric
    numeric_columns = [col for col in financial_df.columns if col != 'Mã CK']
    for col in numeric_columns:
        financial_df[col] = pd.to_numeric(financial_df[col], errors='coerce')

    # Tạo DataFrame cho năm 2023
    df_2023 = financial_df[['Mã CK']].copy()
    df_2023['year'] = 2023
    df_2023['EPS'] = financial_df['EPS 4 quý_2023']
    df_2023['BVPS'] = financial_df['BVPS cơ bản_2023']
    df_2023['PE'] = financial_df['P/E cơ bản_2023']
    df_2023['ROEA'] = financial_df['ROEA_2023']

    # Tạo DataFrame cho năm 2024
    df_2024 = financial_df[['Mã CK']].copy()
    df_2024['year'] = 2024
    df_2024['EPS'] = financial_df['EPS 4 quý_2024']
    df_2024['BVPS'] = financial_df['BVPS cơ bản_2024']
    df_2024['PE'] = financial_df['P/E cơ bản_2024']
    df_2024['ROEA'] = financial_df['ROEA_2024']

    # Gộp 2023 và 2024
    annual_data = pd.concat([df_2023, df_2024], ignore_index=True)
    annual_data.rename(columns={'Mã CK': 'firm'}, inplace=True)

    print(f"✓ Đã tạo dữ liệu annual: {len(annual_data)} dòng")

    # ========================================
    # 3. LOAD HOẶC NHẬP SỐ CỔ PHIẾU LƯU HÀNH
    # ========================================
    shares_file = 'shares_outstanding_data.csv'

    # Kiểm tra xem đã có file lưu shares_outstanding chưa
    if os.path.exists(shares_file):
        print("\n" + "=" * 80)
        print("TÌM THẤY FILE SHARES_OUTSTANDING ĐÃ LƯU")
        print("=" * 80)

        shares_df = pd.read_csv(shares_file)
        print(f"✓ Đã load {len(shares_df)} dòng từ {shares_file}")

        # Hiển thị dữ liệu đã có
        print("\nDữ liệu hiện tại:")
        print(shares_df.to_string(index=False))

        # Hỏi người dùng có muốn cập nhật không
        print("\nTùy chọn:")
        print("1. Sử dụng dữ liệu hiện tại")
        print("2. Nhập lại toàn bộ")
        print("3. Thêm/sửa từng công ty")

        choice = input("\nNhập lựa chọn (1/2/3): ").strip()

        if choice == '1':
            # Merge với annual_data
            annual_data = annual_data.merge(
                shares_df[['firm', 'year', 'shares_outstanding']],
                on=['firm', 'year'],
                how='left'
            )
        elif choice == '2':
            # Nhập lại toàn bộ
            annual_data = input_shares_outstanding(annual_data, shares_file)
        else:
            # Cập nhật từng công ty
            annual_data = update_shares_outstanding(annual_data, shares_df, shares_file)
    else:
        # Nhập mới hoàn toàn
        annual_data = input_shares_outstanding(annual_data, shares_file)

    # ========================================
    # 4. GẮN THÔNG TIN TÀI CHÍNH VÀO DỮ LIỆU GIÁ
    # ========================================
    print("\n" + "=" * 80)
    print("GẮN THÔNG TIN TÀI CHÍNH VÀO DỮ LIỆU GIÁ...")
    print("=" * 80)

    # Thêm cột year vào price_df
    price_df['year'] = price_df['date'].dt.year

    # Merge dữ liệu
    merged_df = price_df.merge(
        annual_data,
        on=['firm', 'year'],
        how='left'
    )

    print(f"✓ Đã gộp dữ liệu: {len(merged_df)} dòng")

    # ========================================
    # 5. TÍNH CÁC CHỈ SỐ BỔ SUNG
    # ========================================
    print("\n" + "=" * 80)
    print("TÍNH CÁC CHỈ SỐ BỔ SUNG...")
    print("=" * 80)

    # 5.1. Tính B/M (Book-to-Market ratio)
    merged_df['BM'] = merged_df['BVPS'] / merged_df['close']
    valid_bm = merged_df['BM'].notna().sum()
    print(f"✓ Đã tính B/M ratio: {valid_bm:,} giá trị hợp lệ")

    # 5.2. Tính Market Cap
    merged_df['market_cap'] = merged_df['close'] * merged_df['shares_outstanding']
    valid_mcap = merged_df['market_cap'].notna().sum()
    print(f"✓ Đã tính Market Cap: {valid_mcap:,} giá trị hợp lệ")

    # 5.3. Tính Log Market Cap (xử lý an toàn)
    merged_df['log_market_cap'] = np.log(merged_df['market_cap'].replace(0, np.nan))
    valid_log_cap = merged_df['log_market_cap'].notna().sum()
    print(f"✓ Đã tính Log Market Cap: {valid_log_cap:,} giá trị hợp lệ")

    # 5.4. Tính Liquidity
    merged_df['liquidity'] = merged_df['volume'] / merged_df['shares_outstanding']
    merged_df['turnover'] = merged_df['volume'] * merged_df['close']
    valid_liq = merged_df['liquidity'].notna().sum()
    print(f"✓ Đã tính Liquidity: {valid_liq:,} giá trị hợp lệ")
    print(f"✓ Đã tính Turnover: {valid_liq:,} giá trị hợp lệ")

    # ========================================
    # 6. SẮP XẾP VÀ LƯU KẾT QUẢ
    # ========================================
    print("\n" + "=" * 80)
    print("LƯU KẾT QUẢ...")
    print("=" * 80)

    # Sắp xếp cột
    column_order = [
        'date', 'firm', 'year',
        'close', 'volume', 'return', 'market_return',
        'shares_outstanding',
        'EPS', 'BVPS', 'PE', 'ROEA',
        'BM', 'market_cap', 'log_market_cap',
        'liquidity', 'turnover'
    ]

    # Chỉ giữ các cột có trong dataframe
    available_columns = [col for col in column_order if col in merged_df.columns]
    merged_df = merged_df[available_columns]

    # Lưu file chính
    output_file = 'merged_panel_data.csv'
    merged_df.to_csv(output_file, index=False, encoding='utf-8-sig')
    print(f"✓ Đã lưu file: {output_file}")

    # Lưu file annual data (có shares_outstanding đã nhập)
    annual_output = 'annual_financial_data.xlsx'
    annual_data.to_excel(annual_output, index=False)
    print(f"✓ Đã lưu file: {annual_output}")

    # ========================================
    # 7. THỐNG KÊ KẾT QUẢ
    # ========================================
    print("\n" + "=" * 80)
    print("THỐNG KÊ DỮ LIỆU")
    print("=" * 80)

    print(f"\nTổng số dòng: {len(merged_df):,}")
    print(f"Số công ty: {merged_df['firm'].nunique()}")
    print(f"Khoảng thời gian: {merged_df['date'].min()} đến {merged_df['date'].max()}")

    print("\nThống kê missing values:")
    missing_cols = ['EPS', 'BVPS', 'BM', 'market_cap', 'log_market_cap', 'liquidity']
    missing_stats = pd.DataFrame({
        'Tổng': len(merged_df),
        'Có giá trị': merged_df[missing_cols].notna().sum(),
        'Missing': merged_df[missing_cols].isna().sum(),
        '% Missing': (merged_df[missing_cols].isna().sum() / len(merged_df) * 100).round(2)
    })
    print(missing_stats)

    print("\nThống kê theo năm:")
    year_stats = merged_df.groupby('year').agg({
        'firm': 'nunique',
        'date': 'count',
        'EPS': lambda x: x.notna().sum(),
        'BM': lambda x: x.notna().sum(),
        'log_market_cap': lambda x: x.notna().sum()
    }).rename(columns={
        'firm': 'Số công ty',
        'date': 'Số quan sát',
        'EPS': 'Có EPS',
        'BM': 'Có B/M',
        'log_market_cap': 'Có Log Market Cap'
    })
    print(year_stats)

    print("\n" + "=" * 80)
    print("HOÀN THÀNH!")
    print("=" * 80)

    return merged_df


def input_shares_outstanding(annual_data, shares_file):
    """Nhập shares_outstanding mới"""
    print("\n" + "=" * 80)
    print("NHẬP SỐ CỔ PHIẾU LƯU HÀNH")
    print("=" * 80)

    # Lấy danh sách công ty unique
    firms = sorted(annual_data['firm'].unique())
    print(f"\nCó {len(firms)} công ty cần nhập dữ liệu")
    print("\nHướng dẫn:")
    print("- Nhập số cổ phiếu lưu hành (VD: 100000000 hoặc 1e8)")
    print("- Số này sẽ được dùng cho CẢ năm 2023 và 2024")
    print("- Nhập 'skip' để bỏ qua công ty này")
    print("- Nhập 'quit' để dừng và lưu dữ liệu hiện tại\n")

    # Dictionary lưu shares_outstanding
    shares_dict = {}

    for i, firm in enumerate(firms, 1):
        print(f"\n[{i}/{len(firms)}] Công ty: {firm}")
        print("-" * 40)

        # Nhập shares outstanding (áp dụng cho cả 2023 và 2024)
        while True:
            try:
                shares_input = input(f"  Nhập shares outstanding (dùng chung cho 2023-2024): ").strip()

                if shares_input.lower() == 'quit':
                    print("\n⚠ Dừng nhập dữ liệu. Sẽ lưu những gì đã nhập.")
                    break

                if shares_input.lower() == 'skip':
                    print(f"  → Bỏ qua {firm}")
                    break

                shares = float(shares_input)
                if shares <= 0:
                    print("  ✗ Số cổ phiếu phải > 0. Vui lòng nhập lại.")
                    continue

                # Lưu cho cả 2023 và 2024
                shares_dict[(firm, 2023)] = shares
                shares_dict[(firm, 2024)] = shares
                print(f"  ✓ Đã lưu cho 2023-2024: {shares:,.0f} cổ phiếu")
                break

            except ValueError:
                print("  ✗ Giá trị không hợp lệ. Vui lòng nhập số.")
                continue

        # Nếu quit, thoát vòng lặp
        if shares_input.lower() == 'quit':
            break

    # Thêm shares_outstanding vào annual_data
    annual_data['shares_outstanding'] = annual_data.apply(
        lambda row: shares_dict.get((row['firm'], row['year']), np.nan),
        axis=1
    )

    # *** QUAN TRỌNG: LƯU NGAY VÀO FILE ***
    save_shares_data(annual_data, shares_file)

    # Thống kê
    total_filled = annual_data['shares_outstanding'].notna().sum()
    print(f"\n✓ Đã nhập {total_filled}/{len(annual_data)} giá trị shares_outstanding")

    return annual_data


def update_shares_outstanding(annual_data, existing_shares_df, shares_file):
    """Cập nhật shares_outstanding cho từng công ty"""
    print("\n" + "=" * 80)
    print("CẬP NHẬT SHARES_OUTSTANDING")
    print("=" * 80)

    # Merge dữ liệu hiện tại
    annual_data = annual_data.merge(
        existing_shares_df[['firm', 'year', 'shares_outstanding']],
        on=['firm', 'year'],
        how='left'
    )

    firms = sorted(annual_data['firm'].unique())

    print("\nNhập tên công ty cần cập nhật (hoặc 'done' để hoàn tất):")

    while True:
        firm_input = input("\nCông ty: ").strip().upper()

        if firm_input.lower() == 'done':
            break

        if firm_input not in firms:
            print(f"  ✗ Không tìm thấy công ty '{firm_input}'")
            print(f"  Danh sách: {', '.join(firms)}")
            continue

        # Hiển thị giá trị hiện tại
        current_value = annual_data[annual_data['firm'] == firm_input]['shares_outstanding'].iloc[0]
        if pd.notna(current_value):
            print(f"  Giá trị hiện tại: {current_value:,.0f}")
        else:
            print(f"  Giá trị hiện tại: Chưa có")

        # Nhập giá trị mới
        while True:
            try:
                new_value = input(f"  Nhập giá trị mới (hoặc 'skip'): ").strip()

                if new_value.lower() == 'skip':
                    break

                shares = float(new_value)
                if shares <= 0:
                    print("  ✗ Số cổ phiếu phải > 0")
                    continue

                # Cập nhật cho cả 2 năm
                annual_data.loc[annual_data['firm'] == firm_input, 'shares_outstanding'] = shares
                print(f"  ✓ Đã cập nhật: {shares:,.0f}")

                # Lưu ngay
                save_shares_data(annual_data, shares_file)
                break

            except ValueError:
                print("  ✗ Giá trị không hợp lệ")

    return annual_data


def save_shares_data(annual_data, shares_file):
    """Lưu shares_outstanding vào file riêng"""
    shares_only = annual_data[['firm', 'year', 'shares_outstanding']].copy()
    shares_only = shares_only[shares_only['shares_outstanding'].notna()]

    shares_only.to_csv(shares_file, index=False, encoding='utf-8-sig')
    print(f"\n💾 Đã lưu {len(shares_only)} dòng vào {shares_file}")


# ========================================
# CHẠY SCRIPT
# ========================================
if __name__ == "__main__":
    print("\n")
    print("╔" + "═" * 78 + "╗")
    print("║" + " " * 20 + "MERGE FINANCIAL DATA SCRIPT" + " " * 31 + "║")
    print("╚" + "═" * 78 + "╝")
    print("\n")

    try:
        df = merge_financial_data()
        print("\n✓ Script chạy thành công!")

    except FileNotFoundError as e:
        print(f"\n✗ Lỗi: Không tìm thấy file - {e}")
        print("\nĐảm bảo các file sau tồn tại trong thư mục:")
        print("  - panel_data.csv")
        print("  - Financial_Indicators_2023_2024.xlsx")

    except KeyboardInterrupt:
        print("\n\n⚠ Đã hủy bởi người dùng.")

    except Exception as e:
        print(f"\n✗ Lỗi không xác định: {e}")
        import traceback

        traceback.print_exc()