"""
创建默认MSOP模板文件
运行此脚本生成 templates/msop_template.docx
"""

import os
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml.ns import qn


def create_msop_template(output_path: str = "msop_template.docx"):
    """创建默认MSOP模板"""
    
    doc = Document()
    
    # 设置默认字体
    style = doc.styles['Normal']
    style.font.name = 'SimSun'
    style._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimSun')
    style.font.size = Pt(11)
    
    # 1. 标题部分
    title = doc.add_paragraph()
    run = title.add_run("{{title}}")
    run.font.size = Pt(18)
    run.font.name = 'SimHei'
    run._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
    run.font.bold = True
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph()  # 空行
    
    # 2. 文档信息表格
    info_table = doc.add_table(rows=4, cols=4)
    info_table.style = 'Table Grid'
    info_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # 设置表头行
    headers = ["文档编号", "{{product_code}}", "版本号", "{{version}}"]
    for i, header in enumerate(headers):
        cell = info_table.rows[0].cells[i]
        cell.text = header
        for paragraph in cell.paragraphs:
            for r in paragraph.runs:
                r.font.name = 'SimSun'
                r._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimSun')
    
    # 第二行
    row2 = ["产品名称", "{{product_name}}", "编制日期", "{{date}}"]
    for i, text in enumerate(row2):
        cell = info_table.rows[1].cells[i]
        cell.text = text
        for paragraph in cell.paragraphs:
            for r in paragraph.runs:
                r.font.name = 'SimSun'
                r._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimSun')
    
    # 第三行
    row3 = ["编制人", "{{author}}", "审核人", ""]
    for i, text in enumerate(row3):
        cell = info_table.rows[2].cells[i]
        cell.text = text
        for paragraph in cell.paragraphs:
            for r in paragraph.runs:
                r.font.name = 'SimSun'
                r._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimSun')
    
    # 第四行
    row4 = ["批准人", "", "生效日期", ""]
    for i, text in enumerate(row4):
        cell = info_table.rows[3].cells[i]
        cell.text = text
        for paragraph in cell.paragraphs:
            for r in paragraph.runs:
                r.font.name = 'SimSun'
                r._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimSun')
    
    # 设置信息表格列宽
    for i, width in enumerate([2.5, 4, 2.5, 4]):
        for cell in info_table.columns[i].cells:
            cell.width = Cm(width)
    
    doc.add_paragraph()  # 空行
    
    # 3. 产品信息区域标题
    heading1 = doc.add_heading("产品信息", level=1)
    for run in heading1.runs:
        run.font.name = 'SimHei'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
    
    # 产品信息内容
    doc.add_paragraph("产品名称: {{product_name}}")
    doc.add_paragraph("产品代码: {{product_code}}")
    doc.add_paragraph("版本: {{version}}")
    doc.add_paragraph("编制人: {{author}}")
    doc.add_paragraph("编制日期: {{date}}")
    
    doc.add_paragraph()  # 空行
    
    # 4. 参数表格区域
    heading2 = doc.add_heading("工艺参数", level=1)
    for run in heading2.runs:
        run.font.name = 'SimHei'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
    
    # 参数表格占位符说明
    note = doc.add_paragraph()
    run = note.add_run("（以下参数表格将由系统自动生成）")
    run.font.italic = True
    run.font.color.rgb = RGBColor(128, 128, 128)
    
    # 创建参数表格占位符
    param_table = doc.add_table(rows=1, cols=5)
    param_table.style = 'Table Grid'
    param_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # 表头
    headers = ["参数名称", "参数值", "单位", "公差", "说明"]
    header_cells = param_table.rows[0].cells
    for i, header in enumerate(headers):
        cell = header_cells[i]
        cell.text = header
        # 设置表头背景色
        tcPr = cell._element.tcPr
        if tcPr is None:
            tcPr = docx.oxml.OxmlElement('w:tcPr')
            cell._element.append(tcPr)
        shading = tcPr.find(qn('w:shd'))
        if shading is None:
            shading = docx.oxml.OxmlElement('w:shd')
            tcPr.append(shading)
        shading.set(qn('w:fill'), '4472C4')
        
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in paragraph.runs:
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)
                r.font.name = 'SimHei'
                r._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
    
    # 设置参数表格列宽
    for i, width in enumerate([3, 2.5, 1.5, 2, 4]):
        for cell in param_table.columns[i].cells:
            cell.width = Cm(width)
    
    doc.add_paragraph()  # 空行
    
    # 5. 操作步骤区域
    heading3 = doc.add_heading("操作步骤", level=1)
    for run in heading3.runs:
        run.font.name = 'SimHei'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
    
    # 操作步骤表格占位符
    step_note = doc.add_paragraph()
    run = step_note.add_run("（以下操作步骤表格将由系统自动生成）")
    run.font.italic = True
    run.font.color.rgb = RGBColor(128, 128, 128)
    
    # 创建操作步骤表格占位符
    step_table = doc.add_table(rows=1, cols=3)
    step_table.style = 'Table Grid'
    step_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    
    # 表头
    step_headers = ["步骤", "操作内容", "注意事项"]
    step_header_cells = step_table.rows[0].cells
    for i, header in enumerate(step_headers):
        cell = step_header_cells[i]
        cell.text = header
        # 设置表头背景色
        tcPr = cell._element.tcPr
        if tcPr is None:
            tcPr = docx.oxml.OxmlElement('w:tcPr')
            cell._element.append(tcPr)
        shading = tcPr.find(qn('w:shd'))
        if shading is None:
            shading = docx.oxml.OxmlElement('w:shd')
            tcPr.append(shading)
        shading.set(qn('w:fill'), '4472C4')
        
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for r in paragraph.runs:
                r.font.bold = True
                r.font.color.rgb = RGBColor(255, 255, 255)
                r.font.name = 'SimHei'
                r._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
    
    # 设置操作步骤表格列宽
    for i, width in enumerate([1.5, 6, 3]):
        for cell in step_table.columns[i].cells:
            cell.width = Cm(width)
    
    doc.add_paragraph()  # 空行
    
    # 6. 注意事项区域
    heading4 = doc.add_heading("注意事项", level=1)
    for run in heading4.runs:
        run.font.name = 'SimHei'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
    
    # 注意事项占位符
    prec_note = doc.add_paragraph()
    run = prec_note.add_run("（以下注意事项将由系统自动生成）")
    run.font.italic = True
    run.font.color.rgb = RGBColor(128, 128, 128)
    
    # 添加占位符列表项
    for i in range(3):
        p = doc.add_paragraph(style='List Number')
        placeholder = "{{precaution_" + str(i+1) + "}}"
        run = p.add_run(placeholder)
        run.font.name = 'SimSun'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), 'SimSun')
    
    # 7. 页脚
    doc.add_paragraph()  # 空行
    doc.add_paragraph()  # 空行
    footer = doc.add_paragraph()
    run = footer.add_run("—— 文档结束 ——")
    run.font.color.rgb = RGBColor(128, 128, 128)
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # 保存文档
    doc.save(output_path)
    print(f"模板已创建: {output_path}")
    return output_path


if __name__ == "__main__":
    import docx.oxml
    create_msop_template("msop_template.docx")
