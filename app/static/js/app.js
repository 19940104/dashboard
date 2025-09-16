// app/static/js/app.js
// 共用圖表小工具：避免每頁重複樣板程式

function lineChart(ctxId, labels, datasets) {
  const ctx = document.getElementById(ctxId).getContext('2d');
  return new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: datasets.map(ds => ({
        label: ds.label,
        data: ds.data,
        fill: false
      }))
    },
    options: { responsive: true, maintainAspectRatio: false }
  });
}

function barChart(ctxId, labels, datasets) {
  const ctx = document.getElementById(ctxId).getContext('2d');
  return new Chart(ctx, {
    type: 'bar',
    data: { labels, datasets },
    options: { responsive: true, maintainAspectRatio: false }
  });
}

function hbarChart(ctxId, labels, datasets) {
  const ctx = document.getElementById(ctxId).getContext('2d');
  return new Chart(ctx, {
    type: 'bar',
    data: { labels, datasets },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false
    }
  });
}

function pieChart(ctxId, labels, series) {
  const ctx = document.getElementById(ctxId).getContext('2d');
  return new Chart(ctx, {
    type: 'pie',
    data: { labels, datasets: [{ data: series }] },
    options: { responsive: true, maintainAspectRatio: false }
  });
}
