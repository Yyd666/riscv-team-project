(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('view-data').textContent);
  const experiment = data.experiment;
  const $ = id => document.getElementById(id);
  const number = value => typeof value === 'number' && Number.isFinite(value) ? value.toLocaleString('en-US') : '—';
  const signed = value => typeof value === 'number' ? (value > 0 ? '+' : '') + number(value) : '—';
  const names = {passed:'通过', compile_error:'编译失败', runtime_error:'运行失败', wrong_answer:'输出不符', timeout:'超时', output_limit:'输出超限', analysis_error:'分析失败', complete:'完整', partial:'部分解释', unavailable:'不可用', verified:'核算通过', abstained:'弃权', not_applicable:'不适用'};
  const kindNames = {disassembly:'反汇编', symbol_table:'符号表', section_table:'节区表', attribution:'归因文件', executable:'可执行文件'};
  const ruleNames = {R001:'R001 · 指令数量与编码分解', R002:'R002 · 函数内外体积分解'};
  const envNames = {cc:'编译器', compiler:'编译器', cc_version:'编译器版本', cflags:'编译选项', qemu:'模拟器', qemu_version:'模拟器版本', objdump:'反汇编工具', readelf:'符号表工具', size:'体积工具', arch:'目标架构', isa:'指令集架构', abi:'ABI 规范', os:'操作系统', host:'宿主机', platform:'运行平台', kernel_symbol:'目标函数符号'};
  const text = (tag, value, className = '') => {
    const node = document.createElement(tag);
    node.textContent = String(value ?? '—');
    if (className) node.className = className;
    return node;
  };
  const badge = status => text('span', names[status] || status, 'badge' + (['passed','complete','verified'].includes(status) ? '' : ['compile_error','runtime_error','wrong_answer','analysis_error'].includes(status) ? ' error' : ' warn'));
  const metrics = variant => variant.metrics || {};
  const stat = (label, value, note) => {
    const box = text('article', '', 'stat');
    box.append(text('div', label, 'label'), text('strong', value), text('small', note));
    return box;
  };
  const empty = (id, message) => $(id).replaceChildren(text('div', message, 'empty'));
  const metadata = (id, rows) => {
    $(id).replaceChildren();
    rows.forEach(([key,value]) => $(id).append(text('dt', key), text('dd', value)));
  };
  const selected = experiment.selection?.optimization;
  const variants = ['O0','O2','Os'].map(profile => experiment.variants.find(v => v.optimization === profile)).filter(Boolean);
  const passed = variants.filter(v => v.status === 'passed');
  const recommended = passed.find(v => v.optimization === selected);
  const reference = passed.find(v => v.optimization === 'O2');
  const reduction = reference && recommended ? metrics(reference).text_section_bytes - metrics(recommended).text_section_bytes : null;
  const casesPassed = variants.reduce((sum,v) => sum + v.runs.filter(r => r.status === 'passed').length,0);
  $('provenance').textContent = experiment.is_mock ? '合成演示数据' : '实测记录声明 · 非合成数据';
  if (experiment.is_mock) $('provenance').classList.add('warn');
  $('notice').textContent = experiment.is_mock
    ? '合成演示数据：未执行编译、QEMU或原始ELF验证。图表不能作为实测结果。'
    : '已校验记录结构、登记stdout哈希与推荐规则。归因证据重验状态按下方比较分别显示；此界面不重新运行实验。';
  if (experiment.is_mock) $('notice').classList.add('warn');
  $('benchmark').textContent = experiment.benchmark_id;
  $('experiment-id').textContent = experiment.experiment_id;
  $('created').textContent = experiment.created_at;
  $('summary').append(
    stat('有限候选推荐', selected || '无推荐', '完整 .text 最小的通过配置'),
    stat('推荐 .text 大小', number(recommended ? metrics(recommended).text_section_bytes : null), '字节 · 含启动代码及静态库'),
    stat('相对 O2 减少', reduction === null ? '—' : number(reduction), '字节 · 仅静态体积差额'),
    stat('登记用例通过', casesPassed + ' / ' + variants.length * experiment.inputs.length, passed.length + ' / ' + variants.length + ' 配置通过全部门控')
  );
  const maxText = Math.max(1, ...passed.map(v => metrics(v).text_section_bytes));
  variants.forEach(variant => {
    const profile = variant.optimization;
    const row = text('div', '', 'bar-row');
    const track = text('div', '', 'bar-track');
    if (variant.status === 'passed') {
      const fill = text('div', '', 'bar-fill' + (profile === selected ? ' selected' : ''));
      fill.style.width = (metrics(variant).text_section_bytes / maxText * 100) + '%';
      track.append(fill);
    }
    row.append(text('strong', profile), track, text('span', number(metrics(variant).text_section_bytes), 'bar-value'));
    $('size-chart').append(row);
    const tr = document.createElement('tr');
    if (profile === selected) tr.className = 'selected';
    const state = document.createElement('td'); state.append(badge(variant.status));
    tr.append(text('td', profile + (profile === selected ? ' · 推荐' : '')), state,
      text('td', number(metrics(variant).text_section_bytes)), text('td', number(metrics(variant).kernel_code_bytes)));
    $('profile-rows').append(tr);
  });
  $('selection-note').textContent = selected
    ? '仅通过全部校验的配置参与推荐；同体积时按 O2 → Os → O0 选择。相对直接使用 Os 的收益不在此推断。'
    : '没有通过全部门控的候选，不生成推荐。缺失或失败配置不以零字节表示。';

  function renderRuns(profile) {
    [...$('profile-tabs').children].forEach(button => button.setAttribute('aria-pressed', String(button.textContent === profile)));
    const variant = variants.find(v => v.optimization === profile);
    const root = $('run-details'); root.replaceChildren();
    root.append(text('p', '配置状态：' + (names[variant.status] || variant.status) + ' · 静态指令 ' + number(metrics(variant).kernel_static_instruction_count) + ' 条 · 其中压缩指令 ' + number(metrics(variant).kernel_compressed_instruction_count) + ' 条', 'run-summary'));
    if (!variant.runs.length) root.append(text('p', '此配置没有执行用例。', 'caption'));
    variant.runs.forEach(run => {
      const details = document.createElement('details');
      const summary = text('summary', run.case_id + ' · ' + (names[run.status] || run.status) + ' · 退出码 ' + String(run.exit_code ?? '—'));
      details.append(summary, text('pre', '标准输出: ' + JSON.stringify(run.stdout) + '\n标准错误: ' + JSON.stringify(run.stderr) + '\n宿主耗时（毫秒，仅作诊断）: ' + number(run.wall_time_ms)));
      root.append(details);
    });
    const commands = document.createElement('details');
    commands.append(text('summary', '查看实际命令、编译诊断与目标函数反汇编'), text('pre', JSON.stringify({compile_argv:variant.compile_argv,run_argv:variant.run_argv,analysis_argv:variant.analysis_argv,diagnostics:variant.diagnostics,kernel_disassembly:variant.kernel_disassembly}, null, 2)));
    root.append(commands);
  }
  variants.forEach(variant => {
    const button = text('button', variant.optimization, 'tab');
    button.type = 'button';
    button.addEventListener('click', () => renderRuns(variant.optimization));
    $('profile-tabs').append(button);
  });
  renderRuns(selected || variants[0].optimization);

  function renderPair(index) {
    ['encoding-chart','decomposition','rule-details','evidence-list','r001-equation','r002-equation'].forEach(id => $(id).replaceChildren());
    const pair = data.attributions[index];
    if (!pair) {
      $('pair-status').className = 'notice warn';
      $('pair-status').textContent = '未提供归因文件，原始ELF证据未重验。仅显示记录校验结果，不生成完整解释。';
      empty('encoding-chart','没有可展示的归因快照');empty('decomposition','没有可展示的归因差额');
      empty('evidence-list','没有随归因提供的证据引用');$('evidence-count').textContent = '0 项引用';
      return;
    }
    const attr = pair.document;
    const ruleMap = Object.fromEntries(attr.rules.map(r => [r.rule_id, r]));
    $('pair-status').className = 'notice' + (attr.status !== 'complete' || experiment.is_mock ? ' warn' : '');
    $('pair-status').textContent = (experiment.is_mock ? '合成归因 · 无真实证据验证' : '归因文件与当前证据已重验') + ' ｜ ' + attr.reference_profile + ' → ' + attr.candidate_profile + ' ｜ ' + (names[attr.status] || attr.status) + (attr.reason ? ' ｜ ' + attr.reason : '');
    const snapshots = [attr.snapshots?.reference ?? null, attr.snapshots?.candidate ?? null];
    // Unknown bytes and non-applicable rules never get a full successful chart.
    if (ruleMap.R001?.status === 'verified' && snapshots.every(s => s !== null && s.unclassified_bytes === 0)) {
      const maximum = Math.max(1,...snapshots.map(s => s.kernel_code_bytes));
      snapshots.forEach(snapshot => {
        const row = text('div','','encoding-row');
        const label = text('div','','encoding-label');
        label.append(text('strong',snapshot.profile), text('span',number(snapshot.kernel_code_bytes) + ' B · ' + number(snapshot.instructions_16 + snapshot.instructions_32) + ' 条'));
        const track = text('div','','bar-track');
        [[snapshot.instructions_16*2,'compressed',snapshot.instructions_16 + '条 / ' + snapshot.instructions_16*2 + 'B'],[snapshot.instructions_32*4,'normal',snapshot.instructions_32 + '条 / ' + snapshot.instructions_32*4 + 'B'],[snapshot.unclassified_bytes,'unknown',snapshot.unclassified_bytes + 'B']].forEach(([width,color,label]) => {
          if (width <= 0) return;
          const part = text('span',label,'encoding-segment ' + color);
          part.style.width = width / maximum * 100 + '%';part.title = label;track.append(part);
        });
        row.append(label,track);$('encoding-chart').append(row);
      });
      $('r001-equation').textContent = '目标函数增量 = 数量项 ' + signed(attr.deltas.instruction_count_term_bytes) + ' + 编码项 ' + signed(attr.deltas.encoding_width_term_bytes) + ' + 未分类项 ' + signed(attr.deltas.unclassified_term_bytes) + ' = ' + signed(attr.deltas.kernel_delta_bytes) + ' B';
    } else {
      empty('encoding-chart','R001 ' + (names[ruleMap.R001?.status] || '不可用') + '：证据不足，不展示完整编码分解。');
    }
    if (ruleMap.R002?.status === 'verified' && ['kernel_delta_bytes','outside_kernel_delta_bytes','text_delta_bytes'].every(key => typeof attr.deltas[key] === 'number')) {
      const terms = [['目标函数',attr.deltas.kernel_delta_bytes],['函数外部分',attr.deltas.outside_kernel_delta_bytes],['完整 .text',attr.deltas.text_delta_bytes]];
      const maximum = Math.max(1,...terms.map(([,value]) => Math.abs(value)));
      terms.forEach(([label,value]) => {
        const row = text('div','','delta-row');const chart = text('div','','delta-chart');
        const negative = text('div','','delta-negative');const positive = text('div','','delta-positive');
        negative.style.width = (value < 0 ? Math.abs(value)/maximum*100 : 0) + '%';
        positive.style.width = (value > 0 ? value/maximum*100 : 0) + '%';
        chart.append(negative,positive);row.append(text('span',label),chart,text('strong',signed(value)));$('decomposition').append(row);
      });
      $('r002-equation').textContent = '完整 .text 增量 = 目标函数增量 ' + signed(attr.deltas.kernel_delta_bytes) + ' + 函数外增量 ' + signed(attr.deltas.outside_kernel_delta_bytes) + ' = ' + signed(attr.deltas.text_delta_bytes) + ' B。函数外包含其他函数、静态库及节内填充，当前不再细分。';
    } else empty('decomposition','R002 ' + (names[ruleMap.R002?.status] || '不可用') + '：不生成完整函数内外分解。');
    attr.rules.forEach(rule => {
      const box = text('article','','rule');box.append(badge(rule.status),text('strong',ruleNames[rule.rule_id] || rule.rule_id),text('p',rule.summary));$('rule-details').append(box);
    });
    attr.evidence.forEach(row => {
      const block = text('div','','evidence-item');
      block.append(text('div',row.profile + ' · ' + (kindNames[row.kind] || row.kind) + ' · ' + row.artifact_path,'evidence-title'),text('div','SHA-256  ' + row.artifact_sha256,'hash'),text('p',row.locator,'evidence-locator'));
      const preview = pair.previews?.[row.id];
      if (preview) {
        const details = document.createElement('details');details.className='evidence-preview';
        details.append(text('summary','查看原始工具输出' + (preview.truncated ? '（前64 KiB）' : '')),text('pre',preview.text));
        block.append(details);
      }
      $('evidence-list').append(block);
    });
    const sidecar = text('div','','evidence-item');
    sidecar.append(text('div','归因文件 · ' + pair.source,'evidence-title'),text('div','SHA-256  ' + pair.sha256,'hash'));
    $('evidence-list').append(sidecar);$('evidence-count').textContent = attr.evidence.length + ' 项证据引用';
  }
  data.attributions.forEach((pair,index) => {
    const attr = pair.document;
    const option = text('option',attr.reference_profile + ' → ' + (attr.candidate_profile || '无候选') + ' · ' + (names[attr.status] || attr.status));
    option.value = String(index);$('pair-select').append(option);
  });
  if (!data.attributions.length) {const option = text('option','未提供归因');option.value = '0';$('pair-select').append(option);$('pair-select').disabled = true;}
  const initial = Math.max(0,data.attributions.findIndex(p => p.document.candidate_profile === 'Os'));
  $('pair-select').value = String(initial);
  $('pair-select').addEventListener('change',event => renderPair(Number(event.target.value)));
  renderPair(initial);
  metadata('environment',Object.entries(experiment.environment).map(([k,v]) => [envNames[k] || k, v]).concat([['基线版本',experiment.baseline_version],['语料版本',experiment.corpus_version],['源码 SHA-256',experiment.source_sha256]]));
  metadata('record-info', [['输入文件',data.result_filename],['结果文件 SHA-256',data.result_sha256],['基线配置 SHA-256',experiment.baseline_config_sha256],['记录校验范围','结构校验 / 登记输出哈希 / 推荐规则重算'],['生成范围',data.scope],['查看器版本',data.viewer_version]]);
  $('raw-result').textContent = JSON.stringify(experiment,null,2);
  $('print').addEventListener('click',() => window.print());
})();
