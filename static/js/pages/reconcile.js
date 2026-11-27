async function 刷新分轨列表() {
  const [隔离, 普通] = await Promise.all([
    租约台.getJSON('/api/租约?队列=隔离'),
    租约台.getJSON('/api/租约?队列=普通'),
  ]);
  const 画 = (id, rows) => {
    const tb = document.getElementById(id);
    tb.innerHTML = '';
    for (const r of rows) {
      const tr = document.createElement('tr');
      tr.innerHTML =
        '<td>' + 租约台.安全文本(r.租约号) + '</td>' +
        '<td>' + 租约台.安全文本(r.状态) + '</td>' +
        '<td><code>' + 租约台.安全文本(r.标签指纹) + '</code></td>';
      tb.appendChild(tr);
    }
  };
  画('隔离列表', 隔离);
  画('普通列表', 普通);
}

async function 刷新影子() {
  const rows = await 租约台.getJSON('/api/混排影子');
  const tb = document.getElementById('影子表');
  tb.innerHTML = '';
  for (const r of rows.slice(0, 30)) {
    const tr = document.createElement('tr');
    tr.innerHTML =
      '<td>' + 租约台.安全文本(租约台.格式化时刻(r.时刻)) + '</td>' +
      '<td>' + 租约台.安全文本(r.链路) + '</td>' +
      '<td>' + 租约台.安全文本(r.申请队列) + '</td>' +
      '<td>' + 租约台.安全文本(r.租约号) + '</td>' +
      '<td>' + 租约台.安全文本(r.归档标记) + '</td>';
    tb.appendChild(tr);
  }
}

async function 刷新报告() {
  const rows = await 租约台.getJSON('/api/互证');
  const tb = document.getElementById('报告表');
  tb.innerHTML = '';
  for (const r of rows) {
    const tr = document.createElement('tr');
    tr.innerHTML =
      '<td>' + 租约台.安全文本(r.报告号) + '</td>' +
      '<td>' + 租约台.安全文本(租约台.格式化时刻(r.时刻)) + '</td>' +
      '<td>' + 租约台.安全文本(r.结论) + '</td>' +
      '<td>' + 租约台.安全文本(r.隔离口数) + '</td>' +
      '<td>' + 租约台.安全文本(r.普通口数) + '</td>' +
      '<td>' + 租约台.安全文本(r.混排拒回刷数) + '</td>' +
      '<td>' + 租约台.安全文本(r.混排影子数) + '</td>' +
      '<td>' + 租约台.安全文本(r.差异摘要) + '</td>';
    tb.appendChild(tr);
  }
}

async function 刷新留痕() {
  const rows = await 租约台.getJSON('/api/留痕');
  const tb = document.getElementById('留痕表');
  if (!tb) return;
  tb.innerHTML = '';
  for (const r of rows.slice(0, 30)) {
    const tr = document.createElement('tr');
    tr.innerHTML =
      '<td>' + 租约台.安全文本(租约台.格式化时刻(r.时刻)) + '</td>' +
      '<td>' + 租约台.安全文本(r.操作) + '</td>' +
      '<td>' + 租约台.安全文本(r.租约号) + '</td>' +
      '<td>' + 租约台.安全文本(r.详情) + '</td>';
    tb.appendChild(tr);
  }
}

document.getElementById('跑互证').onclick = async () => {
  const rep = await 租约台.postJSON('/api/互证/跑', {});
  document.getElementById('互证详情').textContent = JSON.stringify(rep, null, 2);
  await 刷新报告();
  await 刷新留痕();
  await 刷新影子();
  await 刷新分轨列表();
};

刷新报告();
刷新留痕();
刷新影子();
刷新分轨列表();
