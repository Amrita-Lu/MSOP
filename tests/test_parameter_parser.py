"""
参数解析模块单元测试
测试正则表达式、关键字匹配、位置匹配等解析器功能
"""

import os
import sys
import json
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Any

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.parameter_parser import (
    ParserType,
    ParameterType,
    ParsingRule,
    ExtractedParameter,
    BaseParser,
    RegexParser,
    KeywordParser,
    PositionParser,
    RuleManager,
    ParameterParser,
    create_default_rules,
    parse_parameters
)


class TestParserType(unittest.TestCase):
    """解析器类型枚举测试"""

    def test_enum_values(self):
        """测试枚举值"""
        self.assertEqual(ParserType.REGEX.value, "regex")
        self.assertEqual(ParserType.KEYWORD.value, "keyword")
        self.assertEqual(ParserType.POSITION.value, "position")


class TestParameterType(unittest.TestCase):
    """参数类型枚举测试"""

    def test_enum_values(self):
        """测试枚举值"""
        self.assertEqual(ParameterType.DIMENSION.value, "dimension")
        self.assertEqual(ParameterType.TOLERANCE.value, "tolerance")
        self.assertEqual(ParameterType.MATERIAL.value, "material")
        self.assertEqual(ParameterType.SURFACE_ROUGHNESS.value, "roughness")
        self.assertEqual(ParameterType.ANGLE.value, "angle")
        self.assertEqual(ParameterType.DIAMETER.value, "diameter")
        self.assertEqual(ParameterType.LENGTH.value, "length")
        self.assertEqual(ParameterType.DEPTH.value, "depth")
        self.assertEqual(ParameterType.THREAD.value, "thread")
        self.assertEqual(ParameterType.HARDNESS.value, "hardness")
        self.assertEqual(ParameterType.OTHER.value, "other")


class TestParsingRule(unittest.TestCase):
    """解析规则数据类测试"""

    def setUp(self):
        """测试前准备"""
        self.rule = ParsingRule(
            name="test_rule",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DIAMETER,
            pattern=r"[Φ](\d+)",
            description="测试规则",
            enabled=True,
            priority=10,
            group_names=["value"],
            context_keywords=["直径"],
            value_transform="float"
        )

    def test_basic_properties(self):
        """测试基本属性"""
        self.assertEqual(self.rule.name, "test_rule")
        self.assertEqual(self.rule.parser_type, ParserType.REGEX)
        self.assertEqual(self.rule.parameter_type, ParameterType.DIAMETER)
        self.assertEqual(self.rule.pattern, r"[Φ](\d+)")
        self.assertEqual(self.rule.description, "测试规则")
        self.assertTrue(self.rule.enabled)
        self.assertEqual(self.rule.priority, 10)

    def test_to_dict(self):
        """测试转换为字典"""
        d = self.rule.to_dict()
        self.assertEqual(d["name"], "test_rule")
        self.assertEqual(d["parser_type"], "regex")
        self.assertEqual(d["parameter_type"], "diameter")
        self.assertEqual(d["pattern"], r"[Φ](\d+)")
        self.assertEqual(d["group_names"], ["value"])
        self.assertEqual(d["context_keywords"], ["直径"])
        self.assertEqual(d["value_transform"], "float")

    def test_from_dict(self):
        """测试从字典创建"""
        d = {
            "name": "from_dict_rule",
            "parser_type": "keyword",
            "parameter_type": "material",
            "pattern": "材料,Material",
            "description": "从字典创建",
            "enabled": False,
            "priority": 20,
            "group_names": ["mat"],
            "position_range": [0, 100],
            "context_keywords": ["材料"],
            "value_transform": None,
            "validation_rules": []
        }
        rule = ParsingRule.from_dict(d)
        self.assertEqual(rule.name, "from_dict_rule")
        self.assertEqual(rule.parser_type, ParserType.KEYWORD)
        self.assertEqual(rule.parameter_type, ParameterType.MATERIAL)
        self.assertFalse(rule.enabled)
        self.assertEqual(rule.priority, 20)
        self.assertEqual(rule.position_range, (0, 100))

    def test_from_dict_defaults(self):
        """测试从字典创建使用默认值"""
        d = {
            "name": "minimal_rule",
            "pattern": "test"
        }
        rule = ParsingRule.from_dict(d)
        self.assertEqual(rule.parser_type, ParserType.REGEX)  # 默认
        self.assertEqual(rule.parameter_type, ParameterType.OTHER)  # 默认
        self.assertTrue(rule.enabled)  # 默认
        self.assertEqual(rule.priority, 100)  # 默认


