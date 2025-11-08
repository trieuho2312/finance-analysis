import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import os
from pathlib import Path


class CafefContentCrawler:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Referer': 'https://cafef.vn/'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    def clean_text(self, text):
        """Làm sạch text: xóa khoảng trắng thừa, newline thừa"""
        if not text:
            return ""
        text = " ".join(text.split())
        return text.strip()

    def is_pdf_only_page(self, soup, debug=False):
        """
        Kiểm tra xem trang có phải chỉ chứa link PDF không
        Returns: (is_pdf_only, reason)
        """
        # 1. Tìm tất cả link PDF
        pdf_links = soup.find_all("a", href=lambda x: x and x.lower().endswith(".pdf"))

        # 2. Tìm các indicator khác về PDF
        body_text = soup.get_text().lower()
        attachment_indicators = [
            'tệp tin đính kèm', 'file đính kèm', 'các tệp tin đính kèm',
            'tài liệu đính kèm', 'báo cáo đính kèm'
        ]
        has_attachment_text = any(indicator in body_text for indicator in attachment_indicators)

        # 3. Tìm PDF viewer/embed
        pdf_viewers = soup.find_all(['iframe', 'embed', 'object'],
                                    attrs={'src': lambda x: x and '.pdf' in x.lower()})
        pdf_viewer_divs = soup.find_all(['div'],
                                        class_=lambda x: x and any(
                                            term in str(x).lower() for term in ['pdf', 'viewer', 'document']))

        has_pdf_viewer = len(pdf_viewers) > 0 or len(pdf_viewer_divs) > 0

        if not pdf_links and not has_pdf_viewer:
            return False, None

        # 4. Đếm số lượng text thực sự trong content area
        content_selectors = ['.detail-content', '.article-body', '.contentdetail',
                             '#mainContent', 'article .content']

        content_text = ""
        for selector in content_selectors:
            container = soup.select_one(selector)
            if container:
                container_copy = container.__copy__()

                for tag in container_copy.find_all(['script', 'style', 'iframe', 'embed', 'object']):
                    tag.decompose()

                for pdf_link in container_copy.find_all("a", href=lambda x: x and x.lower().endswith(".pdf")):
                    pdf_link.decompose()

                for indicator in attachment_indicators:
                    text = container_copy.get_text()
                    text = text.replace(indicator, '')
                    text = text.replace(indicator.title(), '')

                content_text = self.clean_text(container_copy.get_text())
                break

        if not content_text:
            body = soup.find('body')
            if body:
                body_copy = body.__copy__()
                for tag in body_copy.find_all(['script', 'style', 'iframe', 'embed', 'object',
                                               'header', 'footer', 'nav', 'aside']):
                    tag.decompose()
                for pdf_link in body_copy.find_all("a", href=lambda x: x and x.lower().endswith(".pdf")):
                    pdf_link.decompose()
                content_text = self.clean_text(body_copy.get_text())

        text_length = len(content_text)
        pdf_count = len(pdf_links)

        # 5. Lấy text của các link PDF
        pdf_texts = [self.clean_text(a.get_text()).lower() for a in pdf_links]
        pdf_keywords = ['báo cáo', 'file', 'xem chi tiết', 'tập tin', 'tải xuống',
                        'download', 'pdf', 'tài liệu', 'đính kèm', '.pdf']

        has_pdf_keywords = any(
            any(keyword in pdf_text for keyword in pdf_keywords)
            for pdf_text in pdf_texts
        )

        # 6. Logic quyết định
        if has_attachment_text and pdf_count >= 1:
            reason = f"Có text 'tệp tin đính kèm' với {pdf_count} PDF links"
            if debug:
                print(f"   [DEBUG] {reason}")
                print(f"   [DEBUG] Text length: {text_length}")
            return True, reason

        if has_pdf_viewer:
            reason = f"Có PDF viewer/embed element"
            if debug:
                print(f"   [DEBUG] {reason}")
            return True, reason

        if pdf_count >= 2 and text_length < 500:
            reason = f"Có {pdf_count} PDF links và chỉ {text_length} chars text"
            if debug:
                print(f"   [DEBUG] {reason}")
            return True, reason

        if pdf_count >= 1 and text_length < 300 and has_pdf_keywords:
            reason = f"Có {pdf_count} PDF với keywords và chỉ {text_length} chars text"
            if debug:
                print(f"   [DEBUG] {reason}")
            return True, reason

        if pdf_count >= 1 and text_length < 200:
            reason = f"Text quá ngắn ({text_length} chars) với {pdf_count} PDF links"
            if debug:
                print(f"   [DEBUG] {reason}")
            return True, reason

        if debug:
            print(f"   [INFO] Not PDF-only: {pdf_count} PDFs, {text_length} chars, attachment_text={has_attachment_text}")

        return False, None

    def fetch_content(self, url, debug=False):
        """Lấy toàn bộ nội dung bài viết từ URL"""
        try:
            response = self.session.get(url, timeout=15)
            response.encoding = "utf-8"

            if response.status_code != 200:
                print(f"   [WARNING] HTTP {response.status_code}")
                return ""

            soup = BeautifulSoup(response.text, "html.parser")

            is_pdf_only, reason = self.is_pdf_only_page(soup, debug=debug)
            if is_pdf_only:
                if debug:
                    print(f"   [WARNING] Trang chỉ chứa file PDF: {reason}")
                return ""

            for tag in soup.find_all(['script', 'style', 'iframe', 'noscript']):
                tag.decompose()

            content_selectors = [
                '.detail-content',
                '.article-body',
                '.contentdetail',
                '#mainContent',
                'article .content',
                '.sapo',
            ]

            content_parts = []

            for selector in content_selectors:
                container = soup.select_one(selector)
                if container:
                    if debug:
                        print(f"   [SUCCESS] Found content with selector: {selector}")

                    sapo = container.select_one('.sapo, .lead, .excerpt')
                    if sapo:
                        content_parts.append(self.clean_text(sapo.get_text()))

                    paragraphs = container.find_all('p')
                    for p in paragraphs:
                        if any(keyword in p.get('class', []) for keyword in ['ad', 'sponsor', 'relate']):
                            continue
                        text = self.clean_text(p.get_text())
                        if text and len(text) > 20:
                            content_parts.append(text)

                    if content_parts:
                        break

            if not content_parts:
                if debug:
                    print("   [WARNING] No content container found, using fallback")
                main_content = soup.find('body')
                if main_content:
                    for unwanted in main_content.find_all(['header', 'footer', 'nav', 'aside']):
                        unwanted.decompose()

                    paragraphs = main_content.find_all('p')
                    for p in paragraphs:
                        parent_classes = ' '.join(p.parent.get('class', []))
                        if any(kw in parent_classes.lower() for kw in
                               ['ad', 'sidebar', 'widget', 'comment', 'related']):
                            continue
                        text = self.clean_text(p.get_text())
                        if text and len(text) > 20:
                            content_parts.append(text)

            final_content = " ".join(content_parts)

            if debug and not final_content:
                print(f"   [WARNING] No content extracted. HTML classes:")
                print(f"   {[tag.get('class') for tag in soup.find_all(class_=True)][:10]}")

            return final_content

        except requests.exceptions.RequestException as e:
            print(f"   [ERROR] Request error: {e}")
            return ""
        except Exception as e:
            print(f"   [ERROR] Unexpected error: {e}")
            return ""

    def crawl_content_file(self, input_path, output_path, debug=False):
        """Đọc file metadata và crawl nội dung chi tiết"""

        if not os.path.exists(input_path):
            print(f"[WARNING] File không tồn tại: {input_path}")
            return

        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        try:
            df = pd.read_csv(input_path)
        except Exception as e:
            print(f"[ERROR] Lỗi đọc file: {e}")
            return

        print(f"\n{'=' * 70}")
        print(f"Đã đọc {len(df)} bài từ {input_path}")
        print(f"{'=' * 70}\n")

        if "link" not in df.columns:
            print("[ERROR] File không có cột 'link'!")
            return

        if "content" not in df.columns:
            df["content"] = ""

        if "content_length" not in df.columns:
            df["content_length"] = 0

        missing_mask = (
                df["content"].isna() |
                (df["content"].astype(str).str.strip() == "") |
                (df["content"].astype(str).str.len() < 100)
        )
        df_to_crawl = df[missing_mask].copy()

        total_to_crawl = len(df_to_crawl)
        print(f"Cần crawl: {total_to_crawl} bài")
        print(f"Đã có nội dung: {len(df) - total_to_crawl} bài")

        if total_to_crawl == 0:
            print("\nTất cả bài đã có nội dung!")
            return

        success_count = 0
        failed_count = 0
        pdf_skipped = 0

        print(f"\n{'=' * 70}")
        print(f"Bắt đầu crawl...")
        print(f"{'=' * 70}\n")

        for count, (idx, row) in enumerate(df_to_crawl.iterrows(), 1):
            link = row["link"]
            title = row.get("title", "N/A")

            if link.lower().endswith(".pdf"):
                print(f"[{count}/{total_to_crawl}] {title}")
                print(f"   [WARNING] Link PDF trực tiếp, bỏ qua.")
                pdf_skipped += 1
                continue

            title_display = title[:55] + "..." if len(title) > 55 else title
            print(f"[{count}/{total_to_crawl}] {title_display}")
            print(f"   Link: {link}")

            content = self.fetch_content(link, debug=debug)

            if content:
                df.loc[idx, "content"] = content
                df.loc[idx, "content_length"] = len(content)
                success_count += 1
                print(f"   [SUCCESS] OK ({len(content)} chars)")
            else:
                failed_count += 1
                print(f"   [FAILED] Failed (PDF page or no content)")

            time.sleep(1.5)

        # Xóa các dòng không có content
        original_count = len(df)
        df_cleaned = df[
            df["content"].notna() &
            (df["content"].astype(str).str.strip() != "") &
            (df["content_length"] >= 100)
            ].copy()

        removed_count = original_count - len(df_cleaned)

        try:
            df_cleaned.to_csv(output_path, index=False, encoding="utf-8-sig")

            print(f"\n{'=' * 70}")
            print(f"HOÀN TẤT!")
            print(f"{'=' * 70}")
            print(f"Thành công: {success_count}/{total_to_crawl}")
            print(f"Thất bại: {failed_count}/{total_to_crawl}")
            print(f"PDF bỏ qua: {pdf_skipped}/{total_to_crawl}")
            print(f"Đã xóa: {removed_count} bài không có nội dung")
            print(f"Còn lại: {len(df_cleaned)}/{original_count} bài")
            print(f"File đầu ra: {output_path}")
            print(f"{'=' * 70}\n")

            if len(df_cleaned) > 0:
                print(f"Thống kê nội dung:")
                print(f"   Trung bình: {df_cleaned['content_length'].mean():.0f} chars")
                print(f"   Min: {df_cleaned['content_length'].min()} chars")
                print(f"   Max: {df_cleaned['content_length'].max()} chars")
                print(f"   Median: {df_cleaned['content_length'].median():.0f} chars\n")

        except Exception as e:
            print(f"\n[ERROR] Lỗi khi lưu file: {e}")


# ================== DEMO ==================
if __name__ == "__main__":
    crawler = CafefContentCrawler()

    # Cấu hình
    input_file = "data/metadata_by_time.csv"
    output_file = "data/full_data_with_content.csv"

    crawler.crawl_content_file(
        input_path=input_file,
        output_path=output_file,
        debug=False
    )