/**
 * 图纸参数提取与MSOP生成系统 - 文件上传模块
 */

document.addEventListener('DOMContentLoaded', function() {
    // 获取DOM元素
    const uploadArea = document.getElementById('upload-area');
    const fileInput = document.getElementById('file-input');
    const fileListSection = document.getElementById('file-list-section');
    const fileList = document.getElementById('file-list');
    const uploadProgressSection = document.getElementById('upload-progress-section');
    const progressList = document.getElementById('progress-list');
    const previewSection = document.getElementById('preview-section');
    const previewImage = document.getElementById('preview-image');
    const extractionResultSection = document.getElementById('extraction-result-section');
    
    // 按钮
    const clearAllBtn = document.getElementById('clear-all-btn');
    const uploadAllBtn = document.getElementById('upload-all-btn');
    const extractParamsBtn = document.getElementById('extract-params-btn');
    const viewDetailsBtn = document.getElementById('view-details-btn');
    const gotoParamsBtn = document.getElementById('goto-params-btn');
    
    // 存储待上传的文件
    let pendingFiles = [];
    let uploadedFiles = [];
    let currentFile = null;

    // 初始化：加载最近上传的文件
    loadRecentFiles();

    // 拖拽事件处理
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });

    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });

    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        
        const files = Array.from(e.dataTransfer.files);
        handleFiles(files);
    });

    // 文件选择事件
    fileInput.addEventListener('change', (e) => {
        const files = Array.from(e.target.files);
        handleFiles(files);
        // 重置input以便可以重复选择相同文件
        fileInput.value = '';
    });

    // 处理文件
    function handleFiles(files) {
        const validFiles = files.filter(file => {
            if (!Utils.isAllowedFileType(file.name)) {
                Utils.showToast(`不支持的文件类型: ${file.name}`, 'warning');
                return false;
            }
            if (file.size > 16 * 1024 * 1024) {
                Utils.showToast(`文件过大: ${file.name} (最大16MB)`, 'warning');
                return false;
            }
            return true;
        });

        if (validFiles.length === 0) return;

        pendingFiles = [...pendingFiles, ...validFiles];
        renderFileList();
        fileListSection.classList.remove('hidden');
    }

    // 渲染文件列表
    function renderFileList() {
        fileList.innerHTML = pendingFiles.map((file, index) => `
            <div class="file-item" data-index="${index}">
                <div class="file-icon">
                    <i class="fas fa-image"></i>
                </div>
                <div class="file-info">
                    <div class="file-name">${file.name}</div>
                    <div class="file-size">${Utils.formatFileSize(file.size)}</div>
                </div>
                <button class="btn btn-sm btn-danger" onclick="removeFile(${index})">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `).join('');
    }

    // 移除文件（全局函数供HTML调用）
    window.removeFile = function(index) {
        pendingFiles.splice(index, 1);
        renderFileList();
        
        if (pendingFiles.length === 0) {
            fileListSection.classList.add('hidden');
        }
    };

    // 清空所有文件
    clearAllBtn.addEventListener('click', () => {
        pendingFiles = [];
        fileListSection.classList.add('hidden');
        renderFileList();
    });

    // 上传所有文件
    uploadAllBtn.addEventListener('click', async () => {
        if (pendingFiles.length === 0) {
            Utils.showToast('请先选择文件', 'warning');
            return;
        }

        uploadProgressSection.classList.remove('hidden');
        progressList.innerHTML = '';
        
        const formData = new FormData();
        pendingFiles.forEach(file => {
            formData.append('files', file);
        });

        // 创建进度项
        const progressId = Utils.generateId();
        const progressItem = createProgressItem(progressId, '正在上传...');
        progressList.appendChild(progressItem);

        try {
            Utils.showLoading('正在上传文件...');
            
            const result = await Utils.apiRequest('/api/upload', {
                method: 'POST',
                body: formData
            });

            Utils.hideLoading();

            if (result.success) {
                updateProgress(progressId, 100, '上传成功', 'success');
                uploadedFiles = result.files;
                currentFile = result.files[0];
                
                Utils.showToast(`成功上传 ${result.files.length} 个文件`, 'success');
                
                // 显示预览
                showPreview(currentFile);
                
                // 清空待上传列表
                pendingFiles = [];
                fileListSection.classList.add('hidden');
                
                // 刷新最近文件列表
                loadRecentFiles();
            } else {
                updateProgress(progressId, 0, '上传失败', 'error');
                Utils.showToast(result.message || '上传失败', 'error');
            }
        } catch (error) {
            Utils.hideLoading();
            updateProgress(progressId, 0, '上传失败', 'error');
            Utils.showToast('上传失败: ' + error.message, 'error');
        }
    });

    // 创建进度项
    function createProgressItem(id, title) {
        const div = document.createElement('div');
        div.className = 'progress-item';
        div.id = `progress-${id}`;
        div.innerHTML = `
            <div class="progress-header">
                <span class="progress-title">${title}</span>
                <span class="progress-percentage">0%</span>
            </div>
            <div class="progress-bar">
                <div class="progress-fill" style="width: 0%"></div>
            </div>
        `;
        return div;
    }

    // 更新进度
    function updateProgress(id, percentage, title, status) {
        const item = document.getElementById(`progress-${id}`);
        if (!item) return;

        const fill = item.querySelector('.progress-fill');
        const percentageEl = item.querySelector('.progress-percentage');
        const titleEl = item.querySelector('.progress-title');

        fill.style.width = `${percentage}%`;
        percentageEl.textContent = `${percentage}%`;
        
        if (title) {
            titleEl.textContent = title;
        }

        if (status) {
            fill.classList.add(status);
        }
    }

    // 显示预览
    function showPreview(fileInfo) {
        previewSection.classList.remove('hidden');
        previewImage.src = `/api/preview/${fileInfo.filename}`;
        
        document.getElementById('preview-filename').textContent = fileInfo.original_filename;
        document.getElementById('preview-filesize').textContent = Utils.formatFileSize(fileInfo.size);
        document.getElementById('preview-uploadtime').textContent = new Date().toLocaleString();

        // 滚动到预览区域
        previewSection.scrollIntoView({ behavior: 'smooth' });
    }

    // 提取参数
    extractParamsBtn.addEventListener('click', async () => {
        if (!currentFile) {
            Utils.showToast('请先上传文件', 'warning');
            return;
        }

        try {
            Utils.showLoading('正在提取参数，请稍候...');

            const result = await Utils.apiRequest('/api/extract', {
                method: 'POST',
                body: JSON.stringify({ filename: currentFile.filename })
            });

            Utils.hideLoading();

            if (result.success) {
                // 显示结果
                showExtractionResult(result.data);
                
                // 保存到sessionStorage
                Utils.setSessionData('currentParameters', result.data.extracted_params);
                Utils.setSessionData('currentFile', currentFile);
                Utils.setSessionData('extractionData', result.data);
                
                Utils.showToast('参数提取成功！', 'success');
            } else {
                Utils.showToast(result.message || '参数提取失败', 'error');
            }
        } catch (error) {
            Utils.hideLoading();
            Utils.showToast('参数提取失败: ' + error.message, 'error');
        }
    });

    // 显示提取结果
    function showExtractionResult(data) {
        extractionResultSection.classList.remove('hidden');
        
        const params = data.extracted_params;
        const rawParams = data.raw_parameters || [];
        const ocrStats = data.ocr_stats || {};
        
        // 统计参数数量
        let paramCount = 0;
        if (params.dimensions) paramCount += Object.keys(params.dimensions).length;
        if (params.tolerances) paramCount += params.tolerances.length;
        if (params.other_params) paramCount += params.other_params.length;
        if (params.material) paramCount++;
        if (params.surface_finish) paramCount++;
        
        document.getElementById('extracted-count').textContent = paramCount;
        document.getElementById('confidence-score').textContent = 
            `${(ocrStats.average_confidence || 0).toFixed(1)}%`;
        document.getElementById('process-time').textContent = 
            `${(ocrStats.processing_time || 0).toFixed(1)}s`;

        // 滚动到结果区域
        extractionResultSection.scrollIntoView({ behavior: 'smooth' });
    }

    // 查看详情
    viewDetailsBtn.addEventListener('click', () => {
        const extractionData = Utils.getSessionData('extractionData');
        if (extractionData && extractionData.ocr_text) {
            // 显示OCR文本
            const ocrSection = document.getElementById('ocr-text-section');
            const ocrDisplay = document.getElementById('ocr-text-display');
            if (ocrSection && ocrDisplay) {
                ocrDisplay.textContent = extractionData.ocr_text;
                ocrSection.classList.remove('hidden');
                ocrSection.scrollIntoView({ behavior: 'smooth' });
            }
        }
    });

    // 跳转到参数编辑
    gotoParamsBtn.addEventListener('click', () => {
        window.location.href = '/parameters';
    });

    // 加载最近上传的文件
    async function loadRecentFiles() {
        try {
            const result = await Utils.apiRequest('/api/files?type=upload');
            
            if (result.success && result.data.length > 0) {
                const recentFilesList = document.getElementById('recent-files-list');
                
                let html = '';
                result.data.slice(0, 5).forEach(file => {
                    html += `
                        <div class="history-item" data-filename="${file.filename}">
                            <div class="history-icon">
                                <i class="fas fa-image"></i>
                            </div>
                            <div class="history-info">
                                <h4>${file.filename}</h4>
                                <p>${Utils.formatFileSize(file.size)} · ${Utils.formatDate(file.modified_at)}</p>
                            </div>
                            <div class="history-actions">
                                <button class="btn btn-sm btn-primary" onclick="selectRecentFile('${file.filename}', '${file.original_filename || file.filename}', ${file.size})">
                                    <i class="fas fa-check"></i> 选择
                                </button>
                            </div>
                        </div>
                    `;
                });
                
                recentFilesList.innerHTML = html;
                
                // 添加点击事件
                recentFilesList.querySelectorAll('.history-item').forEach(item => {
                    item.addEventListener('click', (e) => {
                        if (!e.target.closest('button')) {
                            const filename = item.dataset.filename;
                            selectRecentFile(filename, filename, 0);
                        }
                    });
                });
            }
        } catch (error) {
            console.error('加载最近文件失败:', error);
        }
    }

    // 选择最近文件（全局函数）
    window.selectRecentFile = async function(filename, originalFilename, size) {
        currentFile = {
            filename: filename,
            original_filename: originalFilename || filename,
            size: size
        };
        
        showPreview(currentFile);
        Utils.showToast('已选择文件: ' + originalFilename, 'success');
    };
});