class TestExtractedParameter(unittest.TestCase):
    """提取参数数据类测试"""

    def setUp(self):
        """测试前准备"""
        self.param = ExtractedParameter(
            name="diameter",
            value=25.5,
            parameter_type=ParameterType.DIAMETER,
            raw_text="Φ25.5",
            confidence=0.95,
            position=(10, 20),
            metadata={"rule": "test"}
        )

    def test_basic_properties(self):
        """测试基本属性"""
        self.assertEqual(self.param.name, "diameter")
        self.assertEqual(self.param.value, 25.5)
        self.assertEqual(self.param.parameter_type, ParameterType.DIAMETER)
        self.assertEqual(self.param.raw_text, "Φ25.5")
        self.assertEqual(self.param.confidence, 0.95)
        self.assertEqual(self.param.position, (10, 20))

    def test_to_dict(self):
        """测试转换为字典"""
        d = self.param.to_dict()
        self.assertEqual(d["name"], "diameter")
        self.assertEqual(d["value"], 25.5)
        self.assertEqual(d["parameter_type"], "diameter")
        self.assertEqual(d["raw_text"], "Φ25.5")
        self.assertEqual(d["confidence"], 0.95)
        self.assertEqual(d["position"], (10, 20))
        self.assertEqual(d["metadata"], {"rule": "test"})


