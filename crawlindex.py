from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import pandas as pd
import time

# Danh sách mã cổ phiếu
stock_codes = [
    'FPT', 'VNM', 'TCB', 'GAS', 'VIB', 'VRE', 'SSI', 'VHM',
    'SHB', 'MSN', 'TPB', 'STB', 'SAB', 'BID', 'LPB', 'SSB',
    'VJC', 'PLX'
]

# Danh sách các chỉ số cần crawl
INDICATORS = {
    'EPS 4 quý': ['EPS 4 quý', 'eps 4 quý', 'EPS 4 quy'],
    'BVPS cơ bản': ['BVPS cơ bản', 'bvps cơ bản', 'BVPS co ban'],
    'P/E cơ bản': ['P/E cơ bản', 'p/e cơ bản', 'P/E co ban'],
    'ROEA': ['ROEA', 'roea']
}


def get_financial_data(driver, stock_code):
    """
    Lấy dữ liệu các chỉ số tài chính cho một mã cổ phiếu
    """
    try:
        # Truy cập trang của mã cổ phiếu
        url = f"https://finance.vietstock.vn/{stock_code.lower()}-ctcp-fpt.htm?tab=BCTN"
        driver.get(url)

        # Đợi trang load
        time.sleep(3)

        # Tìm bảng chỉ số tài chính (table-2)
        table = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "table-2"))
        )

        # Lấy header (các năm) và tìm vị trí cột năm 2023 và 2024
        headers = table.find_elements(By.CSS_SELECTOR, "thead tr th")
        year_2023_index = None
        year_2024_index = None

        for i, header in enumerate(headers):
            header_text = header.text.strip()
            if 'Năm 2023' in header_text or '2023' in header_text:
                year_2023_index = i
                print(f"  → Tìm thấy cột Năm 2023 tại vị trí {i}")
            elif 'Năm 2024' in header_text or '2024' in header_text:
                year_2024_index = i
                print(f"  → Tìm thấy cột Năm 2024 tại vị trí {i}")

        if year_2023_index is None and year_2024_index is None:
            print(f"  ⚠ Không tìm thấy cột năm 2023 hoặc 2024")
            return None

        # Tìm các dòng chỉ số
        rows = table.find_elements(By.CSS_SELECTOR, "tbody tr")
        stock_data = {'Mã CK': stock_code}
        found_indicators = set()

        for row in rows:
            try:
                # Tìm cột đầu tiên (tên chỉ số)
                label_cell = row.find_element(By.CSS_SELECTOR, "td:first-child")
                label = label_cell.text.strip()

                # Kiểm tra xem có phải là chỉ số cần crawl không
                for indicator_name, indicator_variations in INDICATORS.items():
                    if any(variation in label for variation in indicator_variations):
                        print(f"  → Tìm thấy: {label}")
                        found_indicators.add(indicator_name)

                        # Lấy tất cả các cell trong row
                        cells = row.find_elements(By.TAG_NAME, "td")

                        # Lấy giá trị năm 2023
                        if year_2023_index is not None and year_2023_index < len(cells):
                            value_2023 = cells[year_2023_index].text.strip().replace(',', '')
                            if value_2023:
                                stock_data[f"{indicator_name}_2023"] = value_2023

                        # Lấy giá trị năm 2024
                        if year_2024_index is not None and year_2024_index < len(cells):
                            value_2024 = cells[year_2024_index].text.strip().replace(',', '')
                            if value_2024:
                                stock_data[f"{indicator_name}_2024"] = value_2024

                        break

            except Exception as e:
                continue

        # Kiểm tra xem đã tìm thấy tất cả các chỉ số chưa
        missing_indicators = set(INDICATORS.keys()) - found_indicators
        if missing_indicators:
            print(f"  ⚠ Không tìm thấy: {', '.join(missing_indicators)}")

        if len(stock_data) <= 1:  # Chỉ có mã CK
            print(f"  ✗ Không tìm thấy dữ liệu nào cho {stock_code}")
            return None

        print(f"  ✓ Đã crawl {len(stock_data) - 1} giá trị")
        return stock_data

    except TimeoutException:
        print(f"  ✗ Timeout khi load trang cho {stock_code}")
        return None
    except Exception as e:
        print(f"  ✗ Lỗi khi crawl {stock_code}: {str(e)}")
        return None


def main():
    """
    Hàm chính để crawl dữ liệu cho tất cả mã cổ phiếu
    """
    # Khởi tạo Chrome driver
    options = webdriver.ChromeOptions()
    options.add_argument('--start-maximized')
    options.add_argument('--disable-blink-features=AutomationControlled')

    # Uncomment dòng dưới nếu muốn chạy headless
    # options.add_argument('--headless')

    driver = webdriver.Chrome(options=options)

    # Danh sách lưu kết quả
    results = []

    try:
        for idx, stock_code in enumerate(stock_codes, 1):
            print(f"\n[{idx}/{len(stock_codes)}] Đang crawl {stock_code}...")
            data = get_financial_data(driver, stock_code)

            if data:
                results.append(data)
            else:
                print(f"  ✗ Không lấy được dữ liệu cho {stock_code}")

            # Delay giữa các request để tránh bị block
            time.sleep(2)

        # Tạo DataFrame và xuất ra Excel
        if results:
            df = pd.DataFrame(results)

            # Sắp xếp các cột: Mã CK đầu tiên, sau đó theo chỉ số và năm
            base_cols = ['Mã CK']
            other_cols = sorted([col for col in df.columns if col != 'Mã CK'])
            df = df[base_cols + other_cols]

            # Xuất ra Excel
            output_file = 'Financial_Indicators_2023_2024.xlsx'
            df.to_excel(output_file, index=False)
            print(f"\n{'=' * 80}")
            print(f"✓ Đã xuất dữ liệu ra file: {output_file}")
            print(f"✓ Tổng số mã crawl thành công: {len(results)}/{len(stock_codes)}")

            # In bảng kết quả
            print(f"\n{'=' * 80}")
            print("KẾT QUẢ CRAWL DỮ LIỆU TÀI CHÍNH")
            print("=" * 80)
            print(df.to_string(index=False))

        else:
            print("\n✗ Không có dữ liệu nào được crawl thành công!")

    finally:
        driver.quit()
        print("\n✓ Đã đóng trình duyệt")


if __name__ == "__main__":
    print("=" * 80)
    print("VIETSTOCK FINANCIAL INDICATORS CRAWLER")
    print("=" * 80)
    print(f"Số mã cổ phiếu: {len(stock_codes)}")
    print(f"Danh sách: {', '.join(stock_codes)}")
    print(f"Các chỉ số crawl: {', '.join(INDICATORS.keys())}")
    print("=" * 80)

    print("\nLưu ý: Đảm bảo đã cài đặt các thư viện:")
    print("pip install selenium pandas openpyxl webdriver-manager")
    print("\nBắt đầu crawl...\n")

    main()