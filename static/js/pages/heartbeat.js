async function 填租约下拉() {
  const 口 = document.getElementById('出队口').value;
  // 读边分叉：下拉只列当前出队口对应标签的租约，避免误混排
  const rows = await 租约台.getJSON('/api/租约' + 租约台.队列查询(口));
  const sel = document.getElementById('心跳租约');
  sel.innerHTML = '';
  for (const r of rows) {
    if (!['生效中', '已续约'].includes(r.状态)) continue;
    const o = document.createElement('option');
    o.value = r.租约号;
    o.textContent = r.租约号 + ' · ' + r.状态;
    sel.appendChild(o);
  }
}

async function 刷新账册() {
  const [隔离, 普通] = await Promise.all([
    租约台.getJSON('/api/切流账册?队列=隔离&链路=续约心跳'),
    租约台.getJSON('/api/切流账册?队列=普通&链路=续约心跳'),
  ]);
  const 画 = (id, rows) => {
    const tb = document.getElementById(id);
    tb.innerHTML = '';
    for (const r of rows.slice(0, 20)) {
      const tr = document.createElement('tr');
      tr.innerHTML =
        '<td>' + 租约台.安全文本(r.租约号) + '</td>' +
        '<td>' + 租约台.安全文本(租约台.格式化时刻(r.时刻)) + '</td>' +
        '<td>' + 租约台.安全文本(r.结果) + '</td>';
      tb.appendChild(tr);
    }
  };
  画('隔离账', 隔离);
  画('普通账', 普通);
}

async function 刷新拒回刷() {
  const rows = await 租约台.getJSON('/api/混排拒回刷');
  const tb = document.getElementById('拒回刷表');
  tb.innerHTML = '';
  for (const r of rows.slice(0, 30)) {
    const tr = document.createElement('tr');
    tr.innerHTML =
      '<td>' + 租约台.安全文本(租约台.格式化时刻(r.时刻)) + '</td>' +
      '<td>' + 租约台.安全文本(r.链路) + '</td>' +
      '<td>' + 租约台.安全文本(r.申请队列) + '</td>' +
      '<td>' + 租约台.安全文本(r.租约号) + '</td>' +
      '<td>' + 租约台.安全文本(r.裁定) + '</td>';
    tb.appendChild(tr);
  }
}

async function 刷新心跳() {
  const rows = await 租约台.getJSON('/api/心跳');
  const tb = document.getElementById('心跳表');
  tb.innerHTML = '';
  for (const r of rows.slice(0, 40)) {
    const tr = document.createElement('tr');
    tr.innerHTML =
      '<td>' + 租约台.安全文本(r.心跳号) + '</td>' +
      '<td>' + 租约台.安全文本(r.租约号) + '</td>' +
      '<td>' + 租约台.安全文本(租约台.格式化时刻(r.时刻)) + '</td>' +
      '<td>' + 租约台.安全文本(r.结果) + '</td>' +
      '<td>' + 租约台.安全文本(r.延迟毫秒) + '</td>';
    tb.appendChild(tr);
  }
}

async function 发(失败) {
  const msg = document.getElementById('心跳消息');
  try {
    const rep = await 租约台.postJSON('/api/心跳/出队', {
      租约号: document.getElementById('心跳租约').value,
      队列: document.getElementById('出队口').value,
      延长分钟: Number(document.getElementById('延长分').value),
      模拟失败: 失败,
    });
    msg.textContent = '出队口 ' + rep.出队口 + ' · 结果 ' + rep.结果 +
      (rep.新到期时刻 ? ' 新到期 ' + 租约台.格式化时刻(rep.新到期时刻) : '');
    await 刷新心跳();
    await 填租约下拉();
    await 刷新账册();
    await 刷新拒回刷();
  } catch (e) {
    msg.textContent = '混排已拒/失败：' + e.message;
    await 刷新拒回刷();
  }
}

document.getElementById('心跳钮').onclick = () => 发(false);
document.getElementById('失败钮').onclick = () => 发(true);
document.getElementById('出队口').onchange = () => 填租约下拉();

填租约下拉();
刷新心跳();
刷新账册();
刷新拒回刷();
