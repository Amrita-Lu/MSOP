"""
图纸参数提取与MSOP自动生成系统
主应用入口
"""

import os
import sys
import uuid
from pathlib import Path
from datetime import datetime

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from flask import Flask, render_template, request, jsonify, send_file, session
from flask_cors import CORS
from werkzeug.utils import secure_filename
import yaml

from src.utils.logger import setup_logging, info, error, exception
from src.core.ocr_engine import get_ocr_engine, OCRError
from src.core.parameter_parser import ParameterParser
from src.services.msop_generator import MSOPGenerator, MSOPData, ParameterTableRow, OperationStep

# 加载配置
def load_config():
    """加载应用配置"""
    config_path = project_root / "config" / "config.yaml"
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except Exception as e:
        print(f"加载配置文件失败: {e}")
        return {}

# 创建Flask应用
def create_app():
    """创建并配置Flask应用"""
    app = Flask(__name__, 
                template_folder='templates',
                static_folder='static')
    
    # 加载配置
    config = load_config()
    app_config = config.get('app', {})
    
    # 应用配置
    app.config['SECRET_KEY'] = app_config.get('secret_key', 'dev-secret-key')
    app.config['DEBUG'] = app_config.get('debug', False)
    app.config['MAX_CONTENT_LENGTH'] = config.get('upload', {}).get('max_size', 16 * 1024 * 1024)
    
    # 确保上传和输出目录存在
    upload_folder = project_root / config.get('upload', {}).get('folder', 'uploads')
    output_folder = project_root / config.get('output', {}).get('folder', 'outputs')
    upload_folder.mkdir(exist_ok=True)
    output_folder.mkdir(exist_ok=True)
    
    app.config['UPLOAD_FOLDER'] = str(upload_folder)
    app.config['OUTPUT_FOLDER'] = str(output_folder)
    app.config['ALLOWED_EXTENSIONS'] = set(
        ext.lstrip('.') 
        for ext in config.get('upload', {}).get('allowed_extensions', ['.jpg', '.png'])
    )
    
    # 启用CORS
    CORS(app, resources={
        r"/api/*": {
            "origins": "*",
            "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": ["Content-Type", "Authorization"]
        }
    })
    
    return app, config

# 初始化应用
app, config = create_app()

# 设置日志
logger = setup_logging()
info("应用启动中...")
info(f"应用名称: {config.get('app', {}).get('name', 'MSOP')}")
info(f"版本: {config.get('app', {}).get('version', '1.0.0')}")

# 初始化OCR引擎和参数解析器
try:
    ocr_engine = get_ocr_engine(
        lang=config.get('tesseract', {}).get('lang', 'chi_sim+eng'),
        enable_preprocessing=True,
        min_confidence=30.0
    )
    info("OCR引擎初始化成功")
except Exception as e:
    error(f"OCR引擎初始化失败: {e}")
    ocr_engine = None

# 初始化参数解析器
param_parser = ParameterParser("config/parsing_rules.yaml")
info("参数解析器初始化成功")


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def generate_unique_filename(original_filename):
    """生成唯一的文件名"""
    ext = Path(original_filename).suffix
    unique_id = str(uuid.uuid4())[:8]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{timestamp}_{unique_id}{ext}"


# ========== 页面路由 ==========

@app.route('/')
def index():
    """首页/上传页面"""
    return render_template('index.html')


@app.route('/parameters')
def parameters_page():
    """参数编辑页面"""
    return render_template('parameters.html')


@app.route('/download')
def download_page():
    """MSOP下载页面"""
    return render_template('download.html')


# ========== API路由 ==========

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({
        'status': 'healthy',
        'version': config.get('app', {}).get('version', '1.0.0'),
        'ocr_engine': 'initialized' if ocr_engine and ocr_engine.is_initialized else 'not_initialized'
    })


