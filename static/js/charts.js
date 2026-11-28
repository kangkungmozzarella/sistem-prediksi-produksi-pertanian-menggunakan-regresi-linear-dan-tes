/* Pembungkus tipis Plotly supaya semua grafik memakai gaya yang sama. */
(function () {
  'use strict';

  var css = getComputedStyle(document.documentElement);
  function token(name) { return css.getPropertyValue(name).trim(); }

  var color = {
    actual: token('--series-actual'),
    lr: token('--series-lr'),
    tes: token('--series-tes'),
    train: token('--series-train'),
    grid: token('--grid'),
    border: token('--border'),
    ink2: token('--ink-2'),
    muted: token('--muted'),
    accentSoft: token('--accent-soft'),
    surface2: token('--surface-2')
  };

  function merge(target, source) {
    Object.keys(source || {}).forEach(function (key) {
      var v = source[key];
      if (v && typeof v === 'object' && !Array.isArray(v)) {
        target[key] = merge(target[key] || {}, v);
      } else {
        target[key] = v;
      }
    });
    return target;
  }

  function axis(title) {
    return {
      title: title ? { text: title, font: { size: 12, color: color.muted } } : undefined,
      gridcolor: color.grid,
      linecolor: color.border,
      zeroline: false,
      tickfont: { size: 11.5, color: color.muted },
      automargin: true
    };
  }

  function layout(extra) {
    return merge({
      font: { family: 'IBM Plex Sans, system-ui, sans-serif', size: 12, color: color.ink2 },
      paper_bgcolor: 'rgba(0,0,0,0)',
      plot_bgcolor: 'rgba(0,0,0,0)',
      margin: { l: 8, r: 8, t: 8, b: 8 },
      xaxis: axis(),
      yaxis: axis('Ton'),
      showlegend: false,
      hovermode: 'x unified',
      hoverlabel: { bgcolor: '#fff', bordercolor: color.border, font: { size: 12 } }
    }, extra);
  }

  function line(name, x, y, c, opts) {
    return merge({
      type: 'scatter', mode: 'lines', name: name, x: x, y: y,
      line: { color: c, width: 1.8 },
      hovertemplate: '%{y:.2f} ton<extra>' + name + '</extra>'
    }, opts);
  }

  function plot(id, traces, extraLayout) {
    var el = document.getElementById(id);
    if (!el || !window.Plotly) return;
    Plotly.newPlot(el, traces, layout(extraLayout), { displayModeBar: false, responsive: true });
  }

  /* Persegi abu-abu untuk menandai rentang data uji */
  function band(x0, x1, label) {
    return {
      shapes: [{
        type: 'rect', xref: 'x', yref: 'paper', x0: x0, x1: x1, y0: 0, y1: 1,
        fillcolor: color.surface2, line: { width: 0 }, layer: 'below'
      }],
      annotations: label ? [{
        xref: 'x', yref: 'paper', x: x0, y: 1, xanchor: 'left', yanchor: 'top',
        text: label, showarrow: false, font: { size: 11, color: color.muted }, xshift: 6, yshift: -4
      }] : []
    };
  }

  window.Charts = { color: color, line: line, plot: plot, band: band, merge: merge };
})();
