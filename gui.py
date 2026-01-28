import tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox
import threading
import os
from converter import BankStatementConverter

class App:
    def __init__(self, root):
        self.root = root
        self.root.title("Bank Statement to Excel Converter")
        self.root.geometry("600x500")
        
        # File Selection
        self.file_frame = tk.Frame(root)
        self.file_frame.pack(pady=10, fill='x', padx=10)
        
        self.btn_browse = tk.Button(self.file_frame, text="PDF 파일 선택", command=self.browse_file)
        self.btn_browse.pack(side='left')
        
        self.lbl_file = tk.Label(self.file_frame, text="선택된 파일 없음", fg="gray")
        self.lbl_file.pack(side='left', padx=10)
        
        self.pdf_path = None

        # Header Config
        self.config_frame = tk.LabelFrame(root, text="헤더 설정 (형식: 이름:타입)", padx=10, pady=10)
        self.config_frame.pack(pady=10, fill='x', padx=10)
        
        self.lbl_help = tk.Label(self.config_frame, text="예시: 거래일자:s, 거래금액:i\n(s=문자열, i=정수/숫자, 쉼표로 구분)", justify='left')
        self.lbl_help.pack(anchor='w')
        
        self.txt_config = tk.Entry(self.config_frame)
        self.txt_config.pack(fill='x', pady=5)
        self.txt_config.insert(0, "거래일자:s, 거래금액:i, 적요:s, 입금액:i, 출금액:i") # Default example
        
        # Action
        self.btn_convert = tk.Button(root, text="변환 시작", command=self.start_conversion, bg="#dddddd", height=2)
        self.btn_convert.pack(pady=10, fill='x', padx=50)
        
        # Log
        self.log_area = scrolledtext.ScrolledText(root, height=10, state='disabled')
        self.log_area.pack(pady=10, fill='both', expand=True, padx=10)
        
        self.log("프로그램이 준비되었습니다.")

    def log(self, msg):
        self.log_area.config(state='normal')
        self.log_area.insert('end', msg + "\n")
        self.log_area.see('end')
        self.log_area.config(state='disabled')

    def browse_file(self):
        filename = filedialog.askopenfilename(filetypes=[("PDF Files", "*.pdf")])
        if filename:
            self.pdf_path = filename
            self.lbl_file.config(text=filename, fg="black")
            self.log(f"파일 선택됨: {os.path.basename(filename)}")

    def start_conversion(self):
        if not self.pdf_path:
            messagebox.showerror("오류", "PDF 파일을 선택해주세요.")
            return
            
        config_str = self.txt_config.get()
        if not config_str:
            messagebox.showerror("오류", "헤더 설정을 입력해주세요.")
            return
            
        # Parse config
        try:
            headers = {}
            parts = config_str.split(',')
            for p in parts:
                if ':' in p:
                    key, val = p.split(':')
                    headers[key.strip()] = val.strip().lower()
                else:
                    # Default to string if no type
                    headers[p.strip()] = 's'
        except Exception as e:
            messagebox.showerror("오류", f"헤더 설정 파싱 중 오류: {e}")
            return

        self.btn_convert.config(state='disabled')
        self.log("변환 작업을 시작합니다...")
        
        # Thread processing
        t = threading.Thread(target=self.run_process, args=(headers,))
        t.start()

    def run_process(self, headers):
        try:
            # Pass only required args
            converter = BankStatementConverter(self.pdf_path, headers, status_callback=self.log_callback)
            df = converter.process()
            
            output_path = self.pdf_path.replace('.pdf', '.xlsx')
            if output_path == self.pdf_path:
                output_path += ".xlsx"
                
            df.to_excel(output_path, index=False)
            self.log_callback(f"완료! 파일 저장됨: {output_path}")
            messagebox.showinfo("완료", "변환이 완료되었습니다.")
            
        except Exception as e:
            self.log_callback(f"중단됨: {e}")
            messagebox.showerror("실패", f"변환 중 오류가 발생했습니다: {e}")
        finally:
            self.root.after(0, lambda: self.btn_convert.config(state='normal'))

    def log_callback(self, msg):
        self.root.after(0, lambda: self.log(msg))

if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