@app.route('/api/rules', methods=['GET'])
def get_rules():
    """获取解析规则接口"""
    try:
        rules_summary = param_parser.get_rules_summary()
        return jsonify({
            'success': True,
            'data': rules_summary
        })
    except Exception as e:
        exception("获取解析规则失败")
        return jsonify({
            'success': False,
            'message': f'获取解析规则失败: {str(e)}'
        }), 500


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """处理文件上传（支持单文件和批量上传）"""
    try:
        # 检查是否有文件
        if 'files' not in request.files and 'file' not in request.files:
            error("上传请求中没有文件")
            return jsonify({'success': False, 'message': '没有文件被上传'}), 400
        
        # 获取文件列表
        files = request.files.getlist('files') if 'files' in request.files else [request.files['file']]
        
        uploaded_files = []
        failed_files = []
        
        for file in files:
            if file.filename == '':
                continue
            
            if file and allowed_file(file.filename):
                # 生成唯一文件名
                original_filename = secure_filename(file.filename)
                unique_filename = generate_unique_filename(original_filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                file.save(filepath)
                
                # 获取文件信息
                file_size = os.path.getsize(filepath)
                
                uploaded_files.append({
                    'original_filename': original_filename,
                    'filename': unique_filename,
                    'filepath': filepath,
                    'size': file_size
                })
                info(f"文件上传成功: {original_filename} -> {unique_filename}")
            else:
                failed_files.append({
                    'filename': file.filename,
                    'reason': '不支持的文件类型'
                })
                error(f"不支持的文件类型: {file.filename}")
        
        if not uploaded_files and failed_files:
            return jsonify({
                'success': False,
                'message': '所有文件上传失败',
                'failed_files': failed_files
            }), 400
        
        return jsonify({
            'success': True,
            'message': f'成功上传 {len(uploaded_files)} 个文件',
            'files': uploaded_files,
            'failed_files': failed_files
        })
            
    except Exception as e:
        exception("文件上传处理失败")
        return jsonify({
            'success': False,
            'message': f'文件上传失败: {str(e)}'
        }), 500


@app.route('/api/extract', methods=['POST'])
def extract_parameters():
    """参数提取接口"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '请求数据为空'}), 400
        
        filename = data.get('filename')
        if not filename:
            error("缺少文件名参数")
            return jsonify({'success': False, 'message': '缺少文件名参数'}), 400
        
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if not os.path.exists(filepath):
            error(f"文件不存在: {filename}")
            return jsonify({'success': False, 'message': '文件不存在'}), 404
        
        # 检查OCR引擎是否可用
        if not ocr_engine or not ocr_engine.is_initialized:
            return jsonify({
                'success': False,
                'message': 'OCR引擎未初始化，无法提取参数'
            }), 500
        
        info(f"开始提取参数: {filename}")
        
        # 执行OCR识别
        try:
            ocr_result = ocr_engine.recognize_full_image(filepath)
            recognized_text = ocr_result.full_text
            info(f"OCR识别完成: {ocr_result.region_count} 个文本区域")
        except OCRError as e:
            error(f"OCR识别失败: {e}")
            return jsonify({
                'success': False,
                'message': f'OCR识别失败: {str(e)}'
            }), 500
        
        # 解析参数
        parse_result = param_parser.parse(recognized_text)
        parameters = parse_result.get('parameters', [])
        
        # 转换参数格式
        extracted_params = {
            'part_number': '',
            'part_name': '',
            'material': '',
            'dimensions': {},
            'tolerances': [],
            'surface_finish': '',
            'other_params': []
        }
        
        for param in parameters:
            param_type = param.get('parameter_type', '')
            param_name = param.get('name', '')
            param_value = param.get('value', '')
            
            if param_type == 'material':
                extracted_params['material'] = str(param_value)
            elif param_type == 'roughness':
                extracted_params['surface_finish'] = f"Ra {param_value}"
            elif param_type == 'dimension':
                extracted_params['dimensions'][param_name] = str(param_value)
            elif param_type == 'tolerance':
                extracted_params['tolerances'].append(str(param_value))
            else:
                extracted_params['other_params'].append({
                    'name': param_name,
                    'value': param_value,
                    'type': param_type
                })
        
        info(f"参数提取完成: {filename}, 共 {len(parameters)} 个参数")
        
        return jsonify({
            'success': True,
            'message': '参数提取成功',
            'data': {
                'extracted_params': extracted_params,
                'raw_parameters': parameters,
                'ocr_text': recognized_text,
                'ocr_stats': {
                    'region_count': ocr_result.region_count,
                    'average_confidence': ocr_result.average_confidence,
                    'processing_time': ocr_result.processing_time
                }
            }
        })
        
    except Exception as e:
        exception("参数提取失败")
        return jsonify({
            'success': False,
            'message': f'参数提取失败: {str(e)}'
        }), 500


@app.route('/api/extract/batch', methods=['POST'])
def extract_parameters_batch():
    """批量参数提取接口"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '请求数据为空'}), 400
        
        filenames = data.get('filenames', [])
        if not filenames:
            return jsonify({'success': False, 'message': '缺少文件名列表'}), 400
        
        results = []
        for filename in filenames:
            # 调用单个文件提取逻辑
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            if not os.path.exists(filepath):
                results.append({
                    'filename': filename,
                    'success': False,
                    'message': '文件不存在'
                })
                continue
            
            try:
                # 执行OCR和参数提取
                if ocr_engine and ocr_engine.is_initialized:
                    ocr_result = ocr_engine.recognize_full_image(filepath)
                    parse_result = param_parser.parse(ocr_result.full_text)
                    
                    results.append({
                        'filename': filename,
                        'success': True,
                        'parameters': parse_result.get('parameters', []),
                        'ocr_stats': {
                            'region_count': ocr_result.region_count,
                            'average_confidence': ocr_result.average_confidence
                        }
                    })
                else:
                    results.append({
                        'filename': filename,
                        'success': False,
                        'message': 'OCR引擎未初始化'
                    })
            except Exception as e:
                results.append({
                    'filename': filename,
                    'success': False,
                    'message': str(e)
                })
        
        return jsonify({
            'success': True,
            'message': f'批量提取完成，成功 {sum(1 for r in results if r["success"])} 个',
            'results': results
        })
        
    except Exception as e:
        exception("批量参数提取失败")
        return jsonify({
            'success': False,
            'message': f'批量参数提取失败: {str(e)}'
        }), 500


@app.route('/api/generate', methods=['POST'])
def generate_msop():
    """生成MSOP文档接口"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'message': '请求数据为空'}), 400
        
        params = data.get('parameters')
        if not params:
            error("缺少参数数据")
            return jsonify({'success': False, 'message': '缺少参数数据'}), 400
        
        info("开始生成MSOP文档")
        
        # 创建MSOP数据
        msop_data = MSOPData(
            title=params.get('title', '制造标准操作程序'),
            product_name=params.get('part_name', ''),
            product_code=params.get('part_number', ''),
            version=params.get('version', '1.0'),
            author=params.get('author', ''),
            date=params.get('date', datetime.now().strftime('%Y-%m-%d'))
        )
        
        # 添加参数表格
        dimensions = params.get('dimensions', {})
        for key, value in dimensions.items():
            msop_data.parameters.append(ParameterTableRow(
                parameter_name=key,
                parameter_value=str(value),
                unit='mm',
                description='尺寸参数'
            ))
        
        # 添加材料参数
        if params.get('material'):
            msop_data.parameters.append(ParameterTableRow(
                parameter_name='材料',
                parameter_value=params['material'],
                description='材料规格'
            ))
        
        # 添加表面粗糙度
        if params.get('surface_finish'):
            msop_data.parameters.append(ParameterTableRow(
                parameter_name='表面粗糙度',
                parameter_value=params['surface_finish'],
                description='表面处理要求'
            ))
        
        # 添加公差参数
        tolerances = params.get('tolerances', [])
        for i, tolerance in enumerate(tolerances):
            msop_data.parameters.append(ParameterTableRow(
                parameter_name=f'公差 {i+1}',
                parameter_value=str(tolerance),
                description='尺寸公差'
            ))
        
        # 生成文档
        output_filename = f"MSOP_{params.get('part_number', 'unknown')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.docx"
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], output_filename)
        
        generator = MSOPGenerator()
        generator.create_blank_document()
        generator.generate_from_data(msop_data)
        generator.save(output_path)
        
        info(f"MSOP文档生成完成: {output_filename}")
        
        return jsonify({
            'success': True,
            'message': 'MSOP文档生成成功',
            'filename': output_filename,
            'download_url': f'/api/download/{output_filename}'
        })
        
    except Exception as e:
        exception("MSOP文档生成失败")
        return jsonify({
            'success': False,
            'message': f'MSOP文档生成失败: {str(e)}'
        }), 500


@app.route('/api/download/<filename>')
def download_file(filename):
    """文件下载接口"""
    try:
        # 安全检查：防止目录遍历攻击
        safe_filename = secure_filename(filename)
        filepath = os.path.join(app.config['OUTPUT_FOLDER'], safe_filename)
        
        # 确保文件在输出目录内
        real_filepath = os.path.realpath(filepath)
        real_output_folder = os.path.realpath(app.config['OUTPUT_FOLDER'])
        
        if not real_filepath.startswith(real_output_folder):
            error(f"非法的文件路径: {filename}")
            return jsonify({'success': False, 'message': '非法的文件路径'}), 403
        
        if not os.path.exists(filepath):
            error(f"下载文件不存在: {filename}")
            return jsonify({'success': False, 'message': '文件不存在'}), 404
        
        info(f"文件下载: {filename}")
        return send_file(filepath, as_attachment=True, download_name=filename)
        
    except Exception as e:
        exception("文件下载失败")
        return jsonify({
            'success': False,
            'message': f'文件下载失败: {str(e)}'
        }), 500


@app.route('/api/files', methods=['GET'])
def list_files():
    """获取文件列表接口"""
    try:
        file_type = request.args.get('type', 'upload')  # 'upload' 或 'output'
        
        if file_type == 'upload':
            folder = app.config['UPLOAD_FOLDER']
        else:
            folder = app.config['OUTPUT_FOLDER']
        
        files = []
        for filename in os.listdir(folder):
            filepath = os.path.join(folder, filename)
            if os.path.isfile(filepath):
                stat = os.stat(filepath)
                files.append({
                    'filename': filename,
                    'size': stat.st_size,
                    'created_at': datetime.fromtimestamp(stat.st_ctime).isoformat(),
                    'modified_at': datetime.fromtimestamp(stat.st_mtime).isoformat()
                })
        
        # 按修改时间排序
        files.sort(key=lambda x: x['modified_at'], reverse=True)
        
        return jsonify({
            'success': True,
            'data': files
        })
        
    except Exception as e:
        exception("获取文件列表失败")
        return jsonify({
            'success': False,
            'message': f'获取文件列表失败: {str(e)}'
        }), 500


@app.route('/api/preview/<filename>')
def preview_file(filename):
    """预览文件接口（返回图片预览）"""
    try:
        safe_filename = secure_filename(filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], safe_filename)
        
        if not os.path.exists(filepath):
            return jsonify({'success': False, 'message': '文件不存在'}), 404
        
        # 返回图片文件
        return send_file(filepath)
        
    except Exception as e:
        exception("文件预览失败")
        return jsonify({
            'success': False,
            'message': f'文件预览失败: {str(e)}'
        }), 500


# ========== 错误处理 ==========

@app.errorhandler(404)
def not_found(error):
    """404错误处理"""
    if request.path.startswith('/api/'):
        return jsonify({'success': False, 'message': 'API接口未找到'}), 404
    return render_template('index.html')


@app.errorhandler(500)
def internal_error(error):
    """500错误处理"""
    exception("服务器内部错误")
    return jsonify({'success': False, 'message': '服务器内部错误'}), 500


@app.errorhandler(413)
def too_large(error):
    """文件过大错误处理"""
    return jsonify({
        'success': False,
        'message': f'文件大小超过限制（最大 {app.config["MAX_CONTENT_LENGTH"] // 1024 // 1024}MB）'
    }), 413


# 启动应用
if __name__ == '__main__':
    app_config = config.get('app', {})
    host = '0.0.0.0'
    port = 5000
    debug = app_config.get('debug', False)
    
    info(f"应用启动完成，监听地址: {host}:{port}")
    app.run(host=host, port=port, debug=debug)
