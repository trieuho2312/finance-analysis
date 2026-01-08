import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed


class ContentCrawler:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
            'Connection': 'keep-alive',
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    @staticmethod
    def clean_text(text):
        return " ".join(text.split()).strip() if text else ""

    def is_pdf_only_page(self, soup):
        """Kiểm tra xem trang có phải chỉ chứa PDF không"""
        pdf_links = soup.find_all("a", href=lambda x: x and x.lower().endswith(".pdf"))
        body_text = soup.get_text().lower()

        attachment_indicators = ['tệp tin đính kèm', 'file đính kèm', 'tài liệu đính kèm']
        has_attachment_text = any(indicator in body_text for indicator in attachment_indicators)

        pdf_viewers = soup.find_all(['iframe', 'embed', 'object'],
                                    attrs={'src': lambda x: x and '.pdf' in x.lower()})

        if not pdf_links and not pdf_viewers:
            return False

        # Lấy nội dung thực
        content_text = ""
        for selector in ['.detail-content', '.article-body', '.contentdetail', '#mainContent']:
            container = soup.select_one(selector)
            if container:
                for tag in container.find_all(['script', 'style', 'iframe', 'embed', 'object', 'a']):
                    if tag.name == 'a' and tag.get('href', '').lower().endswith('.pdf'):
                        tag.decompose()
                    elif tag.name != 'a':
                        tag.decompose()
                content_text = self.clean_text(container.get_text())
                break

        text_length = len(content_text)
        pdf_count = len(pdf_links)

        return (has_attachment_text and pdf_count >= 1) or pdf_viewers or \
            (pdf_count >= 2 and text_length < 500) or \
            (pdf_count >= 1 and text_length < 200)

    def fetch_vneconomy_content(self, url):
        """Crawl VnEconomy - lấy toàn bộ nội dung"""
        try:
            headers = self.headers.copy()
            headers['Referer'] = 'https://vneconomy.vn/'

            response = self.session.get(url, headers=headers, timeout=30)
            response.encoding = "utf-8"
            if response.status_code != 200:
                return ""

            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup.find_all(['script', 'style', 'iframe', 'noscript']):
                tag.decompose()

            content_parts = []
            editor_div = soup.select_one('div.ct-edtior-web.news-type1, div.ct-editor-web-news-type1')

            if editor_div:
                # Lấy sapo
                sapo = editor_div.select_one('div.news-sapo')
                if sapo:
                    for p in sapo.find_all('p'):
                        text = self.clean_text(p.get_text())
                        if text and len(text) > 20:
                            content_parts.append(text)

                # Lấy tất cả <p> trong body
                for p in editor_div.find_all('p'):
                    if sapo and p in sapo.find_all('p'):
                        continue

                    parent_classes = ' '.join(p.parent.get('class', []))
                    if any(kw in parent_classes.lower() for kw in
                           ['caption', 'credit', 'box-related', 'related-news', 'author', 'tag']):
                        continue

                    text = self.clean_text(p.get_text())
                    if text and len(text) > 20:
                        content_parts.append(text)

                # Fallback: nếu vẫn ít nội dung
                if len(content_parts) < 3:
                    for child_div in editor_div.find_all('div', recursive=False):
                        if 'news-sapo' in child_div.get('class', []):
                            continue
                        for p in child_div.find_all('p'):
                            text = self.clean_text(p.get_text())
                            if text and len(text) > 20:
                                content_parts.append(text)

            # Fallback cuối cùng
            if not content_parts:
                sapo = soup.select_one('div.news-sapo[data-field="sapo"]')
                if sapo:
                    sapo_text = self.clean_text(sapo.get_text())
                    if sapo_text:
                        content_parts.append(sapo_text)

                body_div = soup.select_one('div[data-field="body"]')
                if body_div:
                    for p in body_div.find_all('p'):
                        text = self.clean_text(p.get_text())
                        if text and len(text) > 20:
                            content_parts.append(text)

            # Loại bỏ trùng lặp
            seen = set()
            unique_parts = [part for part in content_parts if part not in seen and not seen.add(part)]

            return " ".join(unique_parts)
        except Exception as e:
            print(f"   ERROR crawling VnEconomy: {str(e)}")
            return ""

    def fetch_vietstock_cafef_content(self, url):
        """Crawl VietStock và CafeF - PHIÊN BẢN ĐẦY ĐỦ"""
        try:
            # Xử lý Referer động
            if 'vietstock.vn' in url.lower():
                referer = 'https://vietstock.vn/'
            elif 'cafef.vn' in url.lower():
                referer = 'https://cafef.vn/'
            else:
                referer = 'https://google.com/'

            headers = self.headers.copy()
            headers['Referer'] = referer

            response = self.session.get(url, headers=headers, timeout=30)
            response.encoding = "utf-8"
            if response.status_code != 200:
                return ""

            soup = BeautifulSoup(response.text, "html.parser")

            # Kiểm tra PDF trước
            if self.is_pdf_only_page(soup):
                return ""

            # Loại bỏ các thẻ không cần thiết
            for tag in soup.find_all(['script', 'style', 'iframe', 'noscript']):
                tag.decompose()

            content_parts = []

            # Danh sách selectors đầy đủ
            content_selectors = [
                '#vst_detail',
                '[itemprop="articleBody"]',
                '.detail-content',
                '.article-body',
                '.contentdetail',
                '#mainContent',
                'article .content',
                '.sapo',
            ]

            for selector in content_selectors:
                # Xử lý đặc biệt cho VietStock
                if selector == '#vst_detail' or selector == '[itemprop="articleBody"]':
                    vst_paragraphs = soup.select(f'{selector} .pHead, {selector} .pSubTitle, {selector} .pBody')
                    for p in vst_paragraphs:
                        text = self.clean_text(p.get_text())
                        if text and len(text) > 20:
                            content_parts.append(text)
                    if content_parts:
                        break
                else:
                    container = soup.select_one(selector)
                    if container:
                        # Lấy sapo riêng trước
                        sapo = container.select_one('.sapo, .lead, .excerpt')
                        if sapo:
                            sapo_text = self.clean_text(sapo.get_text())
                            if sapo_text:
                                content_parts.append(sapo_text)

                        # Lấy các paragraph
                        for p in container.find_all('p'):
                            if any(keyword in p.get('class', []) for keyword in ['ad', 'sponsor', 'relate']):
                                continue
                            text = self.clean_text(p.get_text())
                            if text and len(text) > 20:
                                content_parts.append(text)

                        if content_parts:
                            break

            # Fallback: lấy từ body nếu không tìm thấy gì
            if not content_parts:
                main_content = soup.find('body')
                if main_content:
                    for unwanted in main_content.find_all(['header', 'footer', 'nav', 'aside']):
                        unwanted.decompose()

                    for p in main_content.find_all('p'):
                        parent_classes = ' '.join(p.parent.get('class', []))
                        if any(kw in parent_classes.lower() for kw in
                               ['ad', 'sidebar', 'widget', 'comment', 'related']):
                            continue
                        text = self.clean_text(p.get_text())
                        if text and len(text) > 20:
                            content_parts.append(text)

            return " ".join(content_parts)
        except Exception as e:
            print(f"   ERROR: {str(e)}")
            return ""

    def fetch_content(self, url, source='vietstock'):
        """Fetch content dựa vào source"""
        if 'vneconomy.vn' in url.lower():
            return self.fetch_vneconomy_content(url)
        return self.fetch_vietstock_cafef_content(url)

    def _crawl_one_article(self, idx, link, source):
        """Crawl một bài báo"""
        if link.lower().endswith(".pdf"):
            return idx, "", 0, "pdf"

        content = self.fetch_content(link, source)
        return (idx, content, len(content), "ok") if content else (idx, "", 0, "failed")

    def crawl_content_file(self, input_path, output_path, source='vietstock', max_workers=10):
        """Crawl nội dung từ file CSV"""
        if not os.path.exists(input_path):
            print(f"File không tồn tại: {input_path}")
            return None

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        df = pd.read_csv(input_path)

        # Chuẩn hóa cột
        if source == 'vneconomy':
            if 'url' in df.columns:
                df = df.rename(columns={'url': 'link'})
            if 'stock_code' not in df.columns:
                df['stock_code'] = 'MARKET'

        if "content" not in df.columns:
            df["content"] = ""
        if "content_length" not in df.columns:
            df["content_length"] = 0

        # Lọc các bài cần crawl
        missing_mask = df["content"].isna() | (df["content"].astype(str).str.strip() == "")
        df_to_crawl = df[missing_mask].copy()
        total = len(df_to_crawl)

        print(f"Cần crawl: {total} bài từ {source}")

        stats = {'success': 0, 'failed': 0, 'pdf_skipped': 0}

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(self._crawl_one_article, idx, row["link"], source): idx
                       for idx, row in df_to_crawl.iterrows()}

            for i, future in enumerate(as_completed(futures), 1):
                idx, content, clen, status = future.result()
                print(f"[{i}/{total}] {df.loc[idx, 'title'][:80]}")

                if status == "pdf":
                    stats['pdf_skipped'] += 1
                    print("   PDF – Skipped")
                elif status == "ok":
                    df.loc[idx, "content"] = content
                    df.loc[idx, "content_length"] = clen
                    stats['success'] += 1
                    print(f"   OK ({clen} chars)")
                else:
                    stats['failed'] += 1
                    print("   FAILED")

                time.sleep(0.2)

        # Lọc và lưu kết quả
        df_cleaned = df[
            df["content"].notna() &
            (df["content"].astype(str).str.strip() != "") &
            (df["content_length"] >= 200)
            ].copy()

        cols = ['stock_code', 'date', 'title', 'link', 'content', 'content_length']
        df_cleaned = df_cleaned[[c for c in cols if c in df_cleaned.columns]]
        df_cleaned.to_csv(output_path, index=False, encoding="utf-8-sig")

        print("=" * 40)
        print(f"Hoàn tất {source}!")
        print(f"Thành công: {stats['success']} | Thất bại: {stats['failed']} | PDF: {stats['pdf_skipped']}")
        print(f"Kết quả hợp lệ: {len(df_cleaned)}")
        print(f"File: {output_path}")
        print("=" * 40)

        return df_cleaned