class TestRegexParser(unittest.TestCase):
    """正则表达式解析器测试"""

    def test_diameter_parsing(self):
        """测试直径解析"""
        rule = ParsingRule(
            name="diameter",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DIAMETER,
            pattern=r"[ΦφØø](\d+\.?\d*)",
            group_names=["value"],
            value_transform="float"
        )
        parser = RegexParser(rule)

        text = "零件直径Φ25.5mm，孔径φ10"
        results = parser.parse(text)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].value, 25.5)
        self.assertEqual(results[1].value, 10.0)

    def test_length_parsing(self):
        """测试长度解析"""
        rule = ParsingRule(
            name="length",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.LENGTH,
            pattern=r"(\d+\.?\d*)\s*[Mm][Mm]",
            group_names=["value"],
            value_transform="float"
        )
        parser = RegexParser(rule)

        text = "长度100mm，宽度50.5MM"
        results = parser.parse(text)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].value, 100.0)
        self.assertEqual(results[1].value, 50.5)

    def test_tolerance_parsing(self):
        """测试公差解析"""
        rule = ParsingRule(
            name="tolerance",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.TOLERANCE,
            pattern=r"([+-]\d+\.?\d*)\s*[/／]\s*([+-]\d+\.?\d*)",
            group_names=["upper", "lower"]
        )
        parser = RegexParser(rule)

        text = "公差+0.05/-0.02"
        results = parser.parse(text)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].raw_text, "+0.05/-0.02")

    def test_angle_parsing(self):
        """测试角度解析"""
        rule = ParsingRule(
            name="angle",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.ANGLE,
            pattern=r"(\d+\.?\d*)\s*[°˚]",
            group_names=["value"],
            value_transform="float"
        )
        parser = RegexParser(rule)

        text = "角度45°，倾斜30.5˚"
        results = parser.parse(text)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].value, 45.0)
        self.assertEqual(results[1].value, 30.5)

    def test_material_parsing(self):
        """测试材料解析"""
        rule = ParsingRule(
            name="material",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.MATERIAL,
            pattern=r"(?:材料|material)[：:\s]*(\w+\d+[\w\d]*)",
            group_names=["material"]
        )
        parser = RegexParser(rule)

        text = "材料：45#钢，材料Q235"
        results = parser.parse(text)

        self.assertEqual(len(results), 2)

    def test_roughness_parsing(self):
        """测试粗糙度解析"""
        rule = ParsingRule(
            name="roughness",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.SURFACE_ROUGHNESS,
            pattern=r"Ra?\s*(\d+\.?\d*)",
            group_names=["value"],
            value_transform="float"
        )
        parser = RegexParser(rule)

        text = "表面粗糙度Ra 3.2，Ra1.6"
        results = parser.parse(text)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].value, 3.2)
        self.assertEqual(results[1].value, 1.6)

    def test_thread_parsing(self):
        """测试螺纹解析"""
        rule = ParsingRule(
            name="thread",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.THREAD,
            pattern=r"[Mm](\d+)[Xx]?(\d+\.?\d*)",
            group_names=["diameter", "pitch"]
        )
        parser = RegexParser(rule)

        text = "螺纹M8，M12x1.5"
        results = parser.parse(text)

        # M8 只匹配到一个分组，M12x1.5 匹配到两个分组
        self.assertGreaterEqual(len(results), 1)

    def test_hardness_parsing(self):
        """测试硬度解析"""
        rule = ParsingRule(
            name="hardness",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.HARDNESS,
            pattern=r"(\d+)-(\d+)\s*[Hh][Rr][Cc]",
            group_names=["min", "max"]
        )
        parser = RegexParser(rule)

        text = "硬度58-62HRC"
        results = parser.parse(text)

        self.assertEqual(len(results), 1)

    def test_context_keywords_confidence(self):
        """测试上下文关键字影响置信度"""
        rule = ParsingRule(
            name="test",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DIAMETER,
            pattern=r"(\d+)mm",
            group_names=["value"],
            context_keywords=["直径", "diameter"]
        )
        parser = RegexParser(rule)

        # 有上下文关键字
        text_with_context = "直径25mm"
        results_with = parser.parse(text_with_context)
        self.assertGreaterEqual(results_with[0].confidence, 1.0)

    def test_invalid_regex(self):
        """测试无效正则表达式"""
        rule = ParsingRule(
            name="invalid",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"[invalid("
        )
        with self.assertRaises(ValueError):
            RegexParser(rule)

    def test_no_match(self):
        """测试无匹配情况"""
        rule = ParsingRule(
            name="diameter",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DIAMETER,
            pattern=r"[Φ](\d+)"
        )
        parser = RegexParser(rule)

        text = "没有直径信息"
        results = parser.parse(text)
        self.assertEqual(len(results), 0)


