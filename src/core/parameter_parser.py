"""
图纸参数解析模块
提供多种参数提取策略：正则表达式、关键字匹配、位置匹配
"""

import re
import json
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Tuple, Pattern
from dataclasses import dataclass, field, asdict
from enum import Enum
from abc import ABC, abstractmethod

from src.utils.logger import get_logger


logger = get_logger()


class ParserType(Enum):
    """解析器类型枚举"""
    REGEX = "regex"
    KEYWORD = "keyword"
    POSITION = "position"


class ParameterType(Enum):
    """参数类型枚举"""
    DIMENSION = "dimension"           # 尺寸
    TOLERANCE = "tolerance"           # 公差
    MATERIAL = "material"             # 材料
    SURFACE_ROUGHNESS = "roughness"   # 表面粗糙度
    ANGLE = "angle"                   # 角度
    DIAMETER = "diameter"             # 直径
    LENGTH = "length"                 # 长度
    DEPTH = "depth"                   # 深度
    THREAD = "thread"                 # 螺纹
    HARDNESS = "hardness"             # 硬度
    OTHER = "other"                   # 其他


@dataclass
class ParsingRule:
    """解析规则数据类"""
    name: str                           # 规则名称
    parser_type: ParserType             # 解析器类型
    parameter_type: ParameterType       # 参数类型
    pattern: str                        # 匹配模式（正则或关键字）
    description: str = ""               # 规则描述
    enabled: bool = True                # 是否启用
    priority: int = 100                 # 优先级（数字越小优先级越高）
    group_names: List[str] = field(default_factory=list)  # 正则分组名称
    position_range: Optional[Tuple[int, int]] = None      # 位置范围（用于位置匹配）
    context_keywords: List[str] = field(default_factory=list)  # 上下文关键字
    value_transform: Optional[str] = None                 # 值转换表达式
    validation_rules: List[str] = field(default_factory=list)  # 验证规则

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "parser_type": self.parser_type.value,
            "parameter_type": self.parameter_type.value,
            "pattern": self.pattern,
            "description": self.description,
            "enabled": self.enabled,
            "priority": self.priority,
            "group_names": self.group_names,
            "position_range": list(self.position_range) if self.position_range else None,
            "context_keywords": self.context_keywords,
            "value_transform": self.value_transform,
            "validation_rules": self.validation_rules
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ParsingRule":
        """从字典创建"""
        return cls(
            name=data["name"],
            parser_type=ParserType(data.get("parser_type", "regex")),
            parameter_type=ParameterType(data.get("parameter_type", "other")),
            pattern=data["pattern"],
            description=data.get("description", ""),
            enabled=data.get("enabled", True),
            priority=data.get("priority", 100),
            group_names=data.get("group_names", []),
            position_range=tuple(data["position_range"]) if data.get("position_range") else None,
            context_keywords=data.get("context_keywords", []),
            value_transform=data.get("value_transform"),
            validation_rules=data.get("validation_rules", [])
        )


@dataclass
class ExtractedParameter:
    """提取的参数数据类"""
    name: str                           # 参数名称
    value: Union[str, float, int]       # 参数值
    parameter_type: ParameterType       # 参数类型
    raw_text: str                       # 原始文本
    confidence: float = 1.0             # 置信度
    position: Optional[Tuple[int, int]] = None  # 文本位置
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "value": self.value,
            "parameter_type": self.parameter_type.value,
            "raw_text": self.raw_text,
            "confidence": self.confidence,
            "position": self.position,
            "metadata": self.metadata
        }


class BaseParser(ABC):
    """解析器基类"""

    def __init__(self, rule: ParsingRule):
        self.rule = rule
        self.logger = get_logger()

    @abstractmethod
    def parse(self, text: str) -> List[ExtractedParameter]:
        """解析文本，返回提取的参数列表"""
        pass

    def validate_value(self, value: str) -> bool:
        """验证提取的值"""
        for rule in self.rule.validation_rules:
            if not re.match(rule, str(value)):
                return False
        return True

    def transform_value(self, value: str) -> Union[str, float, int]:
        """转换值"""
        if self.rule.value_transform:
            try:
                # 支持简单的数值转换
                if self.rule.value_transform == "float":
                    return float(value)
                elif self.rule.value_transform == "int":
                    return int(float(value))
                elif self.rule.value_transform.startswith("replace:"):
                    parts = self.rule.value_transform.split(":", 2)
                    if len(parts) == 3:
                        return value.replace(parts[1], parts[2])
            except (ValueError, TypeError) as e:
                self.logger.warning(f"值转换失败: {value}, 规则: {self.rule.value_transform}, 错误: {e}")
        return value


