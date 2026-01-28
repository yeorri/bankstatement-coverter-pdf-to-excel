import easyocr
from pdf2image import convert_from_path
import pandas as pd
import re
import os
import sys

import numpy as np

class BankStatementConverter:
    def __init__(self, pdf_path, headers_config, status_callback=None, poppler_path=None):
        """
        pdf_path: str
        headers_config: dict, e.g., {'거래일자': 's', '거래금액': 'i'}
        """
        self.pdf_path = pdf_path
        self.headers_config = headers_config
        self.status_callback = status_callback
        self.poppler_path = poppler_path
        
        # Determine base directory
        if getattr(sys, 'frozen', False):
            base_dir = sys._MEIPASS
            # For EasyOCR models, we want a persistent path, not temp MEIPASS if possible
            # Or we ship them in MEIPASS/model?
            # EasyOCR default is ~/.EasyOCR.
            # Use 'model' dir next to executable for portability
            exe_dir = os.path.dirname(sys.executable)
            self.model_dir = os.path.join(exe_dir, 'model')
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
            self.model_dir = os.path.join(base_dir, 'model')

        if not os.path.exists(self.model_dir):
            os.makedirs(self.model_dir)

        self.base_dir = base_dir

        self.log(f"Deep Learning 엔진 초기화 중... (최초 실행 시 시간이 걸릴 수 있습니다)")
        # Initialize EasyOCR
        # gpu=False for compatibility on standard laptops
        self.reader = easyocr.Reader(['ko', 'en'], gpu=False, model_storage_directory=self.model_dir)

    def log(self, message):
        if self.status_callback:
            self.status_callback(message)
        else:
            print(message)

    def process(self):
        try:
            self.log("PDF 로딩 중...")
            # Detect Poppler path
            img_poppler_path = self.poppler_path
            if not img_poppler_path:
                possible_paths = [
                    os.path.join(self.base_dir, 'poppler', 'Library', 'bin'),
                    os.path.join(self.base_dir, 'poppler', 'bin'),
                    os.path.join(self.base_dir, 'poppler')
                ]
                for p in possible_paths:
                    if os.path.exists(os.path.join(p, 'pdftoppm.exe')):
                        img_poppler_path = p
                        break
            
            if not img_poppler_path:
                 exe_dir = os.path.dirname(sys.executable)
                 possible_fallback = [
                    os.path.join(exe_dir, 'poppler', 'Library', 'bin'),
                    os.path.join(exe_dir, 'poppler', 'bin')
                 ]
                 for p in possible_fallback:
                    if os.path.exists(os.path.join(p, 'pdftoppm.exe')):
                        img_poppler_path = p
                        break

            images = convert_from_path(self.pdf_path, dpi=300, poppler_path=img_poppler_path)
            self.log(f"총 {len(images)} 페이지 변환 시작")
            
            all_data = {h: [] for h in self.headers_config.keys()}
            
            for i, img in enumerate(images):
                self.log(f"[{i+1}/{len(images)}] 페이지 분석 중...")
                page_data = self.process_page(img, page_num=i+1)
                
                # Append data
                # Determine max rows found on this page
                max_rows = 0
                for v in page_data.values():
                    if len(v) > max_rows: max_rows = len(v)
                
                for k in all_data.keys():
                    col_rows = page_data.get(k, [])
                    # Pad
                    while len(col_rows) < max_rows:
                        col_rows.append("")
                    all_data[k].extend(col_rows)

            df = pd.DataFrame(all_data)
            return df

        except Exception as e:
            self.log(f"오류: {str(e)}")
            raise e

    def process_page(self, pil_image, page_num=1):
        # Convert PIL to bytes or numpy for EasyOCR
        img_np = np.array(pil_image)
        
        self.log(f"  텍스트 인식 중... (시간이 소요될 수 있습니다)")
        # EasyOCR returns list of (bbox, text, prob)
        result = self.reader.readtext(img_np)
        
        # 1. Organize text into lines
        # Center Y coordinate
        rows = {}
        for (bbox, text, prob) in result:
            (tl, tr, br, bl) = bbox
            y_center = (tl[1] + br[1]) / 2
            
            # Cluster y
            found_row = False
            for y in rows.keys():
                if abs(y - y_center) < 15: # 15px tolerance
                     rows[y].append({'bbox': bbox, 'text': text, 'center_x': (tl[0]+tr[0])/2, 'center_y': y_center})
                     found_row = True
                     break
            if not found_row:
                 rows[y_center] = [{'bbox': bbox, 'text': text, 'center_x': (tl[0]+tr[0])/2, 'center_y': y_center}]

        sorted_y = sorted(rows.keys())
        
        # Debug: Log first 20 rows to see what's being read
        self.log(f"  [디버그] 상단 텍스트 구조 확인:")
        for i, y in enumerate(sorted_y[:20]):
            row_txt = " ".join([item['text'] for item in rows[y]])
            self.log(f"    [Y={int(y)}] {row_txt}")

        # 2. Find Header Row
        header_row_y = None
        header_map = {} # header_name -> x_center
        
        target_headers = list(self.headers_config.keys())
        # Keywords to identify header row (parts of the user headers)
        header_keywords = set()
        for h in target_headers:
             header_keywords.add(h.replace(" ", ""))
             if "일자" in h: header_keywords.add("일자")
             if "성명" in h: header_keywords.add("성명")
             if "금액" in h: header_keywords.add("금액")
             if "잔액" in h: header_keywords.add("잔액")

        best_row_score = 0
        
        for y in sorted_y:
            row_items = rows[y]
            row_text = "".join([item['text'] for item in row_items]).replace(" ", "")
            
            # Score this row
            score = 0
            
            # Check for specific header presence
            for h in target_headers:
                clean_h = h.replace(" ", "")
                if clean_h in row_text: score += 3
            
            # Bonus for keywords
            for kw in header_keywords:
                if kw in row_text: score += 1
            
            if score > best_row_score:
                best_row_score = score
                header_row_y = y
        
        if header_row_y is None:
            self.log("  경고: 헤더를 찾지 못했습니다. (최고 점수 낮은 줄 사용 시도)")
            return {}

        self.log(f"  헤더 줄 확정 (Y={int(header_row_y)}) - 컬럼 매핑 시작")
        
        # 3. Robust Column Mapping (Anchor & Interpolate)
        row_items = sorted(rows[header_row_y], key=lambda x: x['center_x'])
        user_headers = list(self.headers_config.keys())
        
        header_slots = [{'name': h, 'items': [], 'center': None} for h in user_headers]
        matched_item_indices = set()
        
        # Pass 1: Anchors
        for h_idx, h_data in enumerate(header_slots):
             h_name = h_data['name'].replace(" ", "")
             for item_idx, item in enumerate(row_items):
                 if item_idx in matched_item_indices: continue
                 txt = item['text'].replace(" ", "")
                 if h_name == txt or h_name in txt or (txt in h_name and len(txt)>=2):
                     h_data['items'].append(item)
                     matched_item_indices.add(item_idx)
        
        # Pass 2: Fill Gaps
        for h_idx in range(len(header_slots)):
             if header_slots[h_idx]['items']: continue
             left_bound = 0
             right_bound = pil_image.width
             for i in range(h_idx-1, -1, -1):
                 if header_slots[i]['items']: 
                     left_bound = header_slots[i]['items'][-1]['center_x']
                     break
             for i in range(h_idx+1, len(header_slots)):
                 if header_slots[i]['items']:
                     right_bound = header_slots[i]['items'][0]['center_x']
                     break
             candidates = []
             for item_idx, item in enumerate(row_items):
                 if item_idx in matched_item_indices: continue
                 if left_bound < item['center_x'] < right_bound:
                     candidates.append(item)
             if candidates:
                 header_slots[h_idx]['items'] = candidates
                 self.log(f"    [매핑복구] '{header_slots[h_idx]['name']}': {[c['text'] for c in candidates]}")
        
        # Pass 3 & 4: Centers & Interpolation
        for i, slot in enumerate(header_slots):
            if slot['items']:
                min_l = min([it['bbox'][0][0] for it in slot['items']])
                max_r = max([it['bbox'][1][0] for it in slot['items']])
                slot['center'] = (min_l + max_r) / 2
                slot['left_edge'] = min_l
                slot['right_edge'] = max_r
            else:
                slot['center'] = None

        for i in range(len(header_slots)):
            if header_slots[i]['center'] is None:
                prev_edge = 0
                for j in range(i-1, -1, -1):
                    if header_slots[j]['center'] is not None:
                        prev_edge = header_slots[j]['right_edge']
                        break
                next_edge = pil_image.width
                for j in range(i+1, len(header_slots)):
                    if header_slots[j]['center'] is not None:
                        next_edge = header_slots[j]['left_edge']
                        break
                header_slots[i]['center'] = (prev_edge + next_edge) / 2
                header_slots[i]['left_edge'] = prev_edge
                header_slots[i]['right_edge'] = next_edge
        
        columns = []
        for i in range(len(header_slots)):
             curr = header_slots[i]
             min_x = 0 if i==0 else (header_slots[i-1].get('right_edge',0) + curr.get('left_edge',0))/2
             max_x = pil_image.width if i==len(header_slots)-1 else (curr.get('right_edge',0) + header_slots[i+1].get('left_edge',0))/2
             columns.append({'name': curr['name'], 'min_x': min_x, 'max_x': max_x})
             self.log(f"    [컬럼경계] '{curr['name']}': {int(min_x)} ~ {int(max_x)}")
            
        # 4. Extract Data Rows
        extracted_data = {h: [] for h in self.headers_config.keys()}
        page_pattern = re.compile(r'^\d+\s*/\s*\d+$')
        
        for y in sorted_y:
            if y <= header_row_y + 10: # Skip header and above
                continue
            
            row_items = rows[y]
            row_text_full = " ".join([item['text'] for item in row_items])
            
            # 1. Check Page Number
            if page_pattern.fullmatch(row_text_full.strip()):
                self.log(f"  [무시됨] 페이지 번호 구조 감지: {row_text_full}")
                continue

            # 2. Geometric Table Validation
            is_valid_row = True
            spanning_threshold = 2 
            for item in row_items:
                i_left, i_right = item['bbox'][0][0], item['bbox'][1][0]
                crossed_boundaries = 0
                for col in columns[:-1]:
                    if i_left < col['max_x'] and i_right > col['max_x']: crossed_boundaries += 1
                if crossed_boundaries >= spanning_threshold:
                     self.log(f"  [무시됨] 표 구조 위반({crossed_boundaries}개 경계 침범): {item['text'][:30]}...")
                     is_valid_row = False
                     break
            
            if not is_valid_row: continue
                
            row_values = {h: [] for h in self.headers_config.keys()}
            for item in row_items:
                cx = item['center_x']
                for col in columns:
                    if col['min_x'] <= cx < col['max_x']:
                        row_values[col['name']].append(item['text'])
                        break
            
            if not any(row_values.values()): continue
                
            for h in extracted_data.keys():
                val = " ".join(row_values.get(h, []))
                clean_val = self.clean_value(val, self.headers_config.get(h, 's'))
                extracted_data[h].append(clean_val)
                
        return extracted_data

    def clean_value(self, text, dtype):
        # Universal cleanup
        text = text.replace('|', '').replace('_', '').replace('!', '')
        
        if dtype == 'i':
            text = text.replace(' ', '')
            text = text.replace('.', ',')
            # Extract numbers
            text = re.sub(r'[^\d,-]', '', text)
            return text
            
        elif dtype == 's':
            text = re.sub(r'\s+', ' ', text).strip()
            return text
            
        return text
