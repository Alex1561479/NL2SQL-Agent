import os
import time
from pathlib import Path
from typing import Literal

from ...state.report_state import ReportState
from ...save_config import  REPORT_SAVE_DIR

def pdf_exporter_node(state: ReportState) -> dict:
    # 1. 前置检查
    if state.report_error or not state.final_markdown:
        return {}

    import os
    import sys
    import time
    import markdown
    import textwrap  # 用于处理缩进
    from pathlib import Path

    # --- [关键配置] Windows GTK3 路径设置 ---
    # 针对你的 MSYS2 环境，必须显式加载 DLL
    gtk_path = r"D:\mysys64\mingw64\bin" 

    if os.path.exists(gtk_path):
        # 告诉 Python 允许从这个目录加载 DLL
        if hasattr(os, 'add_dll_directory'):
            os.add_dll_directory(gtk_path)

    try:
        from weasyprint import HTML
    except OSError as e:
        error_msg = f"WeasyPrint init failed (GTK3 missing?): {str(e)}"
        print(f"❌ {error_msg}")
        return {"report_error": error_msg}
    except ImportError:
        return {"report_error": "Module 'weasyprint' not installed."}

    print(f"\n[Exporter] Converting Markdown to PDF (via WeasyPrint)...")

    try:
        # 2. Markdown -> HTML
        # [关键优化] 使用 dedent 去除多余缩进，防止标题被解析为代码块
        clean_markdown = textwrap.dedent(state.final_markdown).strip()

        html_body = markdown.markdown(
            clean_markdown, 
            extensions=['tables', 'fenced_code']
        )
        
        # 3. 准备字体路径
        current_dir = Path.cwd()
        normal_font_filename = "msyh.ttf"
        bold_font_filename = "msyhbd.ttf"
        font_path = current_dir/"da_agents" / normal_font_filename
        font_bold_path = current_dir/"da_agents" / bold_font_filename
        
        # 检查字体是否存在，不存在则给出警告
        if not font_path.exists():
            print(f"⚠️ Warning: Font file '{normal_font_filename}' not found at {current_dir}.")
            print("   Chinese characters may not display correctly.")
            font_uri = "" 
        else:
            font_uri = font_path.as_uri() 

        if not font_bold_path.exists():
            print(f"⚠️ Warning: Font file '{bold_font_filename}' not found at {current_dir}.")
            print("   Bold Chinese characters may not display correctly.")
            font_bold_uri = ""
        else:
            font_bold_uri = font_bold_path.as_uri()

        # 4. 准备 CSS (WeasyPrint 风格)
        # 使用 @font-face 引入字体
        css_style = f"""
        /* 1. 定义常规体 */
        @font-face {{
            font-family: 'CustomFont';
            src: url('{font_uri}');
        }}
        /* 2. 定义粗体 */
        @font-face {{
            font-family: 'CustomFont';
            src: url('{font_bold_uri}');
            font-weight: bold;    /* 对应 h1, h2, strong */
            font-style: normal;
        }}
        @page {{
            size: A4;
            margin: 2cm;
            @top-right {{
                content: "Page " counter(page);
                font-size: 9pt;
                color: #888;
            }}
        }}

        body {{ 
            font-family: 'CustomFont', sans-serif; 
            line-height: 1.6; 
            font-size: 11pt;
        }}

        h1 {{ color: #2c3e50; border-bottom: 2px solid #2c3e50; padding-bottom: 10px; }}
        h2 {{ color: #16a085; margin-top: 20px; }}
        
        table {{ border-collapse: collapse; width: 100%; margin: 15px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #f2f2f2; }}
        
        pre {{ 
            background: #f8f8f8; 
            padding: 10px; 
            border-radius: 4px; 
            font-family: 'Courier New', monospace; 
            overflow-x: auto;
        }}
        """

        full_html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>{css_style}</style>
        </head>
        <body>
            {html_body}
        </body>
        </html>
        """

        # 5. 生成文件名
        filename = f"report_{int(time.time())}.pdf"
        target_pdf_path = str(Path(REPORT_SAVE_DIR) / filename)

        # 6. 写入 PDF
        # base_url 用于解析 HTML 中的相对路径（如图片）
        HTML(string=full_html, base_url=str(current_dir)).write_pdf(target_pdf_path)
        
        print(f"✅ [Exporter] PDF saved to: {target_pdf_path}")
        
        return {
            "pdf_path": target_pdf_path,
            "report_error": None
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        error_msg = f"PDF Export Failed: {str(e)}"
        print(f"❌ {error_msg}")
        return {"report_error": error_msg}