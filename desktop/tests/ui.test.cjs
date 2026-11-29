// Controlled DOM/API fixtures test the actual UI functions; no experiment is executed.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function setup(status) {
  const nodes = new Map();
  const makeNode = () => ({
    textContent: '', hidden: false, disabled: false, children: [],
    classList: { toggle() {}, add() {}, remove() {} },
    replaceChildren(...children) { this.children = children; },
    append(...children) { this.children.push(...children); },
  });
  const calls = { refresh: 0, selected: [], toasts: [] };
  const context = vm.createContext({
    document: {
      getElementById(id) { if (!nodes.has(id)) nodes.set(id, makeNode()); return nodes.get(id); },
      createElement: makeNode, addEventListener() {},
    },
    window: { addEventListener() {}, pywebview: { api: {
      run_status: async () => status,
      environment: async () => ({run_ready:true, backend:'wsl', distro:'test'}),
      refresh: async () => { calls.refresh++; return {experiments:[], count:0}; },
    } } },
    setTimeout() { throw Error('A terminal job must not keep polling'); },
    clearTimeout() {}, URLSearchParams, console,
    reviewCalls: calls,
  });
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../ui/app.js'), 'utf8'), context);
  vm.runInContext(`
    state.runJob = 'controlled-job';
    reviewRefreshCatalog = refreshCatalog;
    state.catalog = { experiments: [{id:'failed-record', result_path:'/fixture/result.json'}] };
    refreshCatalog = async () => { reviewCalls.refresh++; };
    selectExperiment = async (id) => { reviewCalls.selected.push(id); };
    toast = (message, error) => { reviewCalls.toasts.push({message, error:Boolean(error)}); };
  `, context);
  return { context, nodes, calls };
}

test('environment timeout keeps reports and retry recovers the Run button without restarting', async () => {
  const { context, nodes } = setup({});
  vm.runInContext(`
    state.selected = 'existing-report';
    window.pywebview.api.environment = async () => ({run_ready:false, message:'环境检查超时'});
  `, context);
  await vm.runInContext('checkEnvironment()', context);
  assert.equal(nodes.get('run-open').disabled, true);
  assert.equal(nodes.get('environment-retry').disabled, false);
  assert.match(nodes.get('environment-status').textContent, /超时/);
  assert.equal(vm.runInContext('state.selected', context), 'existing-report');
  vm.runInContext(`window.pywebview.api.environment = async () => ({run_ready:true, backend:'wsl', distro:'Ubuntu-test'});`, context);
  await vm.runInContext('checkEnvironment()', context);
  assert.equal(nodes.get('run-open').disabled, false);
  assert.match(nodes.get('environment-status').textContent, /就绪.*Ubuntu-test/);
});

test('pending environment check blocks duplicate probes and Run until the result is known', async () => {
  const { context, nodes } = setup({});
  vm.runInContext(`
    environmentCalls = 0;
    window.pywebview.api.environment = () => {environmentCalls++; return new Promise(resolve => {finishEnvironment = resolve;});};
  `, context);
  const pending = vm.runInContext('checkEnvironment()', context);
  await vm.runInContext('checkEnvironment()', context);
  assert.equal(vm.runInContext('environmentCalls', context), 1);
  assert.equal(nodes.get('run-open').disabled, true);
  assert.equal(nodes.get('environment-retry').disabled, true);
  vm.runInContext(`finishEnvironment({run_ready:true, backend:'linux'});`, context);
  await pending;
  assert.equal(nodes.get('run-open').disabled, false);
});

test('catalog refresh retries environment and a later failure revokes previous readiness', async () => {
  const { context, nodes, calls } = setup({});
  vm.runInContext(`renderCatalog = () => {};`, context);
  await vm.runInContext('reviewRefreshCatalog()', context);
  assert.equal(calls.refresh, 1);
  assert.equal(nodes.get('run-open').disabled, false);
  vm.runInContext(`window.pywebview.api.environment = async () => {throw new Error('bridge unavailable');};`, context);
  await vm.runInContext('checkEnvironment()', context);
  assert.equal(nodes.get('run-open').disabled, true);
  assert.equal(nodes.get('environment-retry').disabled, false);
});

test('environment retries cannot interfere with an active run', async () => {
  const { context, nodes } = setup({});
  vm.runInContext(`window.pywebview.api.environment = () => {throw new Error('must not probe during a run');}; setRunBusy(true);`, context);
  await vm.runInContext('checkEnvironment()', context);
  assert.equal(nodes.get('environment-retry').disabled, true);
  assert.equal(nodes.get('run-open').disabled, true);
});

test('exit 3 opens the failure record while retaining failure status', async () => {
  const { context, nodes, calls } = setup({ok:true, status:'failed', exit_code:3, result_path:'/fixture/result.json'});
  await vm.runInContext('pollRun()', context);
  assert.equal(calls.refresh, 1);
  assert.deepEqual(calls.selected, ['failed-record']);
  assert.match(nodes.get('run-status').textContent, /运行失败（exit 3）/);
  assert.equal(calls.toasts[0].error, true);
  assert.equal(vm.runInContext('state.runJob', context), null);
});

test('successful result still refreshes and opens normally', async () => {
  const { context, nodes, calls } = setup({ok:true, status:'completed', exit_code:0, result_path:'/fixture/result.json'});
  await vm.runInContext('pollRun()', context);
  assert.equal(calls.refresh, 1);
  assert.deepEqual(calls.selected, ['failed-record']);
  assert.match(nodes.get('run-status').textContent, /^运行完成/);
  assert.equal(calls.toasts[0].error, false);
});

test('cancelled and infrastructure failure states do not invent a result', async () => {
  for (const status of [
    {ok:true, status:'cancelled', exit_code:5, result_path:'/fixture/result.json'},
    {ok:true, status:'failed', exit_code:5, result_path:null},
  ]) {
    const { context, nodes, calls } = setup(status);
    await vm.runInContext('pollRun()', context);
    assert.equal(calls.refresh, 0);
    assert.deepEqual(calls.selected, []);
    assert.doesNotMatch(nodes.get('run-status').textContent, /运行完成/);
  }
});

test('all-failed metadata has no recommendation or fabricated zero-sized result', () => {
  const { context, nodes } = setup({});
  vm.runInContext(`renderChips({selection:null, cases_total:9, cases_passed:0, cases_executed:0,
    configurations_total:3, configurations_passed:0, text_section_bytes:null, is_mock:true});`, context);
  const labels = nodes.get('report-chips').children.map(n => n.textContent);
  assert.ok(labels.includes('用例执行 0/9'));
  assert.ok(labels.includes('配置 0/3'));
  assert.ok(labels.includes('合成数据'));
  assert.ok(labels.every(s => !s.includes('推荐') && !s.includes('.text')));
});