class RegexParser(BaseParser):
    """正则表达式解析器"""

    def __init__(self, rule: ParsingRule):
        super().__init__(rule)
        try:
            self._compiled_pattern: Pattern = re.compile(rule.pattern, re.IGNORECASE | re.MULTILINE)
        except re.error as e:
            self.logger.error(f"正则表达式编译失败: {rule.pattern}, 错误: {e}")
            raise ValueError(f"无效的正则表达式: {rule.pattern}") from e

    def parse(self, text: str) -> List[ExtractedParameter]:
        """使用正则表达式解析文本"""
        parameters = []

        try:
            matches = self._compiled_pattern.finditer(text)
            for match in matches:
                # 提取分组数据
                groups = match.groupdict()
                numbered_groups = match.groups()
                
                if groups:
                    # 有命名分组
                    if self.rule.group_names and len(self.rule.group_names) > 0:
                        param_name = self.rule.group_names[0]
                        value = groups.get(param_name, match.group(0))
                    else:
                        param_name = self.rule.name
                        value = list(groups.values())[0] if groups else match.group(0)
                elif numbered_groups:
                    # 有编号分组但没有命名分组
                    if self.rule.group_names and len(self.rule.group_names) > 0:
                        param_name = self.rule.group_names[0]
                        value = numbered_groups[0] if numbered_groups else match.group(0)
                    else:
                        param_name = self.rule.name
                        value = numbered_groups[0] if numbered_groups else match.group(0)
                else:
                    # 没有分组，使用整个匹配
                    value = match.group(0)
                    param_name = self.rule.name

                # 验证值
                if not self.validate_value(value):
                    continue

                # 转换值
                transformed_value = self.transform_value(value)

                # 计算置信度（基于匹配质量）
                confidence = self._calculate_confidence(match, text)

                parameter = ExtractedParameter(
                    name=param_name,
                    value=transformed_value,
                    parameter_type=self.rule.parameter_type,
                    raw_text=match.group(0),
                    confidence=confidence,
                    position=(match.start(), match.end()),
                    metadata={
                        "rule_name": self.rule.name,
                        "groups": groups if groups else {"value": value}
                    }
                )
                parameters.append(parameter)

                self.logger.debug(f"正则解析成功: {param_name} = {transformed_value}")

        except Exception as e:
            self.logger.error(f"正则解析失败: {self.rule.name}, 错误: {e}")

        return parameters

    def _calculate_confidence(self, match: re.Match, text: str) -> float:
        """计算匹配的置信度"""
        confidence = 1.0

        # 检查上下文关键字
        if self.rule.context_keywords:
            context_start = max(0, match.start() - 50)
            context_end = min(len(text), match.end() + 50)
            context = text[context_start:context_end].lower()

            keyword_matches = sum(1 for kw in self.rule.context_keywords if kw.lower() in context)
            if keyword_matches > 0:
                confidence += 0.1 * keyword_matches
            else:
                confidence -= 0.2

        # 限制置信度范围
        return max(0.0, min(1.0, confidence))


