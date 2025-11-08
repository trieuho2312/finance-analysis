import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import os
from datetime import datetime


class CafefTimeCrawler:
    """Crawler CafeF theo khoảng thời gian sử dụng API"""

    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'vi-VN,vi;q=0.9,en;q=0.7',
            'Referer': 'https://cafef.vn/'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self.base_url = "https://cafef.vn"

    def clean_text(self, text):
        """Làm sạch text"""
        if not text:
            return ""
        return " ".join(text.split()).strip()

    def parse_date_from_text(self, date_text):
        """Parse ngày từ format: '03/11/2025 10:19'"""
        try:
            date_text = self.clean_text(date_text)
            return datetime.strptime(date_text, "%d/%m/%Y %H:%M")
        except:
            return None

    def crawl_articles_by_time(self, stock_code, start_date, end_date, page_size=30, max_pages=100):
        """
        Crawl tin tức theo khoảng thời gian sử dụng API của CafeF
        """
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, "%Y-%m-%d")
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, "%Y-%m-%d")

        start_date = start_date.replace(hour=0, minute=0, second=0)
        end_date = end_date.replace(hour=23, minute=59, second=59)

        print("\n" + "=" * 70)
        print(f"Crawl tin tức {stock_code} từ API CafeF")
        print(f"Từ: {start_date.strftime('%d/%m/%Y')} → {end_date.strftime('%d/%m/%Y')}")
        print("=" * 70 + "\n")

        articles = []
        page = 1
        should_continue = True

        while should_continue and page <= max_pages:
            url = (f"https://cafef.vn/du-lieu/Ajax/Events_RelatedNews_New.aspx?"
                   f"symbol={stock_code}&floorID=0&configID=0&"
                   f"PageIndex={page}&PageSize={page_size}&Type=2")

            print(f"Trang {page}: {url}")

            try:
                response = self.session.get(url, timeout=15)
                response.encoding = "utf-8"

                if response.status_code != 200:
                    print(f"   HTTP {response.status_code}")
                    break

                soup = BeautifulSoup(response.text, "html.parser")
                article_items = soup.find_all(['li', 'div'], class_=lambda x: x and 'item' in str(x).lower())

                if not article_items:
                    article_items = soup.find_all('a', href=True)

                if not article_items:
                    print("   Không tìm thấy bài viết nào")
                    break

                page_article_count = 0
                page_in_range_count = 0
                found_article_before_start = False

                for item in article_items:
                    try:
                        if item.name == 'a':
                            link_elem = item
                            title = self.clean_text(item.get_text())
                        else:
                            link_elem = item.find('a', href=True)
                            if not link_elem:
                                continue
                            title = self.clean_text(link_elem.get_text())

                        if not title or len(title) < 10:
                            continue

                        link = link_elem.get('href', '')
                        if not link or link.lower().endswith('.pdf'):
                            continue

                        if not link.startswith('http'):
                            link = self.base_url + link if link.startswith('/') else self.base_url + '/' + link

                        parent = item.parent if item.name == 'a' else item
                        date_text = ""
                        date_elem = parent.find(['span', 'time', 'div'], class_=lambda x: x and any(
                            kw in str(x).lower() for kw in ['time', 'date', 'publish']))

                        if date_elem:
                            date_text = date_elem.get_text()
                        else:
                            import re
                            date_match = re.search(r'\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}', parent.get_text())
                            if date_match:
                                date_text = date_match.group()

                        if not date_text:
                            continue

                        article_date = self.parse_date_from_text(date_text)
                        if not article_date:
                            continue

                        page_article_count += 1

                        if article_date < start_date:
                            found_article_before_start = True
                            continue

                        if start_date <= article_date <= end_date:
                            page_in_range_count += 1
                            articles.append({
                                "date": article_date.strftime("%Y-%m-%d"),
                                "time": article_date.strftime("%H:%M"),
                                "title": title,
                                "link": link,
                                "stock_code": stock_code,
                                "page": page
                            })

                    except Exception as e:
                        print(f"   Lỗi xử lý bài viết: {e}")
                        continue

                print(f"   Tìm thấy {page_article_count} bài, {page_in_range_count} trong khoảng thời gian")

                if found_article_before_start:
                    print(f"   Đã gặp bài trước {start_date.strftime('%d/%m/%Y')} → Dừng crawl")
                    should_continue = False

                if page_article_count == 0:
                    print("   Trang trống → Dừng crawl")
                    should_continue = False

                page += 1
                time.sleep(1.5)

            except Exception as e:
                print(f"   Lỗi: {e}")
                break

        if articles:
            df = pd.DataFrame(articles)
            df = df.sort_values(["date", "time"], ascending=False).reset_index(drop=True)

            print("\n" + "=" * 70)
            print(f"Tổng cộng: {len(df)} bài viết cho {stock_code}")
            print(f"Từ {df['date'].min()} đến {df['date'].max()}")
            print("=" * 70 + "\n")

            return df
        else:
            print("\nKhông tìm thấy bài viết nào trong khoảng thời gian này\n")
            return pd.DataFrame()


# ==================== DEMO ====================
if __name__ == "__main__":
    crawler = CafefTimeCrawler()

    stock_codes = ["FPT", "VNM", "TCB", "GAS", "VIB"]
    all_articles = []

    for code in stock_codes:
        try:
            df = crawler.crawl_articles_by_time(
                stock_code=code,
                start_date="2023-01-01",
                end_date="2024-06-30",
                page_size=30,
                max_pages=100
            )
            if not df.empty:
                all_articles.append(df)
        except Exception as e:
            print(f"Lỗi khi crawl {code}: {e}")
        print("\n" + "-" * 80 + "\n")
        time.sleep(2)

    if all_articles:
        df_all = pd.concat(all_articles, ignore_index=True)
        os.makedirs("data", exist_ok=True)
        output_path = "data/metadata_by_time.csv"
        df_all.to_csv(output_path, index=False, encoding="utf-8-sig")

        print(f"\nĐã lưu file: {output_path}")
        print(f"Tổng số bài: {len(df_all)}")
        print(f"Khoảng thời gian: {df_all['date'].min()} → {df_all['date'].max()}")
        print("\nHoàn tất. Dùng file crawl content riêng để lấy nội dung chi tiết.")
    else:
        print("\nKhông có dữ liệu nào được crawl thành công.")
