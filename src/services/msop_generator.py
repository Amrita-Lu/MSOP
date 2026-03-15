"""
MSOP文档生成模块
用于生成标准化的MSOP（制造标准操作程序）文档
"""

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from src.utils.logger import get_logger

logger = get_logger()


@dataclass
class ParameterTableRow:
    """参数表格行数据"""
    parameter_name: str
    parameter_value: str
    unit: str = ""
    tolerance: str = ""
    description: str = ""


@dataclass
class OperationStep:
    """操作步骤数据"""
    step_number: int
    description: str
    notes: str = ""


@dataclass
class MSOPData:
    """MSOP文档数据结构"""
    title: str
    product_name: str
    product_code: str
    version: str = "1.0"
    author: str = ""
    date: str = ""
    parameters: List[ParameterTableRow] = None
    operation_steps: List[OperationStep] = None
    precautions: List[str] = None
    custom_data: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.parameters is None:
            self.parameters = []
        if self.operation_steps is None:
            self.operation_steps = []
        if self.precautions is None:
            self.precautions = []
        if self.custom_data is None:
            self.custom_data = {}


class MSOPGeneratorError(Exception):
    """MSOP生成器异常基类"""
    pass


class TemplateNotFoundError(MSOPGeneratorError):
    """模板文件未找到异常"""
    pass


class InvalidPlaceholderError(MSOPGeneratorError):
    """无效占位符异常"""
    pass