class TestKeywordParser(unittest.TestCase):
    """关键字匹配解析器测试"""

    def test_basic_keyword_parsing(self):
        """测试基本关键字解析"""
        rule = ParsingRule(
            name="part_name",
            parser_type=ParserType.KEYWORD,
            parameter_type=ParameterType.OTHER,
            pattern="零件名称,Part Name"
        )
        parser = KeywordParser(rule)

        text = "零件名称：轴承座\n其他信息"
        results = parser.parse(text)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].value, "轴承座")

    def test_multiple_keywords(self):
        """测试多个关键字"""
        rule = ParsingRule(
            name="material",
            parser_type=ParserType.KEYWORD,
            parameter_type=ParameterType.MATERIAL,
            pattern="材料,Material,牌号"
        )
        parser = KeywordParser(rule)

        text = "材料：45#钢\n牌号：Q235"
        results = parser.parse(text)

        self.assertEqual(len(results), 2)

    def test_keyword_with_colon_separator(self):
        """测试带冒号分隔符的关键字"""
        rule = ParsingRule(
            name="test",
            parser_type=ParserType.KEYWORD,
            parameter_type=ParameterType.OTHER,
            pattern="测试"
        )
        parser = KeywordParser(rule)

        text = "测试：值1\n测试:值2"
        results = parser.parse(text)

        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].value, "值1")
        self.assertEqual(results[1].value, "值2")

    def test_keyword_case_insensitive(self):
        """测试关键字大小写不敏感"""
        rule = ParsingRule(
            name="test",
            parser_type=ParserType.KEYWORD,
            parameter_type=ParameterType.OTHER,
            pattern="TEST,Test"
        )
        parser = KeywordParser(rule)

        text = "test：值1\nTEST：值2"
        results = parser.parse(text)

        # test 和 TEST 都会匹配 test 和 TEST（大小写不敏感）
        self.assertGreaterEqual(len(results), 2)

    def test_no_keyword_match(self):
        """测试无关键字匹配"""
        rule = ParsingRule(
            name="test",
            parser_type=ParserType.KEYWORD,
            parameter_type=ParameterType.OTHER,
            pattern="不存在的关键字"
        )
        parser = KeywordParser(rule)

        text = "这是一些文本"
        results = parser.parse(text)
        self.assertEqual(len(results), 0)


class TestPositionParser(unittest.TestCase):
    """位置匹配解析器测试"""

    def test_basic_position_parsing(self):
        """测试基本位置解析"""
        rule = ParsingRule(
            name="title",
            parser_type=ParserType.POSITION,
            parameter_type=ParameterType.OTHER,
            pattern=r"(.+)",  # 匹配任意字符
            position_range=(0, 4)  # 只提取前4个字符（标题信息）
        )
        parser = PositionParser(rule)

        text = "标题信息其他内容"
        results = parser.parse(text)

        self.assertEqual(len(results), 1)
        # 位置解析器在范围内匹配正则，返回匹配到的内容（范围内所有文本）
        self.assertEqual(results[0].raw_text, "标题信息")

    def test_position_with_regex(self):
        """测试带正则的位置解析"""
        rule = ParsingRule(
            name="number",
            parser_type=ParserType.POSITION,
            parameter_type=ParameterType.OTHER,
            pattern=r"(\d+)",
            position_range=(4, 14)  # 覆盖 "文字12345后"
        )
        parser = PositionParser(rule)

        text = "前面文字12345后面文字"
        results = parser.parse(text)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].value, "12345")

    def test_negative_position(self):
        """测试负位置索引"""
        rule = ParsingRule(
            name="footer",
            parser_type=ParserType.POSITION,
            parameter_type=ParameterType.OTHER,
            pattern=r"(.+)",
            position_range=(-10, None)
        )
        parser = PositionParser(rule)

        text = "前面内容结尾信息"
        results = parser.parse(text)

        self.assertEqual(len(results), 1)

    def test_position_without_pattern(self):
        """测试无正则模式的位置解析"""
        rule = ParsingRule(
            name="extract",
            parser_type=ParserType.POSITION,
            parameter_type=ParameterType.OTHER,
            pattern="",
            position_range=(0, 10)
        )
        parser = PositionParser(rule)

        text = "提取这段文本"
        results = parser.parse(text)

        self.assertEqual(len(results), 1)

    def test_invalid_position_range(self):
        """测试无效位置范围"""
        rule = ParsingRule(
            name="invalid",
            parser_type=ParserType.POSITION,
            parameter_type=ParameterType.OTHER,
            pattern=r"test"
        )
        with self.assertRaises(ValueError):
            PositionParser(rule)