class KeywordParser(BaseParser):
    """关键字匹配解析器"""

    def __init__(self, rule: ParsingRule):
        super().__init__(rule)
        self.keywords = [kw.strip() for kw in rule.pattern.split(",")]

    def parse(self, text: str) -> List[ExtractedParameter]:
        """基于关键字解析文本"""
        parameters = []
        text_lower = text.lower()

        for keyword in self.keywords:
            keyword_lower = keyword.lower()
            start = 0

            while True:
                idx = text_lower.find(keyword_lower, start)
                if idx == -1:
                    break

                # 提取关键字后的值
                value, end_pos = self._extract_value_after_keyword(text, idx, len(keyword))

                if value and self.validate_value(value):
                    transformed_value = self.transform_value(value)

                    parameter = ExtractedParameter(
                        name=self.rule.name,
                        value=transformed_value,
                        parameter_type=self.rule.parameter_type,
                        raw_text=text[idx:end_pos],
                        confidence=0.8,
                        position=(idx, end_pos),
                        metadata={
                            "rule_name": self.rule.name,
                            "keyword": keyword
                        }
                    )
                    parameters.append(parameter)

                    self.logger.debug(f"关键字解析成功: {self.rule.name} = {transformed_value}")

                start = idx + len(keyword)

        return parameters

    def _extract_value_after_keyword(self, text: str, keyword_start: int, keyword_len: int) -> Tuple[str, int]:
        """提取关键字后的值"""
        # 跳过关键字和分隔符
        pos = keyword_start + keyword_len
        text_len = len(text)

        # 跳过空白和分隔符
        while pos < text_len and text[pos] in " \t:：=\n":
            pos += 1

        # 提取值（直到遇到分隔符或换行）
        value_start = pos
        while pos < text_len and text[pos] not in "\n\r,，;；":
            pos += 1

        value = text[value_start:pos].strip()
        return value, pos


class PositionParser(BaseParser):
    """位置匹配解析器"""

    def __init__(self, rule: ParsingRule):
        super().__init__(rule)
        if not rule.position_range:
            raise ValueError("位置解析器需要提供position_range")

    def parse(self, text: str) -> List[ExtractedParameter]:
        """基于位置解析文本"""
        parameters = []

        try:
            start, end = self.rule.position_range
            if start is None:
                start = 0
            if end is None:
                end = len(text)
            if start < 0:
                start = len(text) + start
            if end < 0:
                end = len(text) + end

            start = max(0, min(start, len(text)))
            end = max(start, min(end, len(text)))

            extracted_text = text[start:end].strip()

            if extracted_text:
                # 如果指定了模式，在提取的文本中搜索
                if self.rule.pattern:
                    matches = re.finditer(self.rule.pattern, extracted_text, re.IGNORECASE)
                    for match in matches:
                        value = match.group(1) if match.groups() else match.group(0)

                        if self.validate_value(value):
                            transformed_value = self.transform_value(value)

                            parameter = ExtractedParameter(
                                name=self.rule.name,
                                value=transformed_value,
                                parameter_type=self.rule.parameter_type,
                                raw_text=match.group(0),
                                confidence=0.9,
                                position=(start + match.start(), start + match.end()),
                                metadata={
                                    "rule_name": self.rule.name,
                                    "position_range": self.rule.position_range
                                }
                            )
                            parameters.append(parameter)
                else:
                    # 直接使用提取的文本
                    if self.validate_value(extracted_text):
                        transformed_value = self.transform_value(extracted_text)

                        parameter = ExtractedParameter(
                            name=self.rule.name,
                            value=transformed_value,
                            parameter_type=self.rule.parameter_type,
                            raw_text=extracted_text,
                            confidence=0.9,
                            position=(start, end),
                            metadata={
                                "rule_name": self.rule.name,
                                "position_range": self.rule.position_range
                            }
                        )
                        parameters.append(parameter)

                self.logger.debug(f"位置解析成功: {self.rule.name}")

        except Exception as e:
            self.logger.error(f"位置解析失败: {self.rule.name}, 错误: {e}")

        return parameters


