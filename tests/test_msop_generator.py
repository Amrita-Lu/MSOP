"""
MSOP文档生成模块单元测试
测试模板加载、占位符替换、表格生成、文档保存等功能
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Any

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from docx import Document
from docx.document import Document as DocumentClass
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from src.services.msop_generator import (
    ParameterTableRow,
    OperationStep,
    MSOPData,
    MSOPGenerator,
    MSOPGeneratorError,
    TemplateNotFoundError,
    create_default_msop,
    PREDEFINED_PLACEHOLDERS
)


class TestParameterTableRow(unittest.TestCase):
    """参数表格行数据类测试"""

    def test_basic_creation(self):
        """测试基本创建"""
        row = ParameterTableRow(
            parameter_name="直径",
            parameter_value="25.5",
            unit="mm",
            tolerance="±0.02",
            description="外径尺寸"
        )
        self.assertEqual(row.parameter_name, "直径")
        self.assertEqual(row.parameter_value, "25.5")
        self.assertEqual(row.unit, "mm")
        self.assertEqual(row.tolerance, "±0.02")
        self.assertEqual(row.description, "外径尺寸")

    def test_default_values(self):
        """测试默认值"""
        row = ParameterTableRow(
            parameter_name="长度",
            parameter_value="100"
        )
        self.assertEqual(row.unit, "")
        self.assertEqual(row.tolerance, "")
        self.assertEqual(row.description, "")


class TestOperationStep(unittest.TestCase):
    """操作步骤数据类测试"""

    def test_basic_creation(self):
        """测试基本创建"""
        step = OperationStep(
            step_number=1,
            description="准备工作",
            notes="佩戴防护装备"
        )
        self.assertEqual(step.step_number, 1)
        self.assertEqual(step.description, "准备工作")
        self.assertEqual(step.notes, "佩戴防护装备")

    def test_default_notes(self):
        """测试默认备注"""
        step = OperationStep(
            step_number=2,
            description="加工操作"
        )
        self.assertEqual(step.notes, "")


class TestMSOPData(unittest.TestCase):
    """MSOP数据类测试"""

    def test_basic_creation(self):
        """测试基本创建"""
        data = MSOPData(
            title="轴承座加工工艺",
            product_name="轴承座",
            product_code="ZC-2024-001",
            version="1.0",
            author="张三",
            date="2024-01-15"
        )
        self.assertEqual(data.title, "轴承座加工工艺")
        self.assertEqual(data.product_name, "轴承座")
        self.assertEqual(data.product_code, "ZC-2024-001")
        self.assertEqual(data.version, "1.0")
        self.assertEqual(data.author, "张三")
        self.assertEqual(data.date, "2024-01-15")

    def test_default_values(self):
        """测试默认值"""
        data = MSOPData(
            title="测试",
            product_name="测试产品",
            product_code="TEST-001"
        )
        self.assertEqual(data.version, "1.0")
        self.assertEqual(data.author, "")
        self.assertEqual(data.date, "")
        self.assertEqual(data.parameters, [])
        self.assertEqual(data.operation_steps, [])
        self.assertEqual(data.precautions, [])
        self.assertEqual(data.custom_data, {})

    def test_post_init_lists(self):
        """测试__post_init__初始化列表"""
        data = MSOPData(
            title="测试",
            product_name="测试产品",
            product_code="TEST-001"
        )
        # 确保列表是独立的实例
        data.parameters.append(ParameterTableRow("参数1", "值1"))
        
        data2 = MSOPData(
            title="测试2",
            product_name="测试产品2",
            product_code="TEST-002"
        )
        self.assertEqual(len(data2.parameters), 0)


class TestMSOPGeneratorInit(unittest.TestCase):
    """MSOP生成器初始化测试"""

    def test_init_without_template(self):
        """测试无模板初始化"""
        generator = MSOPGenerator()
        self.assertIsNone(generator.template_path)
        self.assertIsNone(generator.document)

    def test_init_with_template(self):
        """测试带模板路径初始化"""
        generator = MSOPGenerator("templates/test.docx")
        self.assertEqual(generator.template_path, "templates/test.docx")
        self.assertIsNone(generator.document)

    def test_default_styles(self):
        """测试默认样式"""
        generator = MSOPGenerator()
        self.assertIn('title_font_size', generator.styles)
        self.assertIn('title_font_name', generator.styles)
        self.assertIn('table_header_bg_color', generator.styles)
        self.assertEqual(generator.styles['title_font_size'], 18)


class TestMSOPGeneratorTemplate(unittest.TestCase):
    """MSOP生成器模板功能测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = tempfile.mkdtemp()
        self.generator = MSOPGenerator()

    def tearDown(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_create_blank_document(self):
        """测试创建空白文档"""
        result = self.generator.create_blank_document()
        self.assertIsInstance(self.generator.document, DocumentClass)
        self.assertIs(result, self.generator)  # 链式调用

    def test_load_template_not_found(self):
        """测试加载不存在的模板"""
        with self.assertRaises(TemplateNotFoundError):
            self.generator.load_template("nonexistent.docx")

    def test_load_template_invalid(self):
        """测试加载无效模板"""
        invalid_file = os.path.join(self.test_dir, "invalid.docx")
        with open(invalid_file, "w") as f:
            f.write("not a valid docx")
        
        with self.assertRaises(MSOPGeneratorError):
            self.generator.load_template(invalid_file)

    def test_load_template_success(self):
        """测试成功加载模板"""
        # 创建有效模板
        template_path = os.path.join(self.test_dir, "test_template.docx")
        doc = Document()
        doc.add_paragraph("Test Template")
        doc.save(template_path)
        
        result = self.generator.load_template(template_path)
        self.assertIsInstance(self.generator.document, DocumentClass)
        self.assertIs(result, self.generator)

    def test_load_template_with_init_path(self):
        """测试使用初始化路径加载模板"""
        template_path = os.path.join(self.test_dir, "test_template.docx")
        doc = Document()
        doc.save(template_path)
        
        generator = MSOPGenerator(template_path)
        generator.load_template()
        self.assertIsInstance(generator.document, DocumentClass)


class TestMSOPGeneratorPlaceholders(unittest.TestCase):
    """MSOP生成器占位符替换测试"""

    def setUp(self):
        """测试前准备"""
        self.generator = MSOPGenerator()
        self.generator.create_blank_document()

    def test_replace_placeholders_without_document(self):
        """测试未加载文档时替换占位符"""
        generator = MSOPGenerator()
        with self.assertRaises(MSOPGeneratorError):
            generator.replace_placeholders({"key": "value"})

    def test_replace_simple_placeholder(self):
        """测试替换简单占位符"""
        # 添加包含占位符的段落
        self.generator.document.add_paragraph("产品名称: {{product_name}}")
        
        self.generator.replace_placeholders({"product_name": "轴承座"})
        
        # 验证替换结果
        text = self.generator.document.paragraphs[0].text
        self.assertIn("轴承座", text)
        self.assertNotIn("{{product_name}}", text)

    def test_replace_multiple_placeholders(self):
        """测试替换多个占位符"""
        self.generator.document.add_paragraph("{{title}} - {{product_code}}")
        
        self.generator.replace_placeholders({
            "title": "加工工艺",
            "product_code": "ZC-001"
        })
        
        text = self.generator.document.paragraphs[0].text
        self.assertIn("加工工艺", text)
        self.assertIn("ZC-001", text)
        self.assertNotIn("{{", text)

    def test_replace_unknown_placeholder(self):
        """测试替换未知占位符"""
        self.generator.document.add_paragraph("{{unknown}}")
        
        self.generator.replace_placeholders({"known": "value"})
        
        # 未知占位符应保持原样
        text = self.generator.document.paragraphs[0].text
        self.assertIn("{{unknown}}", text)

    def test_replace_in_table(self):
        """测试替换表格中的占位符"""
        table = self.generator.document.add_table(rows=1, cols=2)
        table.rows[0].cells[0].text = "{{cell1}}"
        table.rows[0].cells[1].text = "{{cell2}}"
        
        self.generator.replace_placeholders({
            "cell1": "值1",
            "cell2": "值2"
        })
        
        self.assertEqual(table.rows[0].cells[0].text, "值1")
        self.assertEqual(table.rows[0].cells[1].text, "值2")


class TestMSOPGeneratorContent(unittest.TestCase):
    """MSOP生成器内容添加测试"""

    def setUp(self):
        """测试前准备"""
        self.generator = MSOPGenerator()
        self.generator.create_blank_document()

    def test_add_title_main(self):
        """测试添加主标题"""
        self.generator.add_title("主标题", level=0)
        
        paragraphs = self.generator.document.paragraphs
        self.assertEqual(len(paragraphs), 1)
        self.assertIn("主标题", paragraphs[0].text)

    def test_add_title_heading(self):
        """测试添加各级标题"""
        self.generator.add_title("一级标题", level=1)
        self.generator.add_title("二级标题", level=2)
        
        paragraphs = self.generator.document.paragraphs
        self.assertEqual(len(paragraphs), 2)

    def test_add_paragraph(self):
        """测试添加段落"""
        self.generator.add_paragraph("普通段落")
        self.generator.add_paragraph("加粗段落", bold=True)
        
        paragraphs = self.generator.document.paragraphs
        self.assertEqual(len(paragraphs), 2)

    def test_add_paragraph_alignment(self):
        """测试段落对齐方式"""
        self.generator.add_paragraph("居中段落", alignment=WD_ALIGN_PARAGRAPH.CENTER)
        
        paragraph = self.generator.document.paragraphs[0]
        self.assertEqual(paragraph.alignment, WD_ALIGN_PARAGRAPH.CENTER)


class TestMSOPGeneratorTables(unittest.TestCase):
    """MSOP生成器表格功能测试"""

    def setUp(self):
        """测试前准备"""
        self.generator = MSOPGenerator()
        self.generator.create_blank_document()

    def test_add_parameter_table_empty(self):
        """测试添加空参数表格"""
        result = self.generator.add_parameter_table([])
        self.assertIs(result, self.generator)
        # 空列表不应创建表格
        self.assertEqual(len(self.generator.document.tables), 0)

    def test_add_parameter_table(self):
        """测试添加参数表格"""
        parameters = [
            ParameterTableRow("直径", "25.5", "mm", "±0.02", "外径"),
            ParameterTableRow("长度", "100", "mm", "±0.05", "总长度"),
        ]
        
        self.generator.add_parameter_table(parameters)
        
        tables = self.generator.document.tables
        self.assertEqual(len(tables), 1)
        
        # 验证表头 + 2行数据 = 3行
        self.assertEqual(len(tables[0].rows), 3)

    def test_add_operation_steps_empty(self):
        """测试添加空操作步骤"""
        result = self.generator.add_operation_steps([])
        self.assertIs(result, self.generator)
        self.assertEqual(len(self.generator.document.tables), 0)

    def test_add_operation_steps(self):
        """测试添加操作步骤"""
        steps = [
            OperationStep(1, "准备工作", "检查设备"),
            OperationStep(2, "加工操作", "注意安全"),
        ]
        
        self.generator.add_operation_steps(steps)
        
        tables = self.generator.document.tables
        self.assertEqual(len(tables), 1)
        self.assertEqual(len(tables[0].rows), 3)  # 表头 + 2行

    def test_add_precautions_empty(self):
        """测试添加空注意事项"""
        result = self.generator.add_precautions([])
        self.assertIs(result, self.generator)

    def test_add_precautions(self):
        """测试添加注意事项"""
        precautions = [
            "佩戴防护装备",
            "检查设备状态",
            "遵守操作规程"
        ]
        
        self.generator.add_precautions(precautions)
        
        # 应该有标题 + 3个列表项
        paragraphs = self.generator.document.paragraphs
        self.assertGreaterEqual(len(paragraphs), 4)


class TestMSOPGeneratorStyles(unittest.TestCase):
    """MSOP生成器样式设置测试"""

    def setUp(self):
        """测试前准备"""
        self.generator = MSOPGenerator()
        self.generator.create_blank_document()

    def test_set_style(self):
        """测试设置样式"""
        result = self.generator.set_style('title_font_size', 20)
        self.assertIs(result, self.generator)
        self.assertEqual(self.generator.styles['title_font_size'], 20)

    def test_set_custom_style(self):
        """测试设置自定义样式"""
        self.generator.set_style('custom_color', RGBColor(255, 0, 0))
        self.assertIn('custom_color', self.generator.styles)


class TestMSOPGeneratorSave(unittest.TestCase):
    """MSOP生成器保存功能测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = tempfile.mkdtemp()
        self.generator = MSOPGenerator()

    def tearDown(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_save_without_document(self):
        """测试未加载文档时保存"""
        with self.assertRaises(MSOPGeneratorError):
            self.generator.save("test.docx")

    def test_save_success(self):
        """测试成功保存"""
        self.generator.create_blank_document()
        self.generator.add_paragraph("测试内容")
        
        output_path = os.path.join(self.test_dir, "output.docx")
        result = self.generator.save(output_path)
        
        self.assertEqual(result, output_path)
        self.assertTrue(os.path.exists(output_path))

    def test_save_creates_directory(self):
        """测试保存时创建目录"""
        self.generator.create_blank_document()
        
        nested_path = os.path.join(self.test_dir, "nested", "dir", "output.docx")
        result = self.generator.save(nested_path)
        
        self.assertTrue(os.path.exists(nested_path))

    def test_get_document(self):
        """测试获取文档对象"""
        self.generator.create_blank_document()
        doc = self.generator.get_document()
        self.assertIsInstance(doc, DocumentClass)

    def test_get_document_without_load(self):
        """测试未加载文档时获取"""
        with self.assertRaises(MSOPGeneratorError):
            self.generator.get_document()


class TestMSOPGeneratorFullWorkflow(unittest.TestCase):
    """MSOP生成器完整工作流测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = tempfile.mkdtemp()
        self.generator = MSOPGenerator()

    def tearDown(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_generate_from_data(self):
        """测试从数据生成完整文档"""
        data = MSOPData(
            title="轴承座加工工艺规程",
            product_name="轴承座",
            product_code="ZC-2024-001",
            version="1.0",
            author="张三",
            date="2024-01-15",
            parameters=[
                ParameterTableRow("外径", "Φ80", "mm", "+0.02/-0.01", "车削加工"),
                ParameterTableRow("内径", "Φ50", "mm", "H7", "镗孔加工"),
                ParameterTableRow("长度", "120", "mm", "±0.05", "端面加工"),
            ],
            operation_steps=[
                OperationStep(1, "下料", "按尺寸切割毛坯"),
                OperationStep(2, "粗车", "留精加工余量1mm"),
                OperationStep(3, "精车", "达到图纸要求"),
            ],
            precautions=[
                "加工前检查设备状态",
                "定期测量工件尺寸",
                "注意切削液使用"
            ]
        )
        
        self.generator.generate_from_data(data)
        
        # 验证文档内容
        doc = self.generator.document
        self.assertIsNotNone(doc)
        
        # 应该有段落和表格
        self.assertGreater(len(doc.paragraphs), 0)
        
        # 保存并验证
        output_path = os.path.join(self.test_dir, "msop_output.docx")
        self.generator.save(output_path)
        self.assertTrue(os.path.exists(output_path))

    def test_chain_calls(self):
        """测试链式调用"""
        result = (self.generator
            .create_blank_document()
            .add_title("标题", level=0)
            .add_paragraph("内容")
            .set_style('title_font_size', 20))
        
        self.assertIs(result, self.generator)


class TestCreateDefaultMSOP(unittest.TestCase):
    """便捷函数测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_create_default_msop_without_template(self):
        """测试无模板创建MSOP"""
        data = MSOPData(
            title="测试文档",
            product_name="测试产品",
            product_code="TEST-001",
            version="1.0"
        )
        
        output_path = os.path.join(self.test_dir, "output.docx")
        result = create_default_msop(output_path, data)
        
        self.assertEqual(result, output_path)
        self.assertTrue(os.path.exists(output_path))

    def test_create_default_msop_with_template(self):
        """测试使用模板创建MSOP"""
        # 创建模板
        template_path = os.path.join(self.test_dir, "template.docx")
        doc = Document()
        doc.add_paragraph("{{title}}")
        doc.add_paragraph("{{product_name}}")
        doc.save(template_path)
        
        data = MSOPData(
            title="测试文档",
            product_name="测试产品",
            product_code="TEST-001"
        )
        
        output_path = os.path.join(self.test_dir, "output.docx")
        result = create_default_msop(output_path, data, template_path)
        
        self.assertTrue(os.path.exists(output_path))
        
        # 验证替换结果
        output_doc = Document(output_path)
        text = "\n".join([p.text for p in output_doc.paragraphs])
        self.assertIn("测试文档", text)
        self.assertIn("测试产品", text)


class TestPredefinedPlaceholders(unittest.TestCase):
    """预定义占位符测试"""

    def test_predefined_placeholders_list(self):
        """测试预定义占位符列表"""
        self.assertIsInstance(PREDEFINED_PLACEHOLDERS, list)
        self.assertGreater(len(PREDEFINED_PLACEHOLDERS), 0)
        
        # 检查包含关键占位符
        self.assertIn('title', PREDEFINED_PLACEHOLDERS)
        self.assertIn('product_name', PREDEFINED_PLACEHOLDERS)
        self.assertIn('product_code', PREDEFINED_PLACEHOLDERS)


class TestIntegration(unittest.TestCase):
    """集成测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = tempfile.mkdtemp()

    def tearDown(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_full_workflow_with_template(self):
        """测试使用模板的完整工作流"""
        # 1. 创建模板
        template_path = os.path.join(self.test_dir, "template.docx")
        doc = Document()
        doc.add_paragraph("{{title}}")
        doc.add_paragraph("产品: {{product_name}}")
        table = doc.add_table(rows=2, cols=2)
        table.rows[0].cells[0].text = "代码: {{product_code}}"
        table.rows[0].cells[1].text = "版本: {{version}}"
        doc.save(template_path)
        
        # 2. 使用模板生成文档
        generator = MSOPGenerator(template_path)
        generator.load_template()
        
        # 3. 替换占位符
        generator.replace_placeholders({
            'title': '加工工艺规程',
            'product_name': '轴承座',
            'product_code': 'ZC-001',
            'version': '2.0'
        })
        
        # 4. 添加额外内容
        generator.add_parameter_table([
            ParameterTableRow("直径", "50", "mm", "±0.02", "外径")
        ])
        
        # 5. 保存
        output_path = os.path.join(self.test_dir, "final.docx")
        generator.save(output_path)
        
        # 6. 验证结果
        self.assertTrue(os.path.exists(output_path))
        result_doc = Document(output_path)
        full_text = "\n".join([p.text for p in result_doc.paragraphs])
        
        self.assertIn("加工工艺规程", full_text)
        self.assertIn("轴承座", full_text)
        self.assertNotIn("{{title}}", full_text)

    def test_blank_document_workflow(self):
        """测试空白文档工作流"""
        generator = MSOPGenerator()
        
        data = MSOPData(
            title="空白文档测试",
            product_name="测试产品",
            product_code="TEST-001",
            parameters=[
                ParameterTableRow("参数1", "值1", "mm"),
                ParameterTableRow("参数2", "值2", "mm"),
            ],
            operation_steps=[
                OperationStep(1, "步骤1"),
                OperationStep(2, "步骤2"),
            ],
            precautions=["注意1", "注意2"]
        )
        
        generator.generate_from_data(data)
        
        output_path = os.path.join(self.test_dir, "blank_workflow.docx")
        generator.save(output_path)
        
        self.assertTrue(os.path.exists(output_path))


if __name__ == '__main__':
    unittest.main()
