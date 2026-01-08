import requests
import xml.etree.ElementTree as ET
from datetime import datetime
import csv
import pandas as pd


def fetch_sitemap(year):
    """Fetch sitemap XML for a specific year"""
    url = f"https://vneconomy.vn/sitemap/news-{year}-1.xml"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        print(f"Lỗi khi tải sitemap năm {year}: {e}")
        return None


def parse_sitemap(xml_text):
    """Parse XML sitemap and extract articles"""
    articles = []
    try:
        root = ET.fromstring(xml_text)
        # Handle XML namespace
        namespace = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

        for url in root.findall('ns:url', namespace):
            loc = url.find('ns:loc', namespace)
            lastmod = url.find('ns:lastmod', namespace)

            if loc is not None and lastmod is not None:
                url_text = loc.text
                date_text = lastmod.text.split('T')[0]  # Extract date only

                # Extract title from URL
                title_slug = url_text.rstrip('/').split('/')[-1]
                title = title_slug.replace('.htm', '').replace('-', ' ').title()

                articles.append({
                    'date': date_text,
                    'title': title,
                    'url': url_text
                })
    except ET.ParseError as e:
        print(f"Lỗi khi parse XML: {e}")

    return articles


def crawl_vneconomy(start_date, end_date):
    """Crawl VnEconomy articles between start_date and end_date"""
    print(f"Bắt đầu crawl từ {start_date} đến {end_date}...")

    # Convert string dates to datetime
    start = datetime.strptime(start_date, '%Y-%m-%d')
    end = datetime.strptime(end_date, '%Y-%m-%d')

    # Determine years to crawl
    years = range(start.year, end.year + 1)

    all_articles = []

    for year in years:
        print(f"Đang crawl sitemap năm {year}...")
        xml_text = fetch_sitemap(year)

        if xml_text:
            articles = parse_sitemap(xml_text)
            all_articles.extend(articles)
            print(f"  → Tìm thấy {len(articles)} bài viết từ năm {year}")

    # Filter by date range
    print("Đang lọc theo khoảng thời gian...")
    filtered_articles = []
    for article in all_articles:
        article_date = datetime.strptime(article['date'], '%Y-%m-%d')
        if start <= article_date <= end:
            filtered_articles.append(article)

    # Sort by date (newest first)
    filtered_articles.sort(key=lambda x: x['date'], reverse=True)

    print(f"Hoàn thành! Tìm thấy {len(filtered_articles)} bài viết trong khoảng thời gian.")
    return filtered_articles


def save_to_csv(articles, filename='vneconomy_articles.csv'):
    """Save articles to CSV file"""
    if not articles:
        print("Không có bài viết nào để lưu.")
        return

    with open(filename, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=['date', 'title', 'url'])
        writer.writeheader()
        writer.writerows(articles)

    print(f"Đã lưu {len(articles)} bài viết vào file: {filename}")


def save_to_excel(articles, filename='vneconomy_articles.xlsx'):
    """Save articles to Excel file"""
    if not articles:
        print("Không có bài viết nào để lưu.")
        return

    df = pd.DataFrame(articles)
    df.columns = ['Ngày', 'Tiêu đề', 'Link']
    df.to_excel(filename, index=False)
    print(f"Đã lưu {len(articles)} bài viết vào file: {filename}")


# Main execution
if __name__ == "__main__":
    # Cấu hình khoảng thời gian
    START_DATE = '2023-01-01'
    END_DATE = '2024-06-30'

    # Crawl articles
    articles = crawl_vneconomy(START_DATE, END_DATE)

    # Save to CSV
    save_to_csv(articles, f'vneconomy_{START_DATE}_to_{END_DATE}.csv')

    # Uncomment để lưu ra Excel (cần cài pandas: pip install pandas openpyxl)
    # save_to_excel(articles, f'vneconomy_{START_DATE}_to_{END_DATE}.xlsx')

    # In ra một vài bài viết đầu tiên
    print("\n=== Một số bài viết mẫu ===")
    for article in articles[:5]:
        print(f"\nNgày: {article['date']}")
        print(f"Tiêu đề: {article['title']}")
        print(f"Link: {article['url']}")