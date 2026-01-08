from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time
import csv
from datetime import datetime

# Khởi tạo Chrome options
options = webdriver.ChromeOptions()
# options.add_argument("--headless")  # Bỏ comment nếu muốn chạy ngầm
options.add_argument("--no-sandbox")
options.add_argument("--window-size=1920,1080")
options.add_argument("--disable-dev-shm-usage")

# Khởi tạo driver
driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)


def set_date_by_typing(input_id, day, month, year):
    """Nhập ngày trực tiếp vào input"""
    try:
        date_string = f"{day:02d}/{month:02d}/{year}"
        print(f"  → Nhập: {date_string}")

        date_input = driver.find_element(By.XPATH,
                                         f"//div[@id='{input_id}']//input[@type='text']")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", date_input)
        time.sleep(0.5)

        date_input.click()
        time.sleep(0.3)
        date_input.clear()
        time.sleep(0.3)
        date_input.send_keys(date_string)
        time.sleep(0.5)
        date_input.send_keys(Keys.ENTER)
        time.sleep(0.5)

        print(f"  ✓ Đã nhập: {date_string}")
        return True

    except Exception as e:
        print(f"  ✗ Lỗi nhập ngày: {e}")
        return False


def scrape_stock_news(stock_code, from_day, from_month, from_year, to_day, to_month, to_year):
    """Crawl tin tức cho 1 mã cổ phiếu"""
    all_news = []

    try:
        # Mở trang của mã cổ phiếu
        link= f"https://finance.vietstock.vn/{stock_code}/tin-moi-nhat.htm"
        print(f"\n{'=' * 60}")
        print(f"Đang crawl mã: {stock_code}")
        print(f"URL: {link}")
        print(f"{'=' * 60}")

        driver.get(link)

        # Đợi trang load
        wait = WebDriverWait(driver, 10)
        wait.until(EC.presence_of_element_located((By.ID, "latest-news")))
        time.sleep(2)

        # Chọn ngày
        print("\n=== CHỌN KHOẢNG THỜI GIAN ===")
        set_date_by_typing("txtFromDate", from_day, from_month, from_year)
        set_date_by_typing("txtToDate", to_day, to_month, to_year)

        # Click nút tìm kiếm
        print("\n=== TÌM KIẾM ===")
        try:
            search_button = driver.find_element(By.CSS_SELECTOR, "#btn-news-filter")
            search_button.click()
            print("  ✓ Đã click nút tìm kiếm")
            time.sleep(3)
        except:
            print("  ⚠ Không tìm thấy nút tìm kiếm")

        # Hàm scrape tin tức từ trang hiện tại
        def scrape_current_page():
            all_tables = driver.find_elements(By.ID, "latest-news")

            if not all_tables:
                print("  Không tìm thấy bảng tin tức")
                return

            tin_moi_nhat_table = all_tables[0]
            rows = tin_moi_nhat_table.find_elements(By.CSS_SELECTOR, "tbody tr")
            print(f"  Tìm thấy {len(rows)} tin")

            for i, row in enumerate(rows, 1):
                try:
                    date_text = row.find_element(By.CSS_SELECTOR, "td.col-date").text.strip()
                    link = row.find_element(By.CSS_SELECTOR, "a.text-link.news-link")
                    href = link.get_attribute("href")
                    text = link.text.strip()

                    news_item = {
                        'stock_code': stock_code,
                        'date': date_text,
                        'title': text,
                        'url': href
                    }
                    all_news.append(news_item)

                    print(f"  {i:2d}. [{date_text}] {text[:50]}...")

                except Exception as e:
                    continue

        # Scrape trang đầu tiên
        print("\n=== DANH SÁCH TIN TỨC ===")
        scrape_current_page()

        # Vòng while để click Next và scrape các trang tiếp theo
        while True:
            print("\n=== CHUYỂN TRANG ===")
            try:
                next_button = driver.find_element(By.CSS_SELECTOR, "#new-page-next\ > a")
                driver.execute_script("arguments[0].click();", next_button)
                print("  ✓ Đã click nút Next")
                time.sleep(3)

                # Scrape trang mới
                print("\n=== TIN TỨC TRANG TIẾP THEO ===")
                scrape_current_page()

            except:
                print("  Không tìm thấy nút Next hoặc đã hết trang")
                break

    except Exception as e:
        print(f"\n✗ Lỗi khi crawl {stock_code}: {e}")

    return all_news


def save_to_csv(all_data, filename):
    """Lưu dữ liệu vào file CSV"""
    if not all_data:
        print("\n⚠ Không có dữ liệu để lưu")
        return

    try:
        with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=['stock_code', 'date', 'title', 'url'])
            writer.writeheader()
            writer.writerows(all_data)

        print(f"\n✓ Đã lưu {len(all_data)} tin tức vào file: {filename}")

    except Exception as e:
        print(f"\n✗ Lỗi khi lưu file: {e}")


# ==================== MAIN ====================
try:
    # Danh sách mã cổ phiếu cần crawl
    stock_codes = ["FPT", "VNM", "TCB", "GAS", "VIB","VRE","SSI","VHM","SHB","MSN","TPB","STB","SAB","BID","LPB","SSB","VJC","PLX"]

    # Khoảng thời gian
    from_date = (1, 1, 2023)  # (ngày, tháng, năm)
    to_date = (30, 6, 2024)

    # Lưu tất cả tin tức
    all_news_data = []

    # Crawl từng mã
    for stock_code in stock_codes:
        news = scrape_stock_news(
            stock_code,
            from_date[0], from_date[1], from_date[2],
            to_date[0], to_date[1], to_date[2]
        )
        all_news_data.extend(news)

        print(f"\n→ Đã crawl {len(news)} tin từ {stock_code}")
        time.sleep(2)  # Nghỉ giữa các mã để tránh spam

    # Lưu vào CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"stock_news_vietstock.csv"
    save_to_csv(all_news_data, filename)

    print(f"\n{'=' * 60}")
    print(f"HOÀN THÀNH!")
    print(f"Tổng số tin: {len(all_news_data)}")
    print(f"File: {filename}")
    print(f"{'=' * 60}")

except Exception as e:
    print(f"\n✗ Lỗi chung: {e}")
    import traceback

    traceback.print_exc()

finally:
    driver.quit()