class RuleManager:
    """解析规则管理器"""

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path or "config/parsing_rules.yaml"
        self.rules: List[ParsingRule] = []
        self.logger = get_logger()
        self._load_default_rules()

    def _load_default_rules(self):
        """加载默认规则"""
        if Path(self.config_path).exists():
            self.load_rules(self.config_path)
        else:
            self.logger.warning(f"规则配置文件不存在: {self.config_path}")

    def load_rules(self, file_path: str) -> None:
        """从文件加载规则（支持JSON和YAML）"""
        try:
            path = Path(file_path)
            if not path.exists():
                raise FileNotFoundError(f"规则文件不存在: {file_path}")

            with open(path, 'r', encoding='utf-8') as f:
                if path.suffix in ['.yaml', '.yml']:
                    data = yaml.safe_load(f)
                elif path.suffix == '.json':
                    data = json.load(f)
                else:
                    raise ValueError(f"不支持的文件格式: {path.suffix}")

            if isinstance(data, dict) and "rules" in data:
                rules_data = data["rules"]
            elif isinstance(data, list):
                rules_data = data
            else:
                rules_data = []

            self.rules = []
            for rule_data in rules_data:
                try:
                    rule = ParsingRule.from_dict(rule_data)
                    self.rules.append(rule)
                except Exception as e:
                    self.logger.error(f"加载规则失败: {rule_data.get('name', 'unknown')}, 错误: {e}")

            # 按优先级排序
            self.rules.sort(key=lambda r: r.priority)

            self.logger.info(f"成功加载 {len(self.rules)} 条解析规则")

        except Exception as e:
            self.logger.error(f"加载规则文件失败: {file_path}, 错误: {e}")
            raise

    def save_rules(self, file_path: str) -> None:
        """保存规则到文件"""
        try:
            path = Path(file_path)
            path.parent.mkdir(parents=True, exist_ok=True)

            rules_data = {
                "version": "1.0",
                "description": "图纸参数解析规则配置",
                "rules": [rule.to_dict() for rule in self.rules]
            }

            with open(path, 'w', encoding='utf-8') as f:
                if path.suffix in ['.yaml', '.yml']:
                    yaml.dump(rules_data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
                elif path.suffix == '.json':
                    json.dump(rules_data, f, ensure_ascii=False, indent=2)
                else:
                    raise ValueError(f"不支持的文件格式: {path.suffix}")

            self.logger.info(f"成功保存 {len(self.rules)} 条规则到 {file_path}")

        except Exception as e:
            self.logger.error(f"保存规则文件失败: {file_path}, 错误: {e}")
            raise

    def add_rule(self, rule: ParsingRule) -> None:
        """添加规则"""
        self.rules.append(rule)
        self.rules.sort(key=lambda r: r.priority)
        self.logger.info(f"添加规则: {rule.name}")

    def remove_rule(self, rule_name: str) -> bool:
        """删除规则"""
        for i, rule in enumerate(self.rules):
            if rule.name == rule_name:
                del self.rules[i]
                self.logger.info(f"删除规则: {rule_name}")
                return True
        return False

    def get_rule(self, rule_name: str) -> Optional[ParsingRule]:
        """获取规则"""
        for rule in self.rules:
            if rule.name == rule_name:
                return rule
        return None

    def validate_rule(self, rule: ParsingRule) -> Tuple[bool, List[str]]:
        """验证规则"""
        errors = []

        if not rule.name:
            errors.append("规则名称不能为空")

        if not rule.pattern:
            errors.append("匹配模式不能为空")

        if rule.parser_type == ParserType.REGEX:
            try:
                re.compile(rule.pattern)
            except re.error as e:
                errors.append(f"无效的正则表达式: {e}")

        if rule.parser_type == ParserType.POSITION and not rule.position_range:
            errors.append("位置解析器需要提供position_range")

        return len(errors) == 0, errors

    def get_enabled_rules(self) -> List[ParsingRule]:
        """获取启用的规则"""
        return [r for r in self.rules if r.enabled]


class ParameterParser:
    """参数解析器主类"""

    def __init__(self, rules_config_path: Optional[str] = None):
        self.rule_manager = RuleManager(rules_config_path)
        self.parsers: Dict[ParserType, type] = {
            ParserType.REGEX: RegexParser,
            ParserType.KEYWORD: KeywordParser,
            ParserType.POSITION: PositionParser
        }
        self.logger = get_logger()

    def parse(self, text: str, filter_types: Optional[List[ParameterType]] = None) -> Dict[str, Any]:
        """
        解析文本，提取参数

        Args:
            text: 要解析的文本
            filter_types: 过滤的参数类型列表

        Returns:
            包含提取参数的字典
        """
        if not text or not isinstance(text, str):
            self.logger.warning("输入文本为空或类型不正确")
            return {"parameters": [], "metadata": {"total_count": 0, "rule_count": 0, "errors": []}}

        all_parameters: List[ExtractedParameter] = []
        errors: List[str] = []

        enabled_rules = self.rule_manager.get_enabled_rules()

        for rule in enabled_rules:
            # 类型过滤
            if filter_types and rule.parameter_type not in filter_types:
                continue

            try:
                parser_class = self.parsers.get(rule.parser_type)
                if not parser_class:
                    self.logger.warning(f"未知的解析器类型: {rule.parser_type}")
                    continue

                parser = parser_class(rule)
                parameters = parser.parse(text)
                all_parameters.extend(parameters)

            except Exception as e:
                error_msg = f"解析规则 '{rule.name}' 执行失败: {e}"
                self.logger.error(error_msg)
                errors.append(error_msg)

        # 去重和排序
        unique_parameters = self._deduplicate_parameters(all_parameters)

        result = {
            "parameters": [p.to_dict() for p in unique_parameters],
            "metadata": {
                "total_count": len(unique_parameters),
                "rule_count": len(enabled_rules),
                "errors": errors
            }
        }

        self.logger.info(f"解析完成: 提取 {len(unique_parameters)} 个参数")
        return result

    def parse_single(self, text: str, rule_name: str) -> Optional[ExtractedParameter]:
        """使用指定规则解析单个参数"""
        rule = self.rule_manager.get_rule(rule_name)
        if not rule:
            self.logger.warning(f"规则不存在: {rule_name}")
            return None

        try:
            parser_class = self.parsers.get(rule.parser_type)
            if parser_class:
                parser = parser_class(rule)
                parameters = parser.parse(text)
                return parameters[0] if parameters else None
        except Exception as e:
            self.logger.error(f"单规则解析失败: {rule_name}, 错误: {e}")

        return None

    def _deduplicate_parameters(self, parameters: List[ExtractedParameter]) -> List[ExtractedParameter]:
        """去重参数（基于位置和值）"""
        seen = set()
        unique = []

        for param in sorted(parameters, key=lambda p: p.confidence, reverse=True):
            # 创建唯一标识
            if param.position:
                key = (param.position[0], param.position[1], str(param.value))
            else:
                key = (param.name, str(param.value))

            if key not in seen:
                seen.add(key)
                unique.append(param)

        return unique

    def add_custom_rule(self, rule: ParsingRule) -> Tuple[bool, List[str]]:
        """添加自定义规则"""
        is_valid, errors = self.rule_manager.validate_rule(rule)
        if is_valid:
            self.rule_manager.add_rule(rule)
            return True, []
        return False, errors

    def get_rules_summary(self) -> Dict[str, Any]:
        """获取规则摘要"""
        rules = self.rule_manager.rules
        type_counts = {}
        for rule in rules:
            pt = rule.parameter_type.value
            type_counts[pt] = type_counts.get(pt, 0) + 1

        return {
            "total_rules": len(rules),
            "enabled_rules": len([r for r in rules if r.enabled]),
            "type_distribution": type_counts,
            "rules": [{"name": r.name, "type": r.parameter_type.value, "enabled": r.enabled} for r in rules]
        }


def create_default_rules() -> List[ParsingRule]:
    """创建默认解析规则"""
    rules = [
        # 尺寸参数
        ParsingRule(
            name="diameter",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DIAMETER,
            pattern=r"[ΦφØø](\d+\.?\d*)",
            description="提取直径尺寸",
            group_names=["value"],
            value_transform="float",
            context_keywords=["直径", "diameter", "Φ"]
        ),
        ParsingRule(
            name="length",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.LENGTH,
            pattern=r"(\d+\.?\d*)\s*[Mm][Mm]",
            description="提取长度/距离",
            group_names=["value"],
            value_transform="float",
            context_keywords=["长度", "距离", "length"]
        ),
        ParsingRule(
            name="angle",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.ANGLE,
            pattern=r"(\d+\.?\d*)\s*[°˚]",
            description="提取角度",
            group_names=["value"],
            value_transform="float",
            context_keywords=["角度", "angle", "°"]
        ),
        ParsingRule(
            name="depth",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.DEPTH,
            pattern=r"(?:深度|depth|深)\s*[：:]?\s*(\d+\.?\d*)",
            description="提取深度",
            group_names=["value"],
            value_transform="float",
            context_keywords=["深度", "depth"]
        ),

        # 公差参数
        ParsingRule(
            name="tolerance_plus_minus",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.TOLERANCE,
            pattern=r"([+-]\d+\.?\d*)\s*[/／]\s*([+-]\d+\.?\d*)",
            description="提取正负公差",
            group_names=["upper", "lower"],
            context_keywords=["公差", "tolerance", "±"]
        ),
        ParsingRule(
            name="tolerance_symmetric",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.TOLERANCE,
            pattern=r"[±+-]\s*(\d+\.?\d*)",
            description="提取对称公差",
            group_names=["value"],
            value_transform="float",
            context_keywords=["公差", "tolerance"]
        ),
        ParsingRule(
            name="tolerance_grade",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.TOLERANCE,
            pattern=r"[Hh](\d+)|[Gg](\d+)|[Ff](\d+)|[Tt](\d+)",
            description="提取公差等级",
            group_names=["H_grade", "G_grade", "F_grade", "IT_grade"],
            context_keywords=["公差", "grade", "精度"]
        ),

        # 材料参数
        ParsingRule(
            name="material_steel",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.MATERIAL,
            pattern=r"(?:材料|material|牌号|grade)[：:\s]*(\w+\d+[\w\d]*)",
            description="提取钢材牌号",
            group_names=["material"],
            context_keywords=["材料", "material", "钢", "steel"]
        ),
        ParsingRule(
            name="material_aluminum",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.MATERIAL,
            pattern=r"([\dA-Z]+-[HT]\d+)",
            description="提取铝合金牌号",
            group_names=["material"],
            context_keywords=["铝", "aluminum", "AL"]
        ),

        # 表面粗糙度
        ParsingRule(
            name="roughness_ra",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.SURFACE_ROUGHNESS,
            pattern=r"Ra?\s*(\d+\.?\d*)",
            description="提取Ra粗糙度",
            group_names=["value"],
            value_transform="float",
            context_keywords=["粗糙度", "roughness", "Ra", "表面"]
        ),
        ParsingRule(
            name="roughness_symbol",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.SURFACE_ROUGHNESS,
            pattern=r"[√∇]\s*(\d+\.?\d*)",
            description="提取粗糙度符号后的值",
            group_names=["value"],
            value_transform="float",
            context_keywords=["粗糙度", "roughness"]
        ),

        # 螺纹参数
        ParsingRule(
            name="thread_metric",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.THREAD,
            pattern=r"[Mm](\d+)[Xx]?(\d+\.?\d*)",
            description="提取公制螺纹",
            group_names=["diameter", "pitch"],
            context_keywords=["螺纹", "thread", "M"]
        ),

        # 硬度
        ParsingRule(
            name="hardness_hrc",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.HARDNESS,
            pattern=r"(\d+)-(\d+)\s*[Hh][Rr][Cc]",
            description="提取HRC硬度范围",
            group_names=["min", "max"],
            context_keywords=["硬度", "hardness", "HRC"]
        ),
        ParsingRule(
            name="hardness_hb",
            parser_type=ParserType.REGEX,
            parameter_type=ParameterType.HARDNESS,
            pattern=r"(\d+)-(\d+)\s*[Hh][Bb]",
            description="提取HB硬度范围",
            group_names=["min", "max"],
            context_keywords=["硬度", "hardness", "HB"]
        ),

        # 关键字匹配规则示例
        ParsingRule(
            name="part_name",
            parser_type=ParserType.KEYWORD,
            parameter_type=ParameterType.OTHER,
            pattern="零件名称,件号,图号,Part Name,Part Number",
            description="基于关键字提取零件名称",
            context_keywords=["名称", "name", "编号", "number"]
        ),
    ]

    return rules


# 便捷函数
def parse_parameters(text: str, config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    便捷函数：解析文本参数

    Args:
        text: 要解析的文本
        config_path: 规则配置文件路径

    Returns:
        解析结果字典
    """
    parser = ParameterParser(config_path)
    return parser.parse(text)