def main():
    """Hàm main để chạy crawler"""
    crawler = ContentCrawler()

    files = [
        {"input": "stock_news_vietstock_final.csv",
         "output": "data/vietstock_with_content.csv", "source": "vietstock"},
        {"input": "data/metadata_by_time.csv",
         "output": "data/cafef_with_content.csv", "source": "cafef"},
        {"input": "data/vneconomy_metadata.csv",
         "output": "data/vneconomy_with_content.csv", "source": "vneconomy"},
    ]

    all_dfs = []
    for i, f in enumerate(files, 1):
        print(f"\n{'=' * 40}\nFILE {i}/{len(files)}: {f['input']}\n{'=' * 40}")
        df = crawler.crawl_content_file(f["input"], f["output"], f["source"], max_workers=10)
        if df is not None and not df.empty:
            all_dfs.append(df)
        if i < len(files):
            time.sleep(3)

    # Gộp tất cả
    if all_dfs:
        df_final = pd.concat(all_dfs, ignore_index=True).sort_values('date', ascending=False)
        final_output = "data/all_news_with_content.csv"
        df_final.to_csv(final_output, index=False, encoding="utf-8-sig")

        print(f"\n{'=' * 50}")
        print(f"✅ GỘP XONG! Tổng: {len(df_final)} bài")
        print(f"VietStock: {len(df_final[df_final['stock_code'] != 'MARKET'])}")
        print(f"VnEconomy: {len(df_final[df_final['stock_code'] == 'MARKET'])}")
        print(f"File: {final_output}")
        print(f"Thời gian: {df_final['date'].min()} → {df_final['date'].max()}")
        print(f"{'=' * 50}")

    print("\n✅ HOÀN TẤT!")


if __name__ == "__main__":
    main()