"""
日志系统模块
提供统一的日志记录功能
"""

import logging
import logging.handlers
import os
from pathlib import Path
from typing import Optional

import yaml


class Logger:
    """日志管理器类"""
    
    _instance: Optional['Logger'] = None
    _logger: Optional[logging.Logger] = None
    
    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self, config_path: str = "config/config.yaml"):
        if self._logger is not None:
            return
            
        self.config_path = config_path
        self._logger = self._setup_logger()
    
    def _load_config(self) -> dict:
        """加载配置文件"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            return config.get('logging', {})
        except Exception as e:
            print(f"加载日志配置失败: {e}")
            return self._default_config()
    
    def _default_config(self) -> dict:
        """默认日志配置"""
        return {
            'level': 'INFO',
            'file': 'logs/app.log',
            'max_size': 10,
            'backup_count': 5,
            'console': True,
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        }
    
    def _setup_logger(self) -> logging.Logger:
        """配置并返回日志记录器"""
        config = self._load_config()
        
        # 创建日志记录器
        logger = logging.getLogger('MSOP')
        logger.setLevel(getattr(logging, config.get('level', 'INFO').upper()))
        
        # 清除现有处理器
        logger.handlers.clear()
        
        # 设置日志格式
        formatter = logging.Formatter(
            config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s'),
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # 文件处理器
        log_file = config.get('file', 'logs/app.log')
        if log_file:
            # 确保日志目录存在
            log_dir = os.path.dirname(log_file)
            if log_dir:
                Path(log_dir).mkdir(parents=True, exist_ok=True)
            
            # 使用RotatingFileHandler实现日志轮转
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=config.get('max_size', 10) * 1024 * 1024,  # MB转字节
                backupCount=config.get('backup_count', 5),
                encoding='utf-8'
            )
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        
        # 控制台处理器
        if config.get('console', True):
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)
        
        return logger
    
    def get_logger(self) -> logging.Logger:
        """获取日志记录器实例"""
        return self._logger
    
    def debug(self, message: str, *args, **kwargs):
        """记录DEBUG级别日志"""
        self._logger.debug(message, *args, **kwargs)
    
    def info(self, message: str, *args, **kwargs):
        """记录INFO级别日志"""
        self._logger.info(message, *args, **kwargs)
    
    def warning(self, message: str, *args, **kwargs):
        """记录WARNING级别日志"""
        self._logger.warning(message, *args, **kwargs)
    
    def error(self, message: str, *args, **kwargs):
        """记录ERROR级别日志"""
        self._logger.error(message, *args, **kwargs)
    
    def critical(self, message: str, *args, **kwargs):
        """记录CRITICAL级别日志"""
        self._logger.critical(message, *args, **kwargs)
    
    def exception(self, message: str, *args, **kwargs):
        """记录异常信息"""
        self._logger.exception(message, *args, **kwargs)


# 全局日志实例
_logger_instance: Optional[Logger] = None


def get_logger(config_path: str = "config/config.yaml") -> Logger:
    """
    获取日志管理器实例
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        Logger: 日志管理器实例
    """
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = Logger(config_path)
    return _logger_instance


def setup_logging(config_path: str = "config/config.yaml") -> logging.Logger:
    """
    设置日志系统并返回日志记录器
    
    Args:
        config_path: 配置文件路径
        
    Returns:
        logging.Logger: 配置好的日志记录器
    """
    logger_manager = get_logger(config_path)
    return logger_manager.get_logger()


# 便捷函数
def debug(message: str, *args, **kwargs):
    """记录DEBUG级别日志"""
    get_logger().debug(message, *args, **kwargs)


def info(message: str, *args, **kwargs):
    """记录INFO级别日志"""
    get_logger().info(message, *args, **kwargs)


def warning(message: str, *args, **kwargs):
    """记录WARNING级别日志"""
    get_logger().warning(message, *args, **kwargs)


def error(message: str, *args, **kwargs):
    """记录ERROR级别日志"""
    get_logger().error(message, *args, **kwargs)


def critical(message: str, *args, **kwargs):
    """记录CRITICAL级别日志"""
    get_logger().critical(message, *args, **kwargs)


def exception(message: str, *args, **kwargs):
    """记录异常信息"""
    get_logger().exception(message, *args, **kwargs)
