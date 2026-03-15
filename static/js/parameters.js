/**
 * 图纸参数提取与MSOP生成系统 - 参数编辑模块
 */

document.addEventListener('DOMContentLoaded', function() {
    // 获取DOM元素
    const sourceSection = document.getElementById('source-section');
    const fileSelectSection = document.getElementById('file-select-section');
    const parametersFormSection = document.getElementById('parameters-form-section');
    const fileSelectList = document.getElementById('file-select-list');
    
    // 数据来源卡片
    const fromUploadCard = document.getElementById('from-upload');
    const fromScratchCard = document.getElementById('from-scratch');
    const backToSourceBtn = document.getElementById('back-to-source');
    
    // 参数列表容器
    const dimensionsList = document.getElementById('dimensions-list');
    const tolerancesList = document.getElementById('tolerances-list');
    const otherParamsList = document.getElementById('other-params-list');
    const stepsList = document.getElementById('steps-list');
    const precautionsList = document.getElementById('precautions-list');
    
    // 添加按钮
    const addDimensionBtn = document.getElementById('add-dimension-btn');
    const addToleranceBtn = document.getElementById('add-tolerance-btn');
    const addOtherParamBtn = document.getElementById('add-other-param-btn');
    const addStepBtn = document.getElementById('add-step-btn');
    const addPrecautionBtn = document.getElementById('add-precaution-btn');
    
    // 操作按钮
    const resetParamsBtn = document.getElementById('reset-params-btn');
    const saveDraftBtn = document.getElementById('save-draft-btn');
    const generateMsopBtn = document.getElementById('generate-msop-btn');
    
    // 模态框
    const confirmModal = document.getElementById('confirm-modal');
    const modalClose = document.getElementById('modal-close');
    const confirmCancel = document.getElementById('confirm-cancel');
    const confirmOk = document.getElementById('confirm-ok');
    const confirmMessage = document.getElementById('confirm-message');
    
    // 当前参数数据
    let currentParams = {
        part_number: '',
        part_name: '',
        version: '1.0',
        author: '',
        date: new Date().toISOString().split('T')[0],
        title: '制造标准操作程序',
        material: '',
        surface_finish: '',
        dimensions: {},
        tolerances: [],
        other_params: [],
        operation_steps: [],
        precautions: []
    };
    
    // 初始化
    init();
    
    function init() {
        // 检查是否有从上传页面传递的数据
        const savedParams = Utils.getSessionData('currentParameters');
        const savedFile = Utils.getSessionData('currentFile');
        
        if (savedParams) {
            // 有提取的参数，直接显示表单
            currentParams = { ...currentParams, ...savedParams };
            populateForm();
            showParametersForm();
        } else if (savedFile) {
            // 有文件但没有提取参数，显示数据来源选择
            showSourceSelection();
        } else {
            // 什么都没有，显示数据来源选择
            showSourceSelection();
        }
        
        // 设置日期默认值
        const dateInput = document.getElementById('date');
        if (dateInput && !dateInput.value) {
            dateInput.value = currentParams.date;
        }
    }
    
    // 显示数据来源选择
    function showSourceSelection() {
        sourceSection.classList.remove('hidden');
        fileSelectSection.classList.add('hidden');
        parametersFormSection.classList.add('hidden');
    }
    
    // 显示文件选择
    function showFileSelect() {
        sourceSection.classList.add('hidden');
        fileSelectSection.classList.remove('hidden');
        parametersFormSection.classList.add('hidden');
        loadFileList();
    }
    
    // 显示参数表单
    function showParametersForm() {
        sourceSection.classList.add('hidden');
        fileSelectSection.classList.add('hidden');
        parametersFormSection.classList.remove('hidden');
        
        // 渲染动态列表
        renderDimensionsList();
        renderTolerancesList();
        renderOtherParamsList();
        renderStepsList();
        renderPrecautionsList();
    }
    
    // 数据来源选择事件
    fromUploadCard.addEventListener('click', () => {
        showFileSelect();
    });
    
    fromScratchCard.addEventListener('click', () => {
        // 清空参数，从头开始
        currentParams = {
            part_number: '',
            part_name: '',
            version: '1.0',
            author: '',
            date: new Date().toISOString().split('T')[0],
            title: '制造标准操作程序',
            material: '',
            surface_finish: '',
            dimensions: {},
            tolerances: [],
            other_params: [],
            operation_steps: [],
            precautions: []
        };
        populateForm();
        showParametersForm();
    });
    
    // 返回数据来源选择
    backToSourceBtn.addEventListener('click', () => {
        showSourceSelection();
    });
    
    // 加载文件列表
    async function loadFileList() {
        try {
            const result = await Utils.apiRequest('/api/files?type=upload');
            
            if (result.success && result.data.length > 0) {
                fileSelectList.innerHTML = result.data.map(file => `
                    <div class="file-item" data-filename="${file.filename}">
                        <div class="file-icon">
                            <i class="fas fa-image"></i>
                        </div>
                        <div class="file-info">
                            <div class="file-name">${file.filename}</div>
                            <div class="file-size">${Utils.formatFileSize(file.size)} · ${Utils.formatDate(file.modified_at)}</div>
                        </div>
                        <button class="btn btn-primary btn-sm select-file-btn" data-filename="${file.filename}">
                            <i class="fas fa-magic"></i> 提取参数
                        </button>
                    </div>
                `).join('');
                
                // 绑定选择文件事件
                fileSelectList.querySelectorAll('.select-file-btn').forEach(btn => {
                    btn.addEventListener('click', async (e) => {
                        e.stopPropagation();
                        const filename = btn.dataset.filename;
                        await extractFromFile(filename);
                    });
                });
                
                // 点击整行也可以选择
                fileSelectList.querySelectorAll('.file-item').forEach(item => {
                    item.addEventListener('click', (e) => {
                        if (!e.target.closest('button')) {
                            const filename = item.dataset.filename;
                            extractFromFile(filename);
                        }
                    });
                });
            } else {
                fileSelectList.innerHTML = `
                    <div class="empty-state">
                        <i class="fas fa-inbox"></i>
                        <p>暂无上传的文件</p>
                        <a href="/" class="btn btn-primary">
                            <i class="fas fa-upload"></i> 去上传
                        </a>
                    </div>
                `;
            }
        } catch (error) {
            Utils.showToast('加载文件列表失败: ' + error.message, 'error');
        }
    }
    
    // 从文件提取参数
    async function extractFromFile(filename) {
        try {
            Utils.showLoading('正在提取参数，请稍候...');
            
            const result = await Utils.apiRequest('/api/extract', {
                method: 'POST',
                body: JSON.stringify({ filename: filename })
            });
            
            Utils.hideLoading();
            
            if (result.success) {
                // 合并提取的参数
                const extracted = result.data.extracted_params;
                currentParams = {
                    ...currentParams,
                    ...extracted,
                    dimensions: { ...currentParams.dimensions, ...extracted.dimensions },
                    tolerances: [...currentParams.tolerances, ...extracted.tolerances],
                    other_params: [...currentParams.other_params, ...(extracted.other_params || [])]
                };
                
                populateForm();
                showParametersForm();
                Utils.showToast('参数提取成功！', 'success');
            } else {
                Utils.showToast(result.message || '参数提取失败', 'error');
            }
        } catch (error) {
            Utils.hideLoading();
            Utils.showToast('参数提取失败: ' + error.message, 'error');
        }
    }
    
    // 填充表单
    function populateForm() {
        document.getElementById('part-number').value = currentParams.part_number || '';
        document.getElementById('part-name').value = currentParams.part_name || '';
        document.getElementById('version').value = currentParams.version || '1.0';
        document.getElementById('author').value = currentParams.author || '';
        document.getElementById('date').value = currentParams.date || '';
        document.getElementById('title').value = currentParams.title || '制造标准操作程序';
        document.getElementById('material').value = currentParams.material || '';
        document.getElementById('surface-finish').value = currentParams.surface_finish || '';
    }
    
    // 从表单收集数据
    function collectFormData() {
        return {
            ...currentParams,
            part_number: document.getElementById('part-number').value,
            part_name: document.getElementById('part-name').value,
            version: document.getElementById('version').value,
            author: document.getElementById('author').value,
            date: document.getElementById('date').value,
            title: document.getElementById('title').value,
            material: document.getElementById('material').value,
            surface_finish: document.getElementById('surface-finish').value
        };
    }
    
    // ========== 尺寸参数管理 ==========
    addDimensionBtn.addEventListener('click', () => {
        const key = prompt('请输入尺寸名称（如：长度、宽度）：');
        if (key && key.trim()) {
            const value = prompt('请输入尺寸值：') || '';
            currentParams.dimensions[key.trim()] = value;
            renderDimensionsList();
        }
    });
    
    function renderDimensionsList() {
        const dimensions = currentParams.dimensions || {};
        const keys = Object.keys(dimensions);
        
        if (keys.length === 0) {
            dimensionsList.innerHTML = `
                <div class="empty-dimensions">
                    <p>暂无尺寸参数，点击上方按钮添加</p>
                </div>
            `;
            return;
        }
        
        dimensionsList.innerHTML = keys.map((key, index) => `
            <div class="dimension-item" data-key="${key}">
                <input type="text" class="form-control dimension-key" value="${key}" placeholder="名称" readonly>
                <input type="text" class="form-control dimension-value" value="${dimensions[key]}" placeholder="值">
                <button class="btn btn-sm btn-danger" onclick="removeDimension('${key}')">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `).join('');
        
        // 绑定值变更事件
        dimensionsList.querySelectorAll('.dimension-value').forEach(input => {
            input.addEventListener('change', (e) => {
                const key = e.target.closest('.dimension-item').dataset.key;
                currentParams.dimensions[key] = e.target.value;
            });
        });
    }
    
    window.removeDimension = function(key) {
        delete currentParams.dimensions[key];
        renderDimensionsList();
    };
    
    // ========== 公差管理 ==========
    addToleranceBtn.addEventListener('click', () => {
        const value = prompt('请输入公差值：');
        if (value && value.trim()) {
            currentParams.tolerances.push(value.trim());
            renderTolerancesList();
        }
    });
    
    function renderTolerancesList() {
        const tolerances = currentParams.tolerances || [];
        
        if (tolerances.length === 0) {
            tolerancesList.innerHTML = `
                <div class="empty-tolerances">
                    <p>暂无公差要求，点击上方按钮添加</p>
                </div>
            `;
            return;
        }
        
        tolerancesList.innerHTML = tolerances.map((tolerance, index) => `
            <div class="tolerance-item" data-index="${index}">
                <input type="text" class="form-control tolerance-value" value="${tolerance}" placeholder="公差值">
                <button class="btn btn-sm btn-danger" onclick="removeTolerance(${index})">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `).join('');
        
        // 绑定值变更事件
        tolerancesList.querySelectorAll('.tolerance-value').forEach((input, index) => {
            input.addEventListener('change', (e) => {
                currentParams.tolerances[index] = e.target.value;
            });
        });
    }
    
    window.removeTolerance = function(index) {
        currentParams.tolerances.splice(index, 1);
        renderTolerancesList();
    };
    
    // ========== 其他参数管理 ==========
    addOtherParamBtn.addEventListener('click', () => {
        const name = prompt('请输入参数名称：');
        if (name && name.trim()) {
            const value = prompt('请输入参数值：') || '';
            currentParams.other_params.push({
                name: name.trim(),
                value: value,
                type: 'other'
            });
            renderOtherParamsList();
        }
    });
    
    function renderOtherParamsList() {
        const params = currentParams.other_params || [];
        
        if (params.length === 0) {
            otherParamsList.innerHTML = '';
            return;
        }
        
        otherParamsList.innerHTML = params.map((param, index) => `
            <div class="other-param-item" data-index="${index}">
                <input type="text" class="form-control" value="${param.name}" placeholder="名称" readonly>
                <input type="text" class="form-control other-param-value" value="${param.value}" placeholder="值">
                <button class="btn btn-sm btn-danger" onclick="removeOtherParam(${index})">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `).join('');
        
        // 绑定值变更事件
        otherParamsList.querySelectorAll('.other-param-value').forEach((input, index) => {
            input.addEventListener('change', (e) => {
                currentParams.other_params[index].value = e.target.value;
            });
        });
    }
    
    window.removeOtherParam = function(index) {
        currentParams.other_params.splice(index, 1);
        renderOtherParamsList();
    };
    
    // ========== 操作步骤管理 ==========
    addStepBtn.addEventListener('click', () => {
        const description = prompt('请输入操作步骤描述：');
        if (description && description.trim()) {
            currentParams.operation_steps.push({
                step_number: currentParams.operation_steps.length + 1,
                description: description.trim(),
                notes: ''
            });
            renderStepsList();
        }
    });
    
    function renderStepsList() {
        const steps = currentParams.operation_steps || [];
        
        if (steps.length === 0) {
            stepsList.innerHTML = `
                <div class="empty-steps">
                    <p>暂无操作步骤，点击上方按钮添加</p>
                </div>
            `;
            return;
        }
        
        stepsList.innerHTML = steps.map((step, index) => `
            <div class="step-item" data-index="${index}">
                <div class="step-number">${index + 1}</div>
                <input type="text" class="form-control step-description" value="${step.description}" placeholder="操作描述">
                <input type="text" class="form-control step-notes" value="${step.notes || ''}" placeholder="注意事项（可选）">
                <button class="btn btn-sm btn-danger" onclick="removeStep(${index})">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `).join('');
        
        // 绑定值变更事件
        stepsList.querySelectorAll('.step-description').forEach((input, index) => {
            input.addEventListener('change', (e) => {
                currentParams.operation_steps[index].description = e.target.value;
            });
        });
        
        stepsList.querySelectorAll('.step-notes').forEach((input, index) => {
            input.addEventListener('change', (e) => {
                currentParams.operation_steps[index].notes = e.target.value;
            });
        });
    }
    
    window.removeStep = function(index) {
        currentParams.operation_steps.splice(index, 1);
        // 重新编号
        currentParams.operation_steps.forEach((step, i) => {
            step.step_number = i + 1;
        });
        renderStepsList();
    };
    
    // ========== 注意事项管理 ==========
    addPrecautionBtn.addEventListener('click', () => {
        const text = prompt('请输入注意事项：');
        if (text && text.trim()) {
            currentParams.precautions.push(text.trim());
            renderPrecautionsList();
        }
    });
    
    function renderPrecautionsList() {
        const precautions = currentParams.precautions || [];
        
        if (precautions.length === 0) {
            precautionsList.innerHTML = '';
            return;
        }
        
        precautionsList.innerHTML = precautions.map((precaution, index) => `
            <div class="precaution-item" data-index="${index}">
                <input type="text" class="form-control precaution-value" value="${precaution}" placeholder="注意事项">
                <button class="btn btn-sm btn-danger" onclick="removePrecaution(${index})">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `).join('');
        
        // 绑定值变更事件
        precautionsList.querySelectorAll('.precaution-value').forEach((input, index) => {
            input.addEventListener('change', (e) => {
                currentParams.precautions[index] = e.target.value;
            });
        });
    }
    
    window.removePrecaution = function(index) {
        currentParams.precautions.splice(index, 1);
        renderPrecautionsList();
    };
    
    // ========== 操作按钮事件 ==========
    
    // 重置参数
    resetParamsBtn.addEventListener('click', () => {
        showConfirm('确定要重置所有参数吗？此操作不可恢复。', () => {
            currentParams = {
                part_number: '',
                part_name: '',
                version: '1.0',
                author: '',
                date: new Date().toISOString().split('T')[0],
                title: '制造标准操作程序',
                material: '',
                surface_finish: '',
                dimensions: {},
                tolerances: [],
                other_params: [],
                operation_steps: [],
                precautions: []
            };
            populateForm();
            renderDimensionsList();
            renderTolerancesList();
            renderOtherParamsList();
            renderStepsList();
            renderPrecautionsList();
            Utils.showToast('参数已重置', 'success');
        });
    });
    
    // 保存草稿
    saveDraftBtn.addEventListener('click', () => {
        currentParams = collectFormData();
        Utils.setSessionData('currentParameters', currentParams);
        Utils.showToast('草稿已保存', 'success');
    });
    
    // 生成MSOP
    generateMsopBtn.addEventListener('click', async () => {
        // 收集表单数据
        currentParams = collectFormData();
        
        // 验证必填项
        if (!currentParams.part_number.trim()) {
            Utils.showToast('请输入零件编号', 'warning');
            document.getElementById('part-number').focus();
            return;
        }
        
        if (!currentParams.part_name.trim()) {
            Utils.showToast('请输入零件名称', 'warning');
            document.getElementById('part-name').focus();
            return;
        }
        
        try {
            Utils.showLoading('正在生成MSOP文档...');
            
            const result = await Utils.apiRequest('/api/generate', {
                method: 'POST',
                body: JSON.stringify({ parameters: currentParams })
            });
            
            Utils.hideLoading();
            
            if (result.success) {
                // 保存生成的文档信息
                Utils.setSessionData('lastGeneratedMSOP', {
                    filename: result.filename,
                    partNumber: currentParams.part_number,
                    partName: currentParams.part_name,
                    version: currentParams.version
                });
                
                // 保存当前参数
                Utils.setSessionData('currentParameters', currentParams);
                
                Utils.showToast('MSOP文档生成成功！', 'success');
                
                // 跳转到下载页面
                setTimeout(() => {
                    window.location.href = `/download?file=${encodeURIComponent(result.filename)}&partNumber=${encodeURIComponent(currentParams.part_number)}&partName=${encodeURIComponent(currentParams.part_name)}&version=${encodeURIComponent(currentParams.version)}`;
                }, 500);
            } else {
                Utils.showToast(result.message || '文档生成失败', 'error');
            }
        } catch (error) {
            Utils.hideLoading();
            Utils.showToast('文档生成失败: ' + error.message, 'error');
        }
    });
    
    // ========== 模态框功能 ==========
    function showConfirm(message, onConfirm) {
        confirmMessage.textContent = message;
        confirmModal.classList.remove('hidden');
        
        const handleConfirm = () => {
            hideConfirm();
            onConfirm();
            confirmOk.removeEventListener('click', handleConfirm);
        };
        
        confirmOk.addEventListener('click', handleConfirm);
    }
    
    function hideConfirm() {
        confirmModal.classList.add('hidden');
    }
    
    modalClose.addEventListener('click', hideConfirm);
    confirmCancel.addEventListener('click', hideConfirm);
    
    // 点击模态框外部关闭
    confirmModal.addEventListener('click', (e) => {
        if (e.target === confirmModal) {
            hideConfirm();
        }
    });
    
    // 键盘ESC关闭模态框
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && !confirmModal.classList.contains('hidden')) {
            hideConfirm();
        }
    });
});