class MSOPGenerator:
    """
    MSOP文档生成器
    
    用于生成标准化的MSOP文档，支持模板加载、参数替换、表格生成等功能。
    
    Attributes:
        template_path: 模板文件路径
        document: Word文档对象
        default_styles: 默认样式配置
    """
    
    # 默认占位符模式
    PLACEHOLDER_PATTERN = re.compile(r'\{\{(\w+)\}\}')
    
    # 默认样式配置
    DEFAULT_STYLES = {
        'title_font_size': 18,
        'title_font_name': 'SimHei',
        'heading_font_size': 14,
        'heading_font_name': 'SimHei',
        'normal_font_size': 11,
        'normal_font_name': 'SimSun',
        'table_header_bg_color': RGBColor(68, 114, 196),
        'table_header_font_color': RGBColor(255, 255, 255),
        'line_spacing': 1.5,
    }
    
    def __init__(self, template_path: Optional[str] = None):
        """
        初始化MSOP生成器
        
        Args:
            template_path: 模板文件路径，如果为None则创建空白文档
        """
        self.template_path = template_path
        self.document: Optional[Document] = None
        self.styles = self.DEFAULT_STYLES.copy()
        
        logger.info(f"MSOPGenerator初始化完成，模板路径: {template_path}")
    
    def load_template(self, template_path: Optional[str] = None) -> 'MSOPGenerator':
        """
        加载Word模板文件
        
        Args:
            template_path: 模板文件路径，如果为None则使用初始化时的路径
            
        Returns:
            self: 支持链式调用
            
        Raises:
            TemplateNotFoundError: 模板文件不存在时抛出
        """
        path = template_path or self.template_path
        
        if not path:
            logger.info("未指定模板路径，创建空白文档")
            self.document = Document()
            return self
        
        if not os.path.exists(path):
            error_msg = f"模板文件不存在: {path}"
            logger.error(error_msg)
            raise TemplateNotFoundError(error_msg)
        
        try:
            self.document = Document(path)
            self.template_path = path
            logger.info(f"成功加载模板: {path}")
        except Exception as e:
            error_msg = f"加载模板失败: {e}"
            logger.error(error_msg)
            raise MSOPGeneratorError(error_msg) from e
        
        return self
    
    def create_blank_document(self) -> 'MSOPGenerator':
        """
        创建空白文档
        
        Returns:
            self: 支持链式调用
        """
        self.document = Document()
        logger.info("创建空白文档")
        return self
    
    def replace_placeholders(self, data: Dict[str, Any]) -> 'MSOPGenerator':
        """
        替换文档中的占位符
        
        支持 {{placeholder_name}} 格式的占位符替换
        
        Args:
            data: 占位符替换数据字典
            
        Returns:
            self: 支持链式调用
            
        Raises:
            MSOPGeneratorError: 文档未加载时抛出
        """
        if self.document is None:
            error_msg = "文档未加载，请先调用load_template()或create_blank_document()"
            logger.error(error_msg)
            raise MSOPGeneratorError(error_msg)
        
        logger.debug(f"开始替换占位符，数据: {data}")
        
        # 替换段落中的占位符
        for paragraph in self.document.paragraphs:
            self._replace_placeholders_in_paragraph(paragraph, data)
        
        # 替换表格中的占位符
        for table in self.document.tables:
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        self._replace_placeholders_in_paragraph(paragraph, data)
        
        logger.info("占位符替换完成")
        return self
    
    def _replace_placeholders_in_paragraph(
        self, 
        paragraph: Any, 
        data: Dict[str, Any]
    ) -> None:
        """
        替换段落中的占位符
        
        Args:
            paragraph: 段落对象
            data: 替换数据字典
        """
        full_text = paragraph.text
        if not self.PLACEHOLDER_PATTERN.search(full_text):
            return
        
        # 收集所有runs的文本
        runs_text = []
        for run in paragraph.runs:
            runs_text.append(run.text)
        
        # 合并文本进行替换
        combined_text = ''.join(runs_text)
        
        # 替换所有占位符
        def replace_match(match):
            key = match.group(1)
            value = data.get(key, match.group(0))
            return str(value)
        
        new_text = self.PLACEHOLDER_PATTERN.sub(replace_match, combined_text)
        
        # 如果文本发生变化，更新第一个run并清空其他runs
        if new_text != combined_text:
            if paragraph.runs:
                paragraph.runs[0].text = new_text
                for run in paragraph.runs[1:]:
                    run.text = ""
    
    def add_title(self, text: str, level: int = 0) -> 'MSOPGenerator':
        """
        添加标题
        
        Args:
            text: 标题文本
            level: 标题级别 (0=主标题, 1=一级标题, 2=二级标题)
            
        Returns:
            self: 支持链式调用
        """
        if self.document is None:
            raise MSOPGeneratorError("文档未加载")
        
        if level == 0:
            # 主标题
            paragraph = self.document.add_paragraph()
            run = paragraph.add_run(text)
            run.font.size = Pt(self.styles['title_font_size'])
            run.font.name = self.styles['title_font_name']
            run._element.rPr.rFonts.set(qn('w:eastAsia'), self.styles['title_font_name'])
            run.font.bold = True
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            # 使用内置标题样式
            heading_styles = ['Heading 1', 'Heading 2', 'Heading 3']
            style_name = heading_styles[level - 1] if level <= len(heading_styles) else 'Heading 3'
            paragraph = self.document.add_heading(text, level=level)
            
            # 设置中文字体
            for run in paragraph.runs:
                run.font.name = self.styles['heading_font_name']
                run._element.rPr.rFonts.set(qn('w:eastAsia'), self.styles['heading_font_name'])
        
        logger.debug(f"添加标题 (level={level}): {text}")
        return self
    
    def add_paragraph(
        self, 
        text: str, 
        bold: bool = False,
        alignment: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT
    ) -> 'MSOPGenerator':
        """
        添加段落
        
        Args:
            text: 段落文本
            bold: 是否加粗
            alignment: 对齐方式
            
        Returns:
            self: 支持链式调用
        """
        if self.document is None:
            raise MSOPGeneratorError("文档未加载")
        
        paragraph = self.document.add_paragraph()
        run = paragraph.add_run(text)
        run.font.size = Pt(self.styles['normal_font_size'])
        run.font.name = self.styles['normal_font_name']
        run._element.rPr.rFonts.set(qn('w:eastAsia'), self.styles['normal_font_name'])
        
        if bold:
            run.font.bold = True
        
        paragraph.alignment = alignment
        paragraph.paragraph_format.line_spacing = self.styles['line_spacing']
        
        return self
    
    def add_parameter_table(
        self, 
        parameters: List[ParameterTableRow],
        title: str = "参数列表"
    ) -> 'MSOPGenerator':
        """
        添加参数表格
        
        Args:
            parameters: 参数列表
            title: 表格标题
            
        Returns:
            self: 支持链式调用
        """
        if self.document is None:
            raise MSOPGeneratorError("文档未加载")
        
        if not parameters:
            logger.warning("参数列表为空，跳过表格生成")
            return self
        
        # 添加表格标题
        self.add_paragraph(title, bold=True)
        
        # 创建表格
        headers = ["参数名称", "参数值", "单位", "公差", "说明"]
        table = self.document.add_table(rows=1, cols=len(headers))
        table.style = 'Table Grid'
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        
        # 设置表头
        header_cells = table.rows[0].cells
        for i, header in enumerate(headers):
            cell = header_cells[i]
            cell.text = header
            self._set_cell_style(
                cell, 
                bold=True,
                bg_color=self.styles['table_header_bg_color'],
                font_color=self.styles['table_header_font_color']
            )
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        
        # 添加数据行
        for param in parameters:
            row_cells = table.add_row().cells
            row_cells[0].text = param.parameter_name
            row_cells[1].text = param.parameter_value
            row_cells[2].text = param.unit
            row_cells[3].text = param.tolerance
            row_cells[4].text = param.description
            
            # 设置单元格样式
            for cell in row_cells:
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for paragraph in cell.paragraphs:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in paragraph.runs:
                        run.font.name = self.styles['normal_font_name']
                        run._element.rPr.rFonts.set(qn('w:eastAsia'), self.styles['normal_font_name'])
        
        # 设置表格列宽
        self._set_table_column_widths(table, [3, 2.5, 1.5, 2, 4])
        
        logger.info(f"添加参数表格，共 {len(parameters)} 行数据")
        return self
    
    def add_operation_steps(
        self, 
        steps: List[OperationStep],
        title: str = "操作步骤"
    ) -> 'MSOPGenerator':
        """
        添加操作步骤表格
        
        Args:
            steps: 操作步骤列表
            title: 表格标题
            
        Returns:
            self: 支持链式调用
        """
        if self.document is None:
            raise MSOPGeneratorError("文档未加载")
        
        if not steps:
            logger.warning("操作步骤列表为空，跳过表格生成")
            return self
        
        # 添加表格标题
        self.add_paragraph(title, bold=True)
        
        # 创建表格
        headers = ["步骤", "操作内容", "注意事项"]
        table = self.document.add_table(rows=1, cols=len(headers))
        table.style = 'Table Grid'
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        
        # 设置表头
        header_cells = table.rows[0].cells
        for i, header in enumerate(headers):
            cell = header_cells[i]
            cell.text = header
            self._set_cell_style(
                cell, 
                bold=True,
                bg_color=self.styles['table_header_bg_color'],
                font_color=self.styles['table_header_font_color']
            )
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        
        # 添加数据行
        for step in steps:
            row_cells = table.add_row().cells
            row_cells[0].text = str(step.step_number)
            row_cells[1].text = step.description
            row_cells[2].text = step.notes
            
            # 设置单元格样式
            for cell in row_cells:
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.name = self.styles['normal_font_name']
                        run._element.rPr.rFonts.set(qn('w:eastAsia'), self.styles['normal_font_name'])
        
        # 设置表格列宽
        self._set_table_column_widths(table, [1.5, 6, 3])
        
        logger.info(f"添加操作步骤表格，共 {len(steps)} 行数据")
        return self
    
    def add_precautions(
        self, 
        precautions: List[str],
        title: str = "注意事项"
    ) -> 'MSOPGenerator':
        """
        添加注意事项列表
        
        Args:
            precautions: 注意事项列表
            title: 标题
            
        Returns:
            self: 支持链式调用
        """
        if self.document is None:
            raise MSOPGeneratorError("文档未加载")
        
        if not precautions:
            logger.warning("注意事项列表为空，跳过生成")
            return self
        
        # 添加标题
        self.add_paragraph(title, bold=True)
        
        # 添加列表项
        for i, precaution in enumerate(precautions, 1):
            paragraph = self.document.add_paragraph(style='List Number')
            run = paragraph.add_run(f"{precaution}")
            run.font.size = Pt(self.styles['normal_font_size'])
            run.font.name = self.styles['normal_font_name']
            run._element.rPr.rFonts.set(qn('w:eastAsia'), self.styles['normal_font_name'])
        
        logger.info(f"添加注意事项列表，共 {len(precautions)} 项")
        return self
    
    def _set_cell_style(
        self, 
        cell: Any, 
        bold: bool = False,
        bg_color: Optional[RGBColor] = None,
        font_color: Optional[RGBColor] = None
    ) -> None:
        """
        设置单元格样式
        
        Args:
            cell: 单元格对象
            bold: 是否加粗
            bg_color: 背景颜色
            font_color: 字体颜色
        """
        for paragraph in cell.paragraphs:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in paragraph.runs:
                if bold:
                    run.font.bold = True
                if font_color:
                    run.font.color.rgb = font_color
                run.font.name = self.styles['normal_font_name']
                run._element.rPr.rFonts.set(qn('w:eastAsia'), self.styles['normal_font_name'])
        
        # 设置背景颜色
        if bg_color:
            tcPr = cell._element.tcPr
            if tcPr is None:
                tcPr = OxmlElement('w:tcPr')
                cell._element.append(tcPr)
            
            shading = tcPr.find(qn('w:shd'))
            if shading is None:
                shading = OxmlElement('w:shd')
                tcPr.append(shading)
            
            # RGBColor 对象可以直接转换为十六进制字符串
            color_hex = f"{bg_color[0]:02X}{bg_color[1]:02X}{bg_color[2]:02X}"
            shading.set(qn('w:fill'), color_hex)
    
    def _set_table_column_widths(self, table: Any, widths: List[float]) -> None:
        """
        设置表格列宽
        
        Args:
            table: 表格对象
            widths: 列宽列表（单位：厘米）
        """
        for i, width in enumerate(widths):
            if i < len(table.columns):
                for cell in table.columns[i].cells:
                    cell.width = Cm(width)
    
    def set_style(self, key: str, value: Any) -> 'MSOPGenerator':
        """
        设置样式
        
        Args:
            key: 样式键名
            value: 样式值
            
        Returns:
            self: 支持链式调用
        """
        self.styles[key] = value
        logger.debug(f"设置样式: {key} = {value}")
        return self
    
    def generate_from_data(self, data: MSOPData) -> 'MSOPGenerator':
        """
        从MSOPData生成完整文档
        
        Args:
            data: MSOP数据对象
            
        Returns:
            self: 支持链式调用
        """
        if self.document is None:
            self.create_blank_document()
        
        logger.info(f"开始生成MSOP文档: {data.title}")
        
        # 添加主标题
        self.add_title(data.title, level=0)
        self.document.add_paragraph()  # 空行
        
        # 添加产品信息
        self.add_title("产品信息", level=1)
        info_data = {
            'product_name': data.product_name,
            'product_code': data.product_code,
            'version': data.version,
            'author': data.author,
            'date': data.date,
        }
        info_data.update(data.custom_data)
        
        for key, value in info_data.items():
            if value:
                self.add_paragraph(f"{key}: {value}")
        
        self.document.add_paragraph()  # 空行
        
        # 添加参数表格
        if data.parameters:
            self.add_parameter_table(data.parameters)
            self.document.add_paragraph()  # 空行
        
        # 添加操作步骤
        if data.operation_steps:
            self.add_operation_steps(data.operation_steps)
            self.document.add_paragraph()  # 空行
        
        # 添加注意事项
        if data.precautions:
            self.add_precautions(data.precautions)
        
        logger.info("MSOP文档生成完成")
        return self
    
    def save(self, output_path: str) -> str:
        """
        保存文档
        
        Args:
            output_path: 输出文件路径
            
        Returns:
            str: 保存的文件路径
            
        Raises:
            MSOPGeneratorError: 文档未加载或保存失败时抛出
        """
        if self.document is None:
            error_msg = "文档未加载，无法保存"
            logger.error(error_msg)
            raise MSOPGeneratorError(error_msg)
        
        try:
            # 确保输出目录存在
            output_dir = os.path.dirname(output_path)
            if output_dir:
                Path(output_dir).mkdir(parents=True, exist_ok=True)
            
            self.document.save(output_path)
            logger.info(f"文档已保存: {output_path}")
            return output_path
        except Exception as e:
            error_msg = f"保存文档失败: {e}"
            logger.error(error_msg)
            raise MSOPGeneratorError(error_msg) from e
    
    def get_document(self) -> Document:
        """
        获取文档对象
        
        Returns:
            Document: Word文档对象
            
        Raises:
            MSOPGeneratorError: 文档未加载时抛出
        """
        if self.document is None:
            raise MSOPGeneratorError("文档未加载")
        return self.document


def create_default_msop(
    output_path: str,
    data: MSOPData,
    template_path: Optional[str] = None
) -> str:
    """
    创建默认MSOP文档的便捷函数
    
    Args:
        output_path: 输出文件路径
        data: MSOP数据
        template_path: 可选的模板路径
        
    Returns:
        str: 保存的文件路径
    """
    generator = MSOPGenerator(template_path)
    
    if template_path and os.path.exists(template_path):
        generator.load_template()
        # 替换占位符
        placeholder_data = {
            'title': data.title,
            'product_name': data.product_name,
            'product_code': data.product_code,
            'version': data.version,
            'author': data.author,
            'date': data.date,
        }
        placeholder_data.update(data.custom_data)
        generator.replace_placeholders(placeholder_data)
    else:
        generator.create_blank_document()
        generator.generate_from_data(data)
    
    return generator.save(output_path)


# 预定义的占位符列表
PREDEFINED_PLACEHOLDERS = [
    'title',
    'product_name',
    'product_code',
    'version',
    'author',
    'date',
    'company',
    'department',
]
