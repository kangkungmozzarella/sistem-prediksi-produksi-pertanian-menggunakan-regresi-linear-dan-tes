/* Perilaku kecil yang dipakai di banyak halaman. Tanpa dependensi. */
(function () {
  'use strict';

  // Tombol dengan data-open="id" membuka <dialog id="id">
  document.addEventListener('click', function (e) {
    var opener = e.target.closest('[data-open]');
    if (opener) {
      var dialog = document.getElementById(opener.dataset.open);
      if (dialog) {
        // Isi field dari data-fill-* (dipakai untuk form edit)
        Object.keys(opener.dataset).forEach(function (key) {
          if (key.indexOf('fill') !== 0) return;
          var name = key.slice(4).replace(/^./, function (c) { return c.toLowerCase(); })
            .replace(/[A-Z]/g, function (c) { return '_' + c.toLowerCase(); });
          var field = dialog.querySelector('[name="' + name + '"]');
          if (field) field.value = opener.dataset[key];
          var text = dialog.querySelector('[data-text="' + name + '"]');
          if (text) text.textContent = opener.dataset[key];
        });
        if (opener.dataset.action) {
          var form = dialog.querySelector('form');
          if (form) form.action = opener.dataset.action;
        }
        dialog.showModal();
      }
      return;
    }
    if (e.target.closest('[data-close]')) {
      var d = e.target.closest('dialog');
      if (d) d.close();
      return;
    }
    // Klik di backdrop menutup dialog
    if (e.target.tagName === 'DIALOG') e.target.close();

    var dismiss = e.target.closest('[data-dismiss]');
    if (dismiss) dismiss.closest('.alert').remove();
  });

  // Pencarian tabel: <input data-filter="tableId">
  document.querySelectorAll('[data-filter]').forEach(function (input) {
    var table = document.getElementById(input.dataset.filter);
    var counter = document.querySelector('[data-count="' + input.dataset.filter + '"]');
    if (!table) return;
    var rows = Array.prototype.slice.call(table.tBodies[0].rows);
    input.addEventListener('input', function () {
      var q = input.value.trim().toLowerCase();
      var shown = 0;
      rows.forEach(function (row) {
        var match = !q || row.textContent.toLowerCase().indexOf(q) !== -1;
        row.hidden = !match;
        if (match) shown++;
      });
      if (counter) counter.textContent = shown;
    });
  });

  // Pengurutan tabel: <button class="sort" data-col="2" data-type="num">
  document.querySelectorAll('table [data-col]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var table = btn.closest('table');
      var col = Number(btn.dataset.col);
      var numeric = btn.dataset.type === 'num';
      var asc = btn.dataset.dir !== 'asc';
      table.querySelectorAll('[data-col]').forEach(function (b) {
        delete b.dataset.dir;
        b.closest('th').removeAttribute('aria-sort');
      });
      btn.dataset.dir = asc ? 'asc' : 'desc';
      btn.closest('th').setAttribute('aria-sort', asc ? 'ascending' : 'descending');
      var body = table.tBodies[0];
      var rows = Array.prototype.slice.call(body.rows);
      rows.sort(function (a, b) {
        var x = a.cells[col].dataset.value || a.cells[col].textContent.trim();
        var y = b.cells[col].dataset.value || b.cells[col].textContent.trim();
        var r = numeric ? parseFloat(x.replace(/,/g, '')) - parseFloat(y.replace(/,/g, '')) : x.localeCompare(y);
        return asc ? r : -r;
      });
      rows.forEach(function (row) { body.appendChild(row); });
    });
  });

  // Konfirmasi sebelum submit: <form data-confirm="Pesan">
  document.addEventListener('submit', function (e) {
    var msg = e.target.dataset.confirm;
    if (msg && !window.confirm(msg)) e.preventDefault();
  });
})();