class TestRuleManager(unittest.TestCase):
    """规则管理器测试"""

    def setUp(self):
        """测试前准备"""
        self.test_dir = tempfile.mkdtemp()
        self.manager = RuleManager()
        self.manager.rules = []  # 清空默认规则

    def tearDown(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_add_rule(self):
        """测试添加规则"""
        rule = ParsingRule(
            name="test_rule",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DIAMETER,
            pattern=r"test"
        )
        self.manager.add_rule(rule)

        self.assertEqual(len(self.manager.rules), 1)
        self.assertEqual(self.manager.rules[0].name, "test_rule")

    def test_add_rule_sorting(self):
        """测试添加规则排序"""
        rule1 = ParsingRule(
            name="rule1",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"test",
            priority=20
        )
        rule2 = ParsingRule(
            name="rule2",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"test",
            priority=10
        )
        self.manager.add_rule(rule1)
        self.manager.add_rule(rule2)

        self.assertEqual(self.manager.rules[0].name, "rule2")  # 优先级高的在前

    def test_remove_rule(self):
        """测试删除规则"""
        rule = ParsingRule(
            name="to_remove",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"test"
        )
        self.manager.add_rule(rule)

        result = self.manager.remove_rule("to_remove")
        self.assertTrue(result)
        self.assertEqual(len(self.manager.rules), 0)

    def test_remove_nonexistent_rule(self):
        """测试删除不存在的规则"""
        result = self.manager.remove_rule("nonexistent")
        self.assertFalse(result)

    def test_get_rule(self):
        """测试获取规则"""
        rule = ParsingRule(
            name="get_me",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"test"
        )
        self.manager.add_rule(rule)

        found = self.manager.get_rule("get_me")
        self.assertIsNotNone(found)
        self.assertEqual(found.name, "get_me")

    def test_get_nonexistent_rule(self):
        """测试获取不存在的规则"""
        found = self.manager.get_rule("nonexistent")
        self.assertIsNone(found)

    def test_get_enabled_rules(self):
        """测试获取启用的规则"""
        rule1 = ParsingRule(
            name="enabled",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"test",
            enabled=True
        )
        rule2 = ParsingRule(
            name="disabled",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"test",
            enabled=False
        )
        self.manager.add_rule(rule1)
        self.manager.add_rule(rule2)

        enabled = self.manager.get_enabled_rules()
        self.assertEqual(len(enabled), 1)
        self.assertEqual(enabled[0].name, "enabled")

    def test_validate_valid_rule(self):
        """测试验证有效规则"""
        rule = ParsingRule(
            name="valid",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"valid.*pattern"
        )
        is_valid, errors = self.manager.validate_rule(rule)
        self.assertTrue(is_valid)
        self.assertEqual(len(errors), 0)

    def test_validate_invalid_rule(self):
        """测试验证无效规则"""
        rule = ParsingRule(
            name="",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"[invalid"
        )
        is_valid, errors = self.manager.validate_rule(rule)
        self.assertFalse(is_valid)
        self.assertGreater(len(errors), 0)

    def test_validate_position_rule_without_range(self):
        """测试验证无范围的位置规则"""
        rule = ParsingRule(
            name="pos_rule",
            parser_type=ParserType.POSITION,
            parameter_type=ParameterType.OTHER,
            pattern=r"test"
        )
        is_valid, errors = self.manager.validate_rule(rule)
        self.assertFalse(is_valid)
        self.assertIn("位置解析器需要提供position_range", errors)

    def test_save_and_load_yaml(self):
        """测试保存和加载YAML规则"""
        rule = ParsingRule(
            name="yaml_rule",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DIAMETER,
            pattern=r"[Φ](\d+)",
            description="YAML测试规则"
        )
        self.manager.add_rule(rule)

        yaml_path = os.path.join(self.test_dir, "rules.yaml")
        self.manager.save_rules(yaml_path)

        # 新建管理器加载
        new_manager = RuleManager()
        new_manager.load_rules(yaml_path)

        self.assertEqual(len(new_manager.rules), 1)
        self.assertEqual(new_manager.rules[0].name, "yaml_rule")

    def test_save_and_load_json(self):
        """测试保存和加载JSON规则"""
        rule = ParsingRule(
            name="json_rule",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.LENGTH,
            pattern=r"(\d+)mm"
        )
        self.manager.add_rule(rule)

        json_path = os.path.join(self.test_dir, "rules.json")
        self.manager.save_rules(json_path)

        new_manager = RuleManager()
        new_manager.load_rules(json_path)

        self.assertEqual(len(new_manager.rules), 1)
        self.assertEqual(new_manager.rules[0].name, "json_rule")

    def test_load_nonexistent_file(self):
        """测试加载不存在的文件"""
        with self.assertRaises(FileNotFoundError):
            self.manager.load_rules("nonexistent.yaml")

    def test_load_invalid_format(self):
        """测试加载无效格式"""
        invalid_path = os.path.join(self.test_dir, "rules.txt")
        with open(invalid_path, "w") as f:
            f.write("invalid")

        with self.assertRaises(ValueError):
            self.manager.load_rules(invalid_path)


class TestParameterParser(unittest.TestCase):
    """参数解析器主类测试"""

    def setUp(self):
        """测试前准备"""
        self.parser = ParameterParser()
        self.parser.rule_manager.rules = create_default_rules()

    def test_parse_empty_text(self):
        """测试解析空文本"""
        result = self.parser.parse("")
        self.assertEqual(result["parameters"], [])
        self.assertEqual(result["metadata"]["total_count"], 0)

    def test_parse_none_text(self):
        """测试解析None"""
        result = self.parser.parse(None)
        self.assertEqual(result["parameters"], [])

    def test_parse_diameter(self):
        """测试解析直径"""
        text = "零件直径Φ25.5mm"
        result = self.parser.parse(text)

        self.assertGreater(result["metadata"]["total_count"], 0)
        diameters = [p for p in result["parameters"] if p["parameter_type"] == "diameter"]
        self.assertGreater(len(diameters), 0)

    def test_parse_multiple_parameters(self):
        """测试解析多个参数"""
        text = """
        零件名称：轴承座
        材料：45#钢
        直径：Φ50mm
        长度：100mm
        公差：+0.05/-0.02
        粗糙度：Ra3.2
        硬度：58-62HRC
        """
        result = self.parser.parse(text)

        self.assertGreater(result["metadata"]["total_count"], 0)

    def test_parse_with_filter(self):
        """测试带过滤的解析"""
        text = "直径Φ25mm，长度100mm"
        result = self.parser.parse(text, filter_types=[ParameterType.DIAMETER])

        # 只返回直径参数
        for param in result["parameters"]:
            self.assertEqual(param["parameter_type"], "diameter")

    def test_parse_single(self):
        """测试单规则解析"""
        text = "直径Φ30mm"
        result = self.parser.parse_single(text, "diameter")

        self.assertIsNotNone(result)
        self.assertEqual(result.value, 30.0)

    def test_parse_single_nonexistent_rule(self):
        """测试单规则解析不存在的规则"""
        result = self.parser.parse_single("test", "nonexistent")
        self.assertIsNone(result)

    def test_add_custom_rule(self):
        """测试添加自定义规则"""
        rule = ParsingRule(
            name="custom",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"custom_(\d+)"
        )
        success, errors = self.parser.add_custom_rule(rule)

        self.assertTrue(success)
        self.assertEqual(len(errors), 0)

    def test_add_invalid_custom_rule(self):
        """测试添加无效自定义规则"""
        rule = ParsingRule(
            name="",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.OTHER,
            pattern=r"[invalid"
        )
        success, errors = self.parser.add_custom_rule(rule)

        self.assertFalse(success)
        self.assertGreater(len(errors), 0)

    def test_get_rules_summary(self):
        """测试获取规则摘要"""
        summary = self.parser.get_rules_summary()

        self.assertIn("total_rules", summary)
        self.assertIn("enabled_rules", summary)
        self.assertIn("type_distribution", summary)
        self.assertIn("rules", summary)
        self.assertGreater(summary["total_rules"], 0)

    def test_deduplication(self):
        """测试参数去重"""
        # 创建会提取相同位置的规则
        text = "Φ25"
        result = self.parser.parse(text)

        # 确保没有重复
        positions = [(p["position"][0], p["position"][1]) for p in result["parameters"] if p["position"]]
        self.assertEqual(len(positions), len(set(positions)))


class TestCreateDefaultRules(unittest.TestCase):
    """默认规则创建测试"""

    def test_create_default_rules(self):
        """测试创建默认规则"""
        rules = create_default_rules()

        self.assertGreater(len(rules), 0)

        # 检查包含主要规则类型
        rule_names = [r.name for r in rules]
        self.assertIn("diameter", rule_names)
        self.assertIn("length", rule_names)
        self.assertIn("tolerance_plus_minus", rule_names)
        self.assertIn("material_steel", rule_names)
        self.assertIn("roughness_ra", rule_names)

    def test_default_rules_have_valid_patterns(self):
        """测试默认规则有有效的正则模式"""
        rules = create_default_rules()
        regex_rules = [r for r in rules if r.parser_type == ParserType.REGEX]

        for rule in regex_rules:
            try:
                import re
                re.compile(rule.pattern)
            except re.error:
                self.fail(f"规则 '{rule.name}' 有无效的正则表达式: {rule.pattern}")


class TestParseParametersFunction(unittest.TestCase):
    """便捷函数测试"""

    def test_parse_parameters_function(self):
        """测试便捷解析函数"""
        text = "直径Φ50mm，长度100mm"
        result = parse_parameters(text)

        self.assertIn("parameters", result)
        self.assertIn("metadata", result)


class TestIntegration(unittest.TestCase):
    """集成测试"""

    def test_full_workflow(self):
        """测试完整工作流程"""
        # 1. 创建解析器
        parser = ParameterParser()

        # 2. 解析工程图纸文本
        drawing_text = """
        工程图纸参数表
        
        零件名称：轴承座
        图号：GB-2024-001
        材料：45#钢
        数量：10件
        
        尺寸参数：
        - 外径：Φ80mm
        - 内径：Φ50mm
        - 长度：120mm
        - 深度：30mm
        
        技术要求：
        - 公差：+0.02/-0.01
        - 表面粗糙度：Ra3.2
        - 硬度：58-62HRC
        - 热处理：调质处理
        """

        result = parser.parse(drawing_text)

        # 验证结果结构
        self.assertIn("parameters", result)
        self.assertIn("metadata", result)
        self.assertGreater(result["metadata"]["total_count"], 0)

        # 验证提取的参数类型
        param_types = set(p["parameter_type"] for p in result["parameters"])
        expected_types = {"diameter", "length", "depth", "tolerance", "roughness", "hardness"}
        self.assertTrue(expected_types & param_types)  # 至少有一些期望的类型

    def test_rules_persistence(self):
        """测试规则持久化"""
        test_dir = tempfile.mkdtemp()

        try:
            # 创建并保存规则
            parser1 = ParameterParser()
            rule = ParsingRule(
                name="persistent_rule",
                parser_type=ParserType.REGEX,
                parameter_type=ParameterType.OTHER,
                pattern=r"persistent_(\d+)"
            )
            parser1.add_custom_rule(rule)

            rules_file = os.path.join(test_dir, "test_rules.yaml")
            parser1.rule_manager.save_rules(rules_file)

            # 加载规则
            parser2 = ParameterParser(rules_file)
            loaded_rule = parser2.rule_manager.get_rule("persistent_rule")

            self.assertIsNotNone(loaded_rule)
            self.assertEqual(loaded_rule.pattern, r"persistent_(\d+)")

        finally:
            import shutil
            shutil.rmtree(test_dir, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
