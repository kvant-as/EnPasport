// EnPasport: живые расчеты и поведение формы паспорта (без зависимостей).
(function () {
  'use strict';
  const form = document.getElementById('passportForm');
  if (!form) return;

  const parseNum = (text) => {
    if (text == null) return null;
    const s = String(text).replace(/[\s ]/g, '').replace(',', '.');
    if (s === '') return null;
    const n = Number(s);
    return Number.isFinite(n) ? n : NaN;
  };
  const fmt = (n, digits = 3) =>
    n.toLocaleString('ru-RU', { minimumFractionDigits: 0, maximumFractionDigits: digits });

  // ---- Показ зависимых блоков (1.6, 3.x) ----
  function radioValue(name) {
    const checked = form.querySelector(`input[name="${name}"]:checked`);
    return checked ? checked.value : '';
  }
  function updateDepends() {
    const blocks = [...form.querySelectorAll('[data-show-if]')];
    blocks.forEach((block) => {
      const [name, values] = block.dataset.showIf.split('=');
      block.hidden = !values.split(',').includes(radioValue(name));
    });
    // Поля в скрытых блоках (в т.ч. во вложенных) не отправляются
    blocks.forEach((block) => {
      block.querySelectorAll('input, select, textarea').forEach((el) => {
        let node = el.closest('[data-show-if]'), hidden = false;
        while (node) {
          if (node.hidden) { hidden = true; break; }
          node = node.parentElement && node.parentElement.closest('[data-show-if]');
        }
        el.disabled = hidden;
      });
    });
  }

  // ---- 2.1 Энергобаланс ----
  const tepInput = form.querySelector('[data-role="tep-total"]');
  const balanceInputs = [...form.querySelectorAll('[data-role="balance"]')];
  const balanceTotalEl = document.getElementById('balanceTotal');
  const balanceCheck = document.getElementById('balanceCheck');

  function updateBalance() {
    const values = balanceInputs.map((el) => parseNum(el.value));
    const valid = values.every((v) => v !== null && !Number.isNaN(v));
    const total = values.reduce((acc, v) => acc + (Number.isFinite(v) ? v : 0), 0);
    balanceTotalEl.textContent = values.some((v) => Number.isFinite(v)) ? fmt(total) : '—';
    balanceInputs.forEach((el, i) => {
      const cell = form.querySelector(`[data-share-for="${el.name}"]`);
      const share = total > 0 && Number.isFinite(values[i]) ? (values[i] / total) * 100 : 0;
      cell.textContent = share > 0 ? fmt(share, 1) + ' %' : '—';
      const seg = document.querySelector(`#balanceBar [data-seg="${el.name}"]`);
      if (seg) seg.style.width = share + '%';
    });

    const tep = parseNum(tepInput.value);
    balanceCheck.classList.remove('is-ok', 'is-error');
    if (!valid || tep === null || Number.isNaN(tep)) {
      balanceCheck.textContent = '';
    } else if (Math.abs(total - tep) <= 0.001) {
      balanceCheck.textContent = 'Итог совпадает с п. 1.5';
      balanceCheck.classList.add('is-ok');
    } else {
      balanceCheck.textContent = `Итог ${fmt(total)} т у.т. не совпадает с п. 1.5 (${fmt(tep)} т у.т.)`;
      balanceCheck.classList.add('is-error');
    }
  }

  // ---- 5. Обязательность раздела ----
  const sec5Note = document.getElementById('sec5Note');
  const sec5Badge = document.getElementById('sec5Badge');
  function updateSection5() {
    const tep = parseNum(tepInput.value);
    const required = Number.isFinite(tep) && tep >= Number(sec5Note.dataset.threshold);
    sec5Badge.hidden = !required;
    ['progressive_norms', 'progressive_savings'].forEach((name) => {
      const el = form.elements[name];
      el.required = required;
      const label = form.querySelector(`label[for="f-${name}"]`);
      let star = label.querySelector('.req');
      if (required && !star) {
        star = document.createElement('span');
        star.className = 'req';
        star.textContent = '*';
        label.appendChild(star);
      } else if (!required && star) {
        star.remove();
      }
    });
  }

  // ---- 4. Перечень ЭСМ ----
  const measuresBody = document.getElementById('measuresBody');
  const measuresTotalEl = document.getElementById('measuresTotal');
  const rowTpl = document.getElementById('measureRowTpl');

  function renumber() {
    measuresBody.querySelectorAll('.measure-row').forEach((row, i) => {
      row.querySelector('.row-num').textContent = `${i + 1}.`;
    });
  }
  function updateMeasures() {
    let total = 0, any = false;
    measuresBody.querySelectorAll('[data-role="measure-effect"]').forEach((el) => {
      const v = parseNum(el.value);
      if (Number.isFinite(v)) { total += v; any = true; }
    });
    measuresTotalEl.textContent = any ? fmt(total) : '—';
  }
  function autoGrow(el) {
    el.style.height = 'auto';
    el.style.height = el.scrollHeight + 2 + 'px';
  }

  form.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    if (btn.dataset.action === 'add-measure') {
      measuresBody.appendChild(rowTpl.content.cloneNode(true));
      renumber();
      measuresBody.lastElementChild.querySelector('textarea').focus();
    } else if (btn.dataset.action === 'remove-measure') {
      const rows = measuresBody.querySelectorAll('.measure-row');
      const row = btn.closest('.measure-row');
      if (rows.length > 1) row.remove();
      else row.querySelectorAll('input, textarea').forEach((el) => { el.value = ''; });
      renumber();
      updateMeasures();
    }
  });

  form.addEventListener('input', (e) => {
    const t = e.target;
    if (t.closest('.has-error')) t.closest('.has-error').classList.remove('has-error');
    if (t.matches('[data-role="balance"], [data-role="tep-total"]')) updateBalance();
    if (t.matches('[data-role="tep-total"]')) updateSection5();
    if (t.matches('[data-role="measure-effect"]')) updateMeasures();
    if (t.matches('textarea[name="measure_name"]')) autoGrow(t);
  });
  form.addEventListener('change', (e) => {
    if (e.target.type === 'radio') updateDepends();
  });

  // Не теряем данные при случайном уходе со страницы
  let dirty = false;
  form.addEventListener('input', () => { dirty = true; });
  form.addEventListener('submit', () => { dirty = false; });
  window.addEventListener('beforeunload', (e) => {
    if (dirty) { e.preventDefault(); e.returnValue = ''; }
  });

  // Подсветка текущего раздела в навигации
  const navLinks = [...document.querySelectorAll('.section-nav a')];
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        navLinks.forEach((a) => a.classList.toggle('current', a.getAttribute('href') === '#' + entry.target.id));
      });
    }, { rootMargin: '-40% 0px -55% 0px' });
    form.querySelectorAll('section.card[id]').forEach((s) => io.observe(s));
  }

  // Сообщение об успешном сохранении убираем само
  document.querySelectorAll('.flash-success').forEach((el) => setTimeout(() => el.remove(), 5000));

  // Прокрутка к первой ошибке
  const firstError = form.querySelector('.has-error');
  if (firstError) firstError.scrollIntoView({ block: 'center' });

  measuresBody.querySelectorAll('textarea').forEach(autoGrow);
  updateDepends();
  updateBalance();
  updateSection5();
  updateMeasures();
})();
