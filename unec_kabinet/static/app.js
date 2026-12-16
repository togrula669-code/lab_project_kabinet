// Small helpers for Unec_Kabinet. The site works without JavaScript; this adds polish.

// Close flash messages
document.querySelectorAll('.flash .x').forEach(b =>
  b.addEventListener('click', () => b.parentElement.remove()));
setTimeout(() => document.querySelectorAll('.flash.ok').forEach(f => f.classList.add('fade')), 6000);

// Show / hide password
document.querySelectorAll('[data-toggle-pw]').forEach(b => b.addEventListener('click', () => {
  const inp = b.parentElement.querySelector('input');
  inp.type = inp.type === 'password' ? 'text' : 'password';
}));

// Live password rules (same 4 rules as check_password in Python)
document.querySelectorAll('[data-rules-for]').forEach(list => {
  const inp = document.querySelector(list.dataset.rulesFor);
  const tests = {
    lower: v => /[a-z]/.test(v), upper: v => /[A-Z]/.test(v),
    num: v => /[0-9]/.test(v), len: v => v.length >= 8,
  };
  const update = () => list.querySelectorAll('li').forEach(li =>
    li.classList.toggle('ok', tests[li.dataset.rule](inp.value)));
  inp.addEventListener('input', update); update();
});

// Table search filter
document.querySelectorAll('[data-filter]').forEach(inp => {
  const table = document.querySelector(inp.dataset.filter);
  const run = () => {
    const q = inp.value.trim().toLowerCase();
    table.querySelectorAll('tbody tr').forEach(tr =>
      tr.style.display = tr.textContent.toLowerCase().includes(q) ? '' : 'none');
  };
  inp.addEventListener('input', run); run();
});

// Ban countdown on login page
const ban = document.querySelector('[data-ban]');
if (ban) {
  let left = +ban.dataset.ban;
  const btn = document.querySelector('.auth-card button[type=submit]');
  const t = setInterval(() => {
    left -= 1;
    ban.querySelector('b').textContent = left;
    if (left <= 0) {
      clearInterval(t); ban.innerHTML = '🔓 You can try again now'; ban.classList.add('free');
      btn.disabled = false;
    }
  }, 1000);
}

// Remove-student confirm dialog ("Do you sure delete ... (y/n)")
const modal = document.getElementById('confirm');
if (modal) {
  document.querySelectorAll('[data-remove]').forEach(b => b.addEventListener('click', () => {
    modal.querySelector('[data-slot=name]').textContent = b.dataset.name;
    modal.querySelector('[data-slot=mail]').textContent = b.dataset.remove;
    modal.querySelector('input[name=mail]').value = b.dataset.remove;
    modal.hidden = false;
  }));
  modal.querySelector('[data-close]').addEventListener('click', () => modal.hidden = true);
  modal.addEventListener('click', e => { if (e.target === modal) modal.hidden = true; });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') modal.hidden = true; });
}

// Count-up animation for stat numbers
document.querySelectorAll('[data-count]').forEach(el => {
  const end = parseFloat(el.dataset.count); if (!isFinite(end)) return;
  const dec = String(el.dataset.count).includes('.') ? 1 : 0;
  const t0 = performance.now();
  const step = now => {
    const p = Math.min(1, (now - t0) / 700);
    el.textContent = (end * (1 - Math.pow(1 - p, 3))).toFixed(dec);
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
});
