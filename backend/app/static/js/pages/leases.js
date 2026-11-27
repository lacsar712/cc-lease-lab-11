async function 填池下拉(sel) {
  const rows = await 租约台.getJSON('/api/资源池');
  sel.innerHTML = '';
  for (const r of rows) {
    if (!r.启用) continue;
    const o = document.createElement('option');
    o.value = r.池键;
    o.textContent = r.名称 + ' (' + r.池键 + ')';
    sel.appendChild(o);
  }
}

async function 刷新租约() {
  const st = document.getElementById('状态筛').value;
  const q = document.getElementById('队列筛').value;
  const params = new URLSearchParams();
  if (st) params.set('状态', st);
  if (q) params.set('队列', q);
  const qs = params.toString();
  const rows = await 租约台.getJSON('/api/租约' + (qs ? '?' + qs : ''));
  const tb = document.getElementById('租约表');
  tb.innerHTML = '';
  for (const r of rows) {
    const tr = document.createElement('tr');
    const acts = [];
    if (r.状态 === '待生效') {
      acts.push('<button class="按钮" data-act="激活" data-id="' + 租约台.安全文本(r.租约号) + '">激活</button>');
    }
    if (Number(r.敏感) === 1) {
      acts.push('<button class="按钮 次" data-act="撤敏" data-id="' + 租约台.安全文本(r.租约号) + '">撤敏感</button>');
    } else {
      acts.push('<button class="按钮 琥珀" data-act="打敏" data-id="' + 租约台.安全文本(r.租约号) + '">打敏感</button>');
    }
    tr.innerHTML =
      '<td>' + 租约台.安全文本(r.租约号) + '</td>' +
      '<td>' + 租约台.安全文本(r.租户) + '</td>' +
      '<td>' + 租约台.安全文本(r.池键) + '</td>' +
      '<td>' + 租约台.状态徽章(r.状态) + '</td>' +
      '<td>' + 租约台.队列徽章(r) + '</td>' +
      '<td>' + 租约台.安全文本(租约台.格式化时刻(r.到期时刻)) + '</td>' +
      '<td class="工具条">' + acts.join('') + '</td>';
    tb.appendChild(tr);
  }
  tb.querySelectorAll('button').forEach((b) => {
    b.onclick = async () => {
      const msg = document.getElementById('申领消息');
      try {
        if (b.dataset.act === '激活') {
          await 租约台.postJSON('/api/租约/激活', { 租约号: b.dataset.id });
        } else {
          await 租约台.postJSON('/api/租约/打标签', {
            租约号: b.dataset.id,
            敏感: b.dataset.act === '打敏',
          });
        }
        msg.textContent = b.dataset.act + ' 已受理 ' + b.dataset.id;
        await 刷新租约();
      } catch (e) {
        msg.textContent = e.message;
      }
    };
  });
}

document.getElementById('申领钮').onclick = async () => {
  const msg = document.getElementById('申领消息');
  try {
    const row = await 租约台.postJSON('/api/租约/申领', {
      池键: document.getElementById('申领池').value,
      租户: document.getElementById('申领租户').value,
      租期分钟: Number(document.getElementById('申领分钟').value),
      立即生效: document.getElementById('申领立即').value === '1',
      敏感: document.getElementById('申领敏感').value === '1',
    });
    msg.textContent = '已申领 ' + row.租约号 + ' 状态 ' + row.状态 + ' 队列 ' + row.队列;
    await 刷新租约();
  } catch (e) {
    msg.textContent = e.message;
  }
};

document.getElementById('刷新钮').onclick = () => 刷新租约();
document.getElementById('状态筛').onchange = () => 刷新租约();
document.getElementById('队列筛').onchange = () => 刷新租约();

填池下拉(document.getElementById('申领池'));
刷新租约();
