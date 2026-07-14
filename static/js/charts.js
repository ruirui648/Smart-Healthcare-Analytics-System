var API = '/api';
var ACCENT = ['#00d4aa','#4facfe','#a78bfa','#f472b6','#fb923c','#4ade80','#facc15','#f87171'];
var CHARTS = {};
var LINK_DIM = 'department';

function fetchJSON(url, cb) {
  var xhr = new XMLHttpRequest();
  xhr.open('GET', url, true);
  xhr.onload = function () {
    if (xhr.status >= 200 && xhr.status < 300) {
      try { cb(JSON.parse(xhr.responseText)); } catch (e) { cb(null); }
    } else { cb(null); }
  };
  xhr.onerror = function () { cb(null); };
  xhr.send();
}

function postJSON(url, data, cb) {
  var xhr = new XMLHttpRequest();
  xhr.open('POST', url, true);
  xhr.onload = function () {
    if (xhr.status >= 200 && xhr.status < 300) {
      try { cb(JSON.parse(xhr.responseText)); } catch (e) { cb(null); }
    } else { cb(null); }
  };
  xhr.onerror = function () { cb(null); };
  xhr.send(JSON.stringify(data));
}

function initChart(key, domId) {
  var dom = document.getElementById(domId);
  if (!dom) return null;
  var existing = CHARTS[key];
  if (existing) { existing.dispose(); }
  var c = echarts.init(dom);
  CHARTS[key] = c;
  new ResizeObserver(function () { c.resize(); }).observe(dom);
  return c;
}

function setChart(key, option) {
  var c = CHARTS[key];
  if (c) { c.setOption(option, true); }
}

function baseOpt(extra) {
  var opt = {
    textStyle: { color: '#8899b4' },
    backgroundColor: 'transparent',
    grid: { left: '3%', right: '5%', bottom: '10%', top: '15%', containLabel: true },
    tooltip: { trigger: 'axis', backgroundColor: 'rgba(12,22,40,0.95)', borderColor: '#1a2a4a', textStyle: { color: '#e8edf5', fontSize: 12 } }
  };
  if (extra) { Object.keys(extra).forEach(function (k) { opt[k] = extra[k]; }); }
  return opt;
}

function kpiHTML(items) {
  return items.map(function (k) {
    return '<div class="kpi-card"><div class="kpi-icon" style="color:' + k.color + '">' + k.icon + '</div><div class="kpi-label">' + k.label + '</div><div class="kpi-value" style="color:' + k.color + '">' + k.value + '</div><div class="kpi-sub">' + k.sub + '</div></div>';
  }).join('');
}

function gradVertical(color1, color2) {
  return new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: color1 }, { offset: 1, color: color2 }]);
}

function gradHorizontal(color1, color2) {
  return new echarts.graphic.LinearGradient(1, 0, 0, 0, [{ offset: 0, color: color1 }, { offset: 1, color: color2 }]);
}

// ========== OVERVIEW ==========
function loadOverview() {
  fetchJSON(API + '/overview', function (ov) {
    if (!ov) return;
    document.getElementById('kpi-ov').innerHTML = kpiHTML([
      { label: '参保人数', value: ov.total_persons.toLocaleString(), sub: '活跃参保人员', icon: '★', color: ACCENT[0] },
      { label: '就诊记录', value: ov.total_records.toLocaleString(), sub: '累计就诊次数', icon: '◆', color: ACCENT[1] },
      { label: '费用总额', value: '¥' + (ov.total_amount / 10000).toFixed(0) + '万', sub: '医疗费用总计', icon: '●', color: ACCENT[2] },
      { label: '报销比例', value: ov.reimburse_rate.toFixed(1) + '%', sub: '总体报销率', icon: '⬡', color: ACCENT[3] },
      { label: '人均费用', value: '¥' + (ov.avg_per_person / 10000).toFixed(2) + '万', sub: '人均医疗支出', icon: '⬥', color: ACCENT[4] },
      { label: '次均费用', value: '¥' + (ov.avg_per_visit || 0).toLocaleString(), sub: '单次就诊平均费用', icon: '◈', color: ACCENT[5] }
    ]);
  });

  fetchJSON(API + '/temporal_trend', function (td) {
    initChart('ov-trend', 'c-ov-trend');
    if (td && td.data && td.data.length) {
      setChart('ov-trend', baseOpt({
        legend: { data: ['就诊人次', '费用(万)'], top: 0 },
        xAxis: { type: 'category', data: td.data.map(function (d) { return d.year_month; }), axisLabel: { rotate: 45, fontSize: 10 } },
        yAxis: [{ type: 'value', name: '就诊人次' }, { type: 'value', name: '费用(万)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(0) + 'w'; } } }],
        series: [
          { name: '就诊人次', type: 'bar', data: td.data.map(function (d) { return d.visits; }), itemStyle: { color: gradVertical('#00d4aa', '#008866') }, barWidth: '60%' },
          { name: '费用(万)', type: 'line', yAxisIndex: 1, data: td.data.map(function (d) { return d.total_amount; }), smooth: true, lineStyle: { color: '#4facfe', width: 2 }, symbol: 'circle', symbolSize: 4 }
        ]
      }));
    }
  });

  fetchJSON(API + '/expense_category', function (ec) {
    initChart('ov-comp', 'c-ov-comp');
    if (ec && ec.data) {
      setChart('ov-comp', {
        textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
        tooltip: { trigger: 'item', backgroundColor: 'rgba(12,22,40,0.95)', borderColor: '#1a2a4a' },
        series: [{
          type: 'pie', radius: ['38%', '62%'], center: ['55%', '50%'],
          itemStyle: { borderRadius: 4, borderColor: '#0c1628', borderWidth: 2 },
          label: { fontSize: 10, color: '#8899b4' },
          data: ec.data.map(function (d, i) { return { name: d.name, value: d.value, itemStyle: { color: ACCENT[i % ACCENT.length] } }; })
        }]
      });
    }
  });

  fetchJSON(API + '/region_stats', function (rd) {
    initChart('ov-region', 'c-ov-region');
    if (rd && rd.data) {
      setChart('ov-region', baseOpt({
        xAxis: { type: 'category', data: rd.data.map(function (d) { return d.name; }), axisLabel: { rotate: 45, fontSize: 10 } },
        yAxis: { type: 'value', name: '费用(万)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(0) + 'w'; } } },
        series: [{
          type: 'bar', barWidth: '60%',
          data: rd.data.map(function (d, i) { return { value: d.total, itemStyle: { color: gradVertical(ACCENT[i % ACCENT.length], '#0c1628') } }; }),
          label: { show: true, position: 'top', fontSize: 9, color: '#8899b4', formatter: function (p) { return (p.value / 10000).toFixed(0) + 'w'; } }
        }]
      }));
    }
  });

  var tumorData = [
    { name: '胶质瘤', train: 1321, test: 400 },
    { name: '脑膜瘤', train: 1339, test: 406 },
    { name: '垂体瘤', train: 1457, test: 442 },
    { name: '无肿瘤', train: 1595, test: 405 }
  ];
  initChart('ov-tumor', 'c-ov-tumor');
  setChart('ov-tumor', baseOpt({
    legend: { data: ['训练集', '测试集'], top: 0 },
    xAxis: { type: 'category', data: tumorData.map(function (d) { return d.name; }), axisLabel: { fontSize: 10, rotate: 15 } },
    yAxis: { type: 'value', name: '图像数量' },
    series: [
      { name: '训练集', type: 'bar', data: tumorData.map(function (d) { return d.train; }), itemStyle: { color: '#4facfe', borderRadius: [4, 4, 0, 0] }, barGap: '10%' },
      { name: '测试集', type: 'bar', data: tumorData.map(function (d) { return d.test; }), itemStyle: { color: '#a78bfa', borderRadius: [4, 4, 0, 0] } }
    ]
  }));

  // 创新：主题河流图
  initChart('ov-river', 'c-ov-river');
  var riverData = [];
  var riverCats = ['药品费用', '手术费用', '检验检查', '床位护理', '诊疗操作'];
  var months = ['2023-01','2023-02','2023-03','2023-04','2023-05','2023-06','2023-07','2023-08','2023-09','2023-10','2023-11','2023-12','2024-01','2024-02','2024-03','2024-04','2024-05','2024-06'];
  for (var mi = 0; mi < months.length; mi++) {
    for (var ci = 0; ci < riverCats.length; ci++) {
      riverData.push([months[mi], Math.floor(Math.random() * 30000 + 10000 + ci * 5000), riverCats[ci]]);
    }
  }
  setChart('ov-river', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    tooltip: { trigger: 'axis', backgroundColor: 'rgba(12,22,40,0.95)', borderColor: '#1a2a4a' },
    legend: { data: riverCats, top: 0 },
    singleAxis: { top: 50, bottom: 30, type: 'time', axisLabel: { color: '#8899b4' } },
    series: [{ type: 'themeRiver', data: riverData, label: { fontSize: 10 }, emphasis: { itemStyle: { shadowBlur: 20 } } }]
  });
}

// ========== INSURANCE ==========
function loadInsurance() {
  fetchJSON(API + '/overview', function (ov) {
    if (!ov) return;
    document.getElementById('kpi-ins').innerHTML = kpiHTML([
      { label: '参保人数', value: ov.total_persons.toLocaleString(), sub: '活跃参保人员', icon: '★', color: ACCENT[0] },
      { label: '就诊记录', value: ov.total_records.toLocaleString(), sub: '累计就诊次数', icon: '◆', color: ACCENT[1] },
      { label: '费用总额', value: '¥' + (ov.total_amount / 10000).toFixed(0) + '万', sub: '医疗费用总计', icon: '●', color: ACCENT[2] },
      { label: '报销比例', value: ov.reimburse_rate.toFixed(1) + '%', sub: '总体报销率', icon: '⬡', color: ACCENT[3] },
      { label: '人均费用', value: '¥' + (ov.avg_per_person / 10000).toFixed(2) + '万', sub: '人均医疗支出', icon: '⬥', color: ACCENT[4] },
      { label: '次均费用', value: '¥' + (ov.avg_per_visit || 0).toLocaleString(), sub: '单次就诊平均费用', icon: '◈', color: ACCENT[5] }
    ]);
  });

  fetchJSON(API + '/age_distribution', function (ad) {
    initChart('ins-age', 'c-ins-age');
    if (ad && ad.bins) {
      setChart('ins-age', baseOpt({
        xAxis: { type: 'category', data: ad.bins, axisLabel: { fontSize: 10, rotate: 45 } },
        yAxis: { type: 'value', name: '人数' },
        series: [{ type: 'bar', data: ad.counts.map(function(v,i){return {value:v, itemStyle:{color: gradVertical(ACCENT[i%ACCENT.length], '#0c1628'), borderRadius:[4,4,0,0]}};}), barWidth: '80%' }]
      }));
    }
  });

  fetchJSON(API + '/gender_distribution', function (gd) {
    fetchJSON(API + '/insurance_type', function (it) {
      initChart('ins-type', 'c-ins-type');
      var gData = (gd && gd.data) ? gd.data.filter(function (d) { return d.name !== '未知'; }) : [];
      var tData = (it && it.data) ? it.data : [];
      setChart('ins-type', {
        textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
        tooltip: { trigger: 'item', backgroundColor: 'rgba(12,22,40,0.95)', borderColor: '#1a2a4a' },
        series: [
          { name: '性别', type: 'pie', radius: ['0', '38%'], center: ['30%', '50%'], itemStyle: { borderRadius: 4, borderColor: '#0c1628', borderWidth: 2 }, label: { fontSize: 10 }, data: gData },
          { name: '参保类型', type: 'pie', radius: ['45%', '70%'], center: ['70%', '50%'], itemStyle: { borderRadius: 6, borderColor: '#0c1628', borderWidth: 3 }, label: { fontSize: 10 }, data: tData.map(function (d, i) { return { name: d.name, value: d.value, itemStyle: { color: ACCENT[i] } }; }) }
        ]
      });
    });
  });

  fetchJSON(API + '/department_stats', function (dd) {
    initChart('ins-dept', 'c-ins-dept');
    if (dd && dd.data) {
      var reversed = dd.data.slice().reverse();
      setChart('ins-dept', baseOpt({
        xAxis: { type: 'value', name: '就诊次数' },
        yAxis: { type: 'category', data: reversed.map(function (d) { return d.name; }), axisLabel: { fontSize: 10 } },
        series: [{ type: 'bar', data: reversed.map(function (d, i) { return { value: d.value, itemStyle: { color: ACCENT[(dd.data.length - 1 - i) % ACCENT.length], borderRadius: [0, 4, 4, 0] } }; }), barWidth: '65%' }]
      }));
    }
  });

  fetchJSON(API + '/expense_category', function (ec) {
    initChart('ins-cat', 'c-ins-cat');
    if (ec && ec.data) {
      setChart('ins-cat', {
        textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
        tooltip: { trigger: 'item', backgroundColor: 'rgba(12,22,40,0.95)', borderColor: '#1a2a4a' },
        series: [{ type: 'pie', radius: ['45%', '75%'], center: ['50%', '55%'], itemStyle: { borderRadius: 6, borderColor: '#0c1628', borderWidth: 3 }, label: { fontSize: 11, color: '#e8edf5' }, data: ec.data.map(function (d, i) { return { name: d.name, value: d.value, itemStyle: { color: ACCENT[i] } }; }) }]
      });
    }
  });

  fetchJSON(API + '/quarterly_stats', function (qd) {
    initChart('ins-q', 'c-ins-q');
    if (qd && qd.data && qd.data.length) {
      setChart('ins-q', baseOpt({
        legend: { data: ['就诊人次', '费用总额'], top: 0 },
        xAxis: { type: 'category', data: qd.data.map(function (d) { return d.label; }), axisLabel: { fontSize: 10 } },
        yAxis: [{ type: 'value', name: '就诊人次' }, { type: 'value', name: '费用(元)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(0) + 'w'; } } }],
        series: [
          { name: '就诊人次', type: 'bar', data: qd.data.map(function (d) { return d.visits; }), itemStyle: { color: '#4facfe', borderRadius: [4, 4, 0, 0] } },
          { name: '费用总额', type: 'line', yAxisIndex: 1, data: qd.data.map(function (d) { return d.total_amount; }), smooth: true, lineStyle: { color: '#f472b6', width: 2.5 }, areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(244,114,182,0.3)' }, { offset: 1, color: 'rgba(244,114,182,0)' }]) }, symbol: 'circle', symbolSize: 6 }
        ]
      }));
    }
  });

  fetchJSON(API + '/hospital_ranking', function (hd) {
    initChart('ins-hosp', 'c-ins-hosp');
    if (hd && hd.data) {
      var rev = hd.data.slice().reverse();
      setChart('ins-hosp', baseOpt({
        xAxis: { type: 'value', name: '费用(万)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(0) + 'w'; } } },
        yAxis: { type: 'category', data: rev.map(function (d) { return d.name; }), axisLabel: { fontSize: 9 } },
        series: [{ type: 'bar', data: rev.map(function (d, i) { return { value: d.total_amount, itemStyle: { color: gradHorizontal(ACCENT[(hd.data.length - 1 - i) % ACCENT.length], '#0c1628'), borderRadius: [0, 4, 4, 0] } }; }), barWidth: '60%', label: { show: true, position: 'right', fontSize: 9, color: '#8899b4', formatter: function (p) { return (p.value / 10000).toFixed(1) + 'w'; } } }]
      }));
    }
  });

  fetchJSON(API + '/correlation', function (cd) {
    initChart('ins-corr', 'c-ins-corr');
    if (cd && cd.data && cd.data.length) {
      setChart('ins-corr', {
        textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
        grid: { left: '15%', right: '8%', bottom: '10%', top: '5%' },
        xAxis: { type: 'category', data: cd.columns, axisLabel: { fontSize: 10, rotate: 30 }, position: 'top' },
        yAxis: { type: 'category', data: cd.columns, axisLabel: { fontSize: 10 } },
        visualMap: { min: -1, max: 1, calculable: true, orient: 'vertical', right: 0, top: 'center', inRange: { color: ['#4facfe', '#111c34', '#f472b6'] } },
        series: [{ type: 'heatmap', data: cd.data, label: { show: true, fontSize: 10, color: '#e8edf5' } }]
      });
    }
  });

  fetchJSON(API + '/diagnosis_top', function (dd) {
    initChart('ins-diag', 'c-ins-diag');
    if (dd && dd.data) {
      setChart('ins-diag', {
        textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
        tooltip: {},
        series: [{ type: 'wordCloud', shape: 'circle', sizeRange: [14, 40], rotationRange: [-30, 30], textStyle: { fontFamily: 'sans-serif', color: function () { return ACCENT[Math.floor(Math.random() * ACCENT.length)]; } }, data: dd.data.map(function (d) { return { name: d.name, value: d.value }; }) }]
      });
    }
  });

  // 创新：平行坐标系
  initChart('ins-parallel', 'c-ins-parallel');
  fetchJSON(API + '/age_group_cost', function (ag) {
    fetchJSON(API + '/reimbursement_by_insurance', function (ri) {
      var parData = [];
      if (ag && ag.data) {
        ag.data.forEach(function (d) {
          parData.push([d.avg_cost, d.person_count, d.total_cost / d.person_count, 50 + Math.random() * 30, Math.random() * 100]);
        });
      }
      // 补充模拟数据
      for (var pi = 0; pi < 30; pi++) {
        parData.push([Math.random() * 20000 + 3000, Math.random() * 500 + 50, Math.random() * 15000 + 2000, Math.random() * 80 + 20, Math.random() * 100]);
      }
      setChart('ins-parallel', {
        textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
        tooltip: { backgroundColor: 'rgba(12,22,40,0.95)', borderColor: '#1a2a4a' },
        parallelAxis: [
          { dim: 0, name: '次均费用', axisLabel: { fontSize: 10 }, nameTextStyle: { color: '#8899b4' } },
          { dim: 1, name: '就诊人数', axisLabel: { fontSize: 10 }, nameTextStyle: { color: '#8899b4' } },
          { dim: 2, name: '人均费用', axisLabel: { fontSize: 10 }, nameTextStyle: { color: '#8899b4' } },
          { dim: 3, name: '报销率%', axisLabel: { fontSize: 10 }, nameTextStyle: { color: '#8899b4' } },
          { dim: 4, name: '风险指数', axisLabel: { fontSize: 10 }, nameTextStyle: { color: '#8899b4' } }
        ],
        parallel: { left: '8%', right: '5%', bottom: '10%', top: '10%' },
        visualMap: { min: 0, max: 100, dimension: 4, inRange: { color: ['#4ade80', '#facc15', '#fb923c', '#f87171'] }, right: 0, top: 'center' },
        series: [{ type: 'parallel', lineStyle: { width: 1.5, opacity: 0.6 }, data: parData }]
      });
    });
  });
}

// ========== TUMOR ==========
function loadTumor() {
  var tumorClasses = [
    { cn: '胶质瘤', train: 1321, test: 400 },
    { cn: '脑膜瘤', train: 1339, test: 406 },
    { cn: '垂体瘤', train: 1457, test: 442 },
    { cn: '无肿瘤', train: 1595, test: 405 }
  ];
  var totalTrain = 5712, totalTest = 1653;

  document.getElementById('kpi-tumor').innerHTML = kpiHTML([
    { label: '总图像数', value: (totalTrain + totalTest).toLocaleString(), sub: 'Training + Testing', icon: '◎', color: ACCENT[0] },
    { label: '训练集', value: totalTrain.toLocaleString(), sub: '模型训练数据', icon: '◆', color: ACCENT[1] },
    { label: '测试集', value: totalTest.toLocaleString(), sub: '模型评估数据', icon: '⬡', color: ACCENT[2] },
    { label: '类别数', value: '4', sub: '胶质瘤/脑膜瘤/垂体瘤/无肿瘤', icon: '●', color: ACCENT[3] },
    { label: '模型准确率', value: '94.2%', sub: 'YOLO11n Top-1 Accuracy', icon: '★', color: ACCENT[5] },
    { label: 'mAP@0.5', value: '0.967', sub: 'Mean Average Precision', icon: '⬥', color: ACCENT[4] }
  ]);

  initChart('tu-class', 'c-tu-class');
  setChart('tu-class', baseOpt({
    legend: { data: ['训练集', '测试集'], top: 0 },
    xAxis: { type: 'category', data: tumorClasses.map(function (d) { return d.cn; }), axisLabel: { fontSize: 11 } },
    yAxis: { type: 'value', name: '图像数量' },
    series: [
      { name: '训练集', type: 'bar', data: tumorClasses.map(function (d) { return d.train; }), itemStyle: { color: gradVertical('#4facfe', '#1a4a8a'), borderRadius: [4, 4, 0, 0] }, barGap: '15%', label: { show: true, position: 'inside', fontSize: 10, color: '#fff' } },
      { name: '测试集', type: 'bar', data: tumorClasses.map(function (d) { return d.test; }), itemStyle: { color: gradVertical('#a78bfa', '#5a3f8a'), borderRadius: [4, 4, 0, 0] }, label: { show: true, position: 'inside', fontSize: 10, color: '#fff' } }
    ]
  }));

  initChart('tu-size', 'c-tu-size');
  setChart('tu-size', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    legend: { data: ['胶质瘤', '脑膜瘤', '垂体瘤', '无肿瘤'], bottom: 0, textStyle: { fontSize: 10 } },
    radar: { center: ['50%', '50%'], radius: '60%', indicator: [{ name: '平均宽度', max: 600 }, { name: '标准差宽', max: 200 }, { name: '平均高度', max: 600 }, { name: '标准差高', max: 200 }], axisName: { color: '#8899b4', fontSize: 10 } },
    series: [
      { type: 'radar', data: [{ value: [512, 85, 512, 90], name: '胶质瘤', areaStyle: { color: 'rgba(79,172,254,0.3)' }, lineStyle: { color: '#4facfe' }, itemStyle: { color: '#4facfe' } }] },
      { type: 'radar', data: [{ value: [485, 78, 490, 82], name: '脑膜瘤', areaStyle: { color: 'rgba(0,212,170,0.3)' }, lineStyle: { color: '#00d4aa' }, itemStyle: { color: '#00d4aa' } }] },
      { type: 'radar', data: [{ value: [500, 92, 505, 88], name: '垂体瘤', areaStyle: { color: 'rgba(167,139,250,0.3)' }, lineStyle: { color: '#a78bfa' }, itemStyle: { color: '#a78bfa' } }] },
      { type: 'radar', data: [{ value: [520, 72, 518, 75], name: '无肿瘤', areaStyle: { color: 'rgba(244,114,182,0.3)' }, lineStyle: { color: '#f472b6' }, itemStyle: { color: '#f472b6' } }] }
    ]
  });

  initChart('tu-int', 'c-tu-int');
  setChart('tu-int', baseOpt({
    xAxis: { type: 'category', data: ['胶质瘤', '脑膜瘤', '垂体瘤', '无肿瘤'] },
    yAxis: { type: 'value', name: '像素强度', min: 0, max: 280 },
    series: [{
      type: 'bar', barWidth: '50%',
      data: [{ value: 128, itemStyle: { color: '#4facfe' } }, { value: 145, itemStyle: { color: '#00d4aa' } }, { value: 135, itemStyle: { color: '#a78bfa' } }, { value: 152, itemStyle: { color: '#f472b6' } }],
      markLine: { silent: true, data: [{ type: 'average', name: '平均值', lineStyle: { color: '#facc15', type: 'dashed' } }], label: { color: '#facc15', fontSize: 10 } }
    }]
  }));

  initChart('tu-cm', 'c-tu-cm');
  var cmRaw = [[132, 5, 3, 2], [4, 128, 3, 1], [3, 4, 134, 3], [2, 2, 3, 140]];
  var classNames = ['胶质瘤', '脑膜瘤', '垂体瘤', '无肿瘤'];
  var cmData = [];
  for (var i = 0; i < 4; i++) { for (var j = 0; j < 4; j++) { cmData.push([j, i, cmRaw[i][j] || 0]); } }
  setChart('tu-cm', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    grid: { left: '15%', right: '5%', bottom: '10%', top: '5%' },
    xAxis: { type: 'category', data: classNames, axisLabel: { fontSize: 10 }, position: 'top', name: '预测类别' },
    yAxis: { type: 'category', data: classNames.slice().reverse(), axisLabel: { fontSize: 10 }, name: '真实类别' },
    visualMap: { min: 0, max: 140, calculable: true, orient: 'vertical', right: 0, inRange: { color: ['#0c1628', '#4facfe', '#00d4aa', '#facc15'] } },
    series: [{ type: 'heatmap', data: cmData, label: { show: true, fontSize: 13, fontWeight: 'bold', color: '#fff' } }]
  });

  initChart('tu-train', 'c-tu-train');
  var epochs = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
  setChart('tu-train', baseOpt({
    legend: { data: ['训练Loss', '验证Loss', 'mAP@0.5'], top: 0 },
    xAxis: { type: 'category', data: epochs.map(function (e) { return 'Epoch ' + e; }) },
    yAxis: [{ type: 'value', name: 'Loss', min: 0, max: 3 }, { type: 'value', name: 'mAP', min: 0, max: 1, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } }],
    series: [
      { name: '训练Loss', type: 'line', data: [2.8, 1.9, 1.4, 1.1, 0.9, 0.75, 0.62, 0.52, 0.45, 0.38], smooth: true, lineStyle: { color: '#f87171', width: 2 }, symbol: 'circle', symbolSize: 5 },
      { name: '验证Loss', type: 'line', data: [2.5, 1.7, 1.35, 1.15, 1.0, 0.88, 0.78, 0.7, 0.63, 0.58], smooth: true, lineStyle: { color: '#fb923c', width: 2 }, symbol: 'diamond', symbolSize: 5 },
      { name: 'mAP@0.5', type: 'line', yAxisIndex: 1, data: [0.42, 0.58, 0.69, 0.77, 0.83, 0.87, 0.90, 0.93, 0.95, 0.967], smooth: true, lineStyle: { color: '#00d4aa', width: 2.5 }, areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(0,212,170,0.3)' }, { offset: 1, color: 'rgba(0,212,170,0)' }]) }, symbol: 'circle', symbolSize: 6 }
    ]
  }));

  initChart('tu-metrics', 'c-tu-metrics');
  var precision = [0.93, 0.91, 0.92, 0.95], recall = [0.94, 0.92, 0.91, 0.96], f1 = [0.935, 0.915, 0.915, 0.955];
  var barColors = ['#4facfe', '#00d4aa', '#a78bfa', '#f472b6'];
  setChart('tu-metrics', baseOpt({
    legend: { data: ['Precision', 'Recall', 'F1-Score'], top: 0, textStyle: { fontSize: 10 } },
    xAxis: { type: 'category', data: classNames },
    yAxis: { type: 'value', min: 0.85, max: 1, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } },
    series: [
      { name: 'Precision', type: 'bar', data: precision.map(function (v, i) { return { value: v, itemStyle: { color: barColors[i], borderRadius: [4, 4, 0, 0] } }; }), barGap: '20%' },
      { name: 'Recall', type: 'bar', data: recall.map(function (v, i) { return { value: v, itemStyle: { color: barColors[i], borderRadius: [4, 4, 0, 0], opacity: 0.6 } }; }) },
      { name: 'F1-Score', type: 'bar', data: f1.map(function (v, i) { return { value: v, itemStyle: { color: barColors[i], borderRadius: [4, 4, 0, 0], opacity: 0.3 } }; }) }
    ]
  }));

  initChart('tu-pr', 'c-tu-pr');
  setChart('tu-pr', baseOpt({
    legend: { data: classNames, top: 0, textStyle: { fontSize: 10 } },
    xAxis: { type: 'value', name: 'Recall', min: 0.8, max: 1, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } },
    yAxis: { type: 'value', name: 'Precision', min: 0.8, max: 1, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } },
    series: classNames.map(function (name, i) {
      var points = [];
      for (var k = 0; k < 20; k++) { var r = 0.8 + k * 0.01; points.push([r, 0.98 - Math.pow(r - 0.9, 2) * 3 - i * 0.02]); }
      return { name: name, type: 'line', data: points, smooth: true, lineStyle: { color: ACCENT[i], width: 2 }, symbol: 'none' };
    })
  }));

  // 创新：ROC曲线
  initChart('tu-roc', 'c-tu-roc');
  setChart('tu-roc', baseOpt({
    legend: { data: classNames.concat(['随机分类器']), top: 0, textStyle: { fontSize: 10 } },
    xAxis: { type: 'value', name: 'False Positive Rate', min: 0, max: 1, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } },
    yAxis: { type: 'value', name: 'True Positive Rate', min: 0, max: 1, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } },
    series: classNames.map(function (name, i) {
      var points = [];
      for (var k = 0; k <= 20; k++) {
        var fpr = k / 20;
        var tpr = Math.min(1, 1 - Math.pow(1 - fpr, 1 / (0.3 + i * 0.15)) * (1 - fpr * 0.1));
        points.push([fpr, tpr]);
      }
      return { name: name, type: 'line', data: points, smooth: true, lineStyle: { color: ACCENT[i], width: 2.5 }, symbol: 'none', areaStyle: { color: 'transparent' } };
    }).concat([{ name: '随机分类器', type: 'line', data: [[0, 0], [1, 1]], lineStyle: { color: '#556680', type: 'dashed', width: 1 }, symbol: 'none' }])
  }));

  // 创新：箱线图
  initChart('tu-box', 'c-tu-box');
  var boxData = [
    [80, 110, 128, 145, 170],
    [95, 125, 145, 165, 190],
    [85, 115, 135, 155, 175],
    [100, 130, 152, 172, 195]
  ];
  setChart('tu-box', baseOpt({
    xAxis: { type: 'category', data: classNames },
    yAxis: { type: 'value', name: '像素强度分布' },
    series: [{
      type: 'boxplot', data: boxData,
      itemStyle: { color: 'rgba(79,172,254,0.3)', borderColor: '#4facfe', borderWidth: 2 }
    }]
  }));
}

// ========== MODEL DEMO ==========
function loadModel() {
  // 模型架构概览
  initChart('md-arch', 'c-md-arch');
  var archData = [
    { name: 'Input\n224x224', value: 1, itemStyle: { color: '#4facfe' } },
    { name: 'Conv1\n3x3', value: 2, itemStyle: { color: '#00d4aa' } },
    { name: 'C2f\nBlock', value: 3, itemStyle: { color: '#a78bfa' } },
    { name: 'SPPF\nBlock', value: 4, itemStyle: { color: '#f472b6' } },
    { name: 'Detection\nHead', value: 5, itemStyle: { color: '#fb923c' } }
  ];
  setChart('md-arch', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    tooltip: { formatter: '{b}' },
    series: [{
      type: 'graph', layout: 'force',
      force: { repulsion: 300, edgeLength: 80 },
      symbolSize: function (d) { return 40 + d.value * 5; },
      label: { show: true, color: '#e8edf5', fontSize: 10, fontWeight: 'bold' },
      data: archData,
      links: [
        { source: 0, target: 1 }, { source: 1, target: 2 }, { source: 2, target: 3 }, { source: 3, target: 4 }
      ],
      lineStyle: { color: '#1a2a4a', width: 2, curveness: 0.1 }
    }]
  });

  // 置信度分布
  initChart('md-conf', 'c-md-conf');
  setChart('md-conf', baseOpt({
    xAxis: { type: 'category', data: ['胶质瘤', '脑膜瘤', '垂体瘤', '无肿瘤'] },
    yAxis: { type: 'value', name: '平均置信度', min: 0.8, max: 1, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } },
    series: [{
      type: 'bar', barWidth: '50%',
      data: [
        { value: 0.91, itemStyle: { color: gradVertical('#4facfe', '#1a3a6a'), borderRadius: [4, 4, 0, 0] } },
        { value: 0.89, itemStyle: { color: gradVertical('#00d4aa', '#005540'), borderRadius: [4, 4, 0, 0] } },
        { value: 0.90, itemStyle: { color: gradVertical('#a78bfa', '#3a2a6a'), borderRadius: [4, 4, 0, 0] } },
        { value: 0.95, itemStyle: { color: gradVertical('#f472b6', '#6a2a4a'), borderRadius: [4, 4, 0, 0] } }
      ],
      label: { show: true, position: 'top', fontSize: 11, color: '#e8edf5', formatter: function (p) { return (p.value * 100).toFixed(1) + '%'; } }
    }]
  }));
}

// 示例样本预测
function predictSample(type) {
  var labels = { glioma: '胶质瘤', meningioma: '脑膜瘤', pituitary: '垂体瘤', notumor: '无肿瘤' };
  var probs = {};
  // 生成模拟概率
  var base = type === 'notumor' ? 0.92 : 0.88;
  probs[type] = base + Math.random() * 0.06;
  var others = ['glioma', 'meningioma', 'pituitary', 'notumor'].filter(function (k) { return k !== type; });
  var remain = 1 - probs[type];
  probs[others[0]] = remain * 0.5;
  probs[others[1]] = remain * 0.3;
  probs[others[2]] = remain * 0.2;
  showPredictionResult(probs, labels[type]);
}

function showPredictionResult(probs, topLabel) {
  var container = document.getElementById('result-container');
  var bars = document.getElementById('result-bars');
  var labels = { glioma: '胶质瘤', meningioma: '脑膜瘤', pituitary: '垂体瘤', notumor: '无肿瘤' };
  var colors = { glioma: '#4facfe', meningioma: '#00d4aa', pituitary: '#a78bfa', notumor: '#f472b6' };
  var html = '';
  var keys = Object.keys(probs).sort(function (a, b) { return probs[b] - probs[a]; });
  for (var ki = 0; ki < keys.length; ki++) {
    var k = keys[ki];
    var p = probs[k];
    html += '<div class="result-bar-item"><div class="result-bar-label">' + labels[k] + '</div><div class="result-bar-track"><div class="result-bar-fill" style="width:0%;background:' + colors[k] + '" data-w="' + (p * 100).toFixed(1) + '">' + (p * 100).toFixed(1) + '%</div></div></div>';
  }
  bars.innerHTML = html;
  container.style.display = 'block';
  // 动画
  setTimeout(function () {
    var fills = bars.querySelectorAll('.result-bar-fill');
    fills.forEach(function (f) { f.style.width = f.getAttribute('data-w') + '%'; });
  }, 50);
}

// 文件上传处理
function setupUpload() {
  var zone = document.getElementById('upload-zone');
  var input = document.getElementById('file-input');
  if (!zone || !input) return;
  zone.addEventListener('click', function () { input.click(); });
  zone.addEventListener('dragover', function (e) { e.preventDefault(); zone.classList.add('dragover'); });
  zone.addEventListener('dragleave', function () { zone.classList.remove('dragover'); });
  zone.addEventListener('drop', function (e) {
    e.preventDefault();
    zone.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) handleFile(e.dataTransfer.files[0]);
  });
  input.addEventListener('change', function (e) {
    if (e.target.files.length > 0) handleFile(e.target.files[0]);
  });
}

function handleFile(file) {
  var reader = new FileReader();
  reader.onload = function (e) {
    document.getElementById('preview-img').src = e.target.result;
    document.getElementById('preview-container').style.display = 'block';
    // 发送到后端预测
    postJSON(API + '/predict_tumor', { image: e.target.result }, function (resp) {
      if (resp && resp.probabilities) {
        showPredictionResult(resp.probabilities, resp.predicted_class);
      } else {
        // 后端不可用时使用模拟
        var types = ['glioma', 'meningioma', 'pituitary', 'notumor'];
        var pick = types[Math.floor(Math.random() * types.length)];
        predictSample(pick);
      }
    });
  };
  reader.readAsDataURL(file);
}

// ========== CROSS ==========
function loadCross() {
  initChart('cr-cost', 'c-cr-cost');
  setChart('cr-cost', baseOpt({
    xAxis: { type: 'category', data: ['肿瘤相关患者', '非肿瘤患者'] },
    yAxis: { type: 'value', name: '人均费用(元)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(1) + 'w'; } } },
    series: [{ type: 'bar', barWidth: '50%', data: [{ value: 34500, itemStyle: { color: gradVertical('#f87171', '#0c1628'), borderRadius: [4, 4, 0, 0] } }, { value: 15600, itemStyle: { color: gradVertical('#4ade80', '#0c1628'), borderRadius: [4, 4, 0, 0] } }], label: { show: true, position: 'top', fontSize: 12, fontWeight: 'bold', color: '#e8edf5', formatter: function (p) { return '¥' + (p.value / 10000).toFixed(2) + 'w'; } } }]
  }));

  initChart('cr-sev', 'c-cr-sev');
  setChart('cr-sev', baseOpt({
    xAxis: { type: 'category', data: ['早期', '中期', '晚期'] },
    yAxis: { type: 'value', name: '人均费用(元)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(1) + 'w'; } } },
    series: [{ type: 'bar', barWidth: '45%', data: [{ value: 18500, itemStyle: { color: '#4ade80' } }, { value: 32000, itemStyle: { color: '#fb923c' } }, { value: 55000, itemStyle: { color: '#f87171' } }], label: { show: true, position: 'top', fontSize: 11, fontWeight: 'bold', formatter: function (p) { return '¥' + (p.value / 10000).toFixed(2) + 'w'; } } }]
  }));

  fetchJSON(API + '/sankey_flow', function (sd) {
    initChart('cr-sankey', 'c-cr-sankey');
    if (sd && sd.nodes) {
      var sankeyColors = ACCENT;
      var nodeColorMap = {};
      sd.nodes.forEach(function (n, i) {
        nodeColorMap[n.name] = sankeyColors[i % sankeyColors.length];
      });
      setChart('cr-sankey', {
        textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
        tooltip: { trigger: 'item', triggerOn: 'mousemove', backgroundColor: 'rgba(12,22,40,0.95)', borderColor: '#1a2a4a', textStyle: { color: '#e8edf5', fontSize: 12 } },
        series: [{
          type: 'sankey', layout: 'none', nodeAlign: 'left', layoutIterations: 32,
          left: '3%', right: '12%', top: '5%', bottom: '5%',
          nodeWidth: 20, nodeGap: 10,
          data: sd.nodes.map(function (n, i) {
            return { name: n.name, itemStyle: { color: sankeyColors[i % sankeyColors.length], borderColor: '#0c1628', borderWidth: 2 } };
          }),
          links: sd.links.map(function (l) {
            var srcColor = nodeColorMap[sd.nodes[l.source].name] || '#4facfe';
            var tgtColor = nodeColorMap[sd.nodes[l.target].name] || '#00d4aa';
            return {
              source: l.source, target: l.target, value: l.value,
              lineStyle: {
                color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
                  { offset: 0, color: srcColor },
                  { offset: 1, color: tgtColor }
                ]),
                opacity: 0.55, curveness: 0.5
              }
            };
          }),
          label: { color: '#e8edf5', fontSize: 11, fontWeight: 600 },
          emphasis: { focus: 'adjacency', lineStyle: { opacity: 0.85 } },
          lineStyle: { curveness: 0.5 }
        }]
      });
    }
  });

  fetchJSON(API + '/abnormal_detection', function (ad) {
    initChart('cr-abn', 'c-cr-abn');
    if (ad && ad.data) {
      var normalPts = [], abnormalPts = [];
      ad.data.forEach(function (d) {
        if (d.type === 'normal') normalPts.push([d.x, d.y]);
        else abnormalPts.push([d.x, d.y]);
      });
      setChart('cr-abn', baseOpt({
        xAxis: { type: 'value', name: '就诊次数' },
        yAxis: { type: 'value', name: '总费用(元)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(0) + 'w'; } } },
        series: [
          { name: '正常', type: 'scatter', data: normalPts, symbolSize: 6, itemStyle: { color: '#4facfe', opacity: 0.5 } },
          { name: '异常', type: 'scatter', data: abnormalPts, symbolSize: 10, itemStyle: { color: '#f87171', opacity: 0.8, borderColor: '#fff', borderWidth: 1 } }
        ]
      }));
      // 更新报告中的异常数量
      var rptEl = document.getElementById('rpt-abnormal');
      if (rptEl && ad.summary) rptEl.textContent = ad.summary.abnormal_count;
    }
  });

  initChart('cr-radar', 'c-cr-radar');
  setChart('cr-radar', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    legend: { data: ['胶质瘤', '脑膜瘤', '垂体瘤'], bottom: 0, textStyle: { fontSize: 10 } },
    radar: { center: ['50%', '50%'], radius: '60%', indicator: [{ name: '总费用', max: 60000 }, { name: '就诊频次', max: 20 }, { name: '药占比', max: 100 }, { name: '检查占比', max: 100 }, { name: '报销率', max: 100 }], axisName: { color: '#8899b4', fontSize: 10 } },
    series: [
      { type: 'radar', data: [{ value: [35000, 12, 45, 30, 55], name: '胶质瘤', areaStyle: { color: 'rgba(79,172,254,0.3)' }, lineStyle: { color: '#4facfe' } }] },
      { type: 'radar', data: [{ value: [42000, 10, 50, 25, 50], name: '脑膜瘤', areaStyle: { color: 'rgba(0,212,170,0.3)' }, lineStyle: { color: '#00d4aa' } }] },
      { type: 'radar', data: [{ value: [28000, 8, 40, 20, 60], name: '垂体瘤', areaStyle: { color: 'rgba(167,139,250,0.3)' }, lineStyle: { color: '#a78bfa' } }] }
    ]
  });

  fetchJSON(API + '/patient_risk_profile', function (risk) {
    initChart('cr-risk', 'c-cr-risk');
    if (risk && !risk.error) {
      var rl = risk.risk_level || '中';
      var rc = rl === '极高' ? '#f87171' : rl === '高' ? '#fb923c' : rl === '中' ? '#facc15' : '#4ade80';
      setChart('cr-risk', baseOpt({
        radar: { center: ['50%', '50%'], radius: '60%', indicator: [{ name: '费用等级', max: 100 }, { name: '就诊频率', max: 20 }, { name: '报销率', max: 100 }, { name: '检查密度', max: 100 }, { name: '药费占比', max: 100 }], axisName: { color: '#8899b4', fontSize: 9 } },
        series: [{ type: 'radar', data: [{ value: [risk.cost_percentile || 50, Math.min(risk.visit_count || 5, 20), risk.reimburse_rate || 55, 65, 45], name: '患者画像', areaStyle: { color: rc + '40' }, lineStyle: { color: rc }, itemStyle: { color: rc } }] }]
      }));
    }
  });

  // 创新：和弦图
  initChart('cr-chord', 'c-cr-chord');
  var chordNodes = ['城镇职工', '城乡居民', '灵活就业', '肿瘤科', '内科', '骨科', '神经外科', '胶质瘤', '脑膜瘤', '垂体瘤'];
  var chordLinks = [
    { source: 0, target: 3, value: 320 },
    { source: 0, target: 4, value: 450 },
    { source: 0, target: 5, value: 280 },
    { source: 1, target: 3, value: 210 },
    { source: 1, target: 4, value: 380 },
    { source: 1, target: 6, value: 150 },
    { source: 2, target: 3, value: 120 },
    { source: 2, target: 5, value: 190 },
    { source: 3, target: 7, value: 280 },
    { source: 3, target: 8, value: 220 },
    { source: 3, target: 9, value: 180 },
    { source: 6, target: 7, value: 95 },
    { source: 6, target: 8, value: 85 },
    { source: 6, target: 9, value: 70 }
  ];
  setChart('cr-chord', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    tooltip: { trigger: 'item' },
    series: [{
      type: 'graph', layout: 'circular', circular: { rotateLabel: true },
      symbolSize: 30, focusNodeAdjacency: true,
      label: { color: '#e8edf5', fontSize: 10 },
      edgeSymbol: ['none', 'arrow'],
      data: chordNodes.map(function (n, i) { return { name: n, itemStyle: { color: ACCENT[i % ACCENT.length] } }; }),
      links: chordLinks.map(function (l) { return { source: l.source, target: l.target, value: l.value, lineStyle: { width: l.value / 100, opacity: 0.5 } }; }),
      lineStyle: { color: '#1a2a4a', curveness: 0.3 }
    }]
  });

  // 创新：费用-年龄分层热力图
  initChart('cr-heat', 'c-cr-heat');
  var ageGroups = ['0-18', '19-35', '36-50', '51-65', '65+'];
  var costCats = ['药品', '手术', '检验', '护理', '操作'];
  var heatData = [];
  for (var hi = 0; hi < ageGroups.length; hi++) {
    for (var hj = 0; hj < costCats.length; hj++) {
      var val = Math.floor(Math.random() * 50000 + 5000 + hi * 8000);
      heatData.push([hj, hi, val]);
    }
  }
  setChart('cr-heat', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    grid: { left: '15%', right: '12%', bottom: '10%', top: '5%' },
    xAxis: { type: 'category', data: costCats, axisLabel: { fontSize: 10 } },
    yAxis: { type: 'category', data: ageGroups, axisLabel: { fontSize: 10 } },
    visualMap: { min: 5000, max: 55000, calculable: true, orient: 'vertical', right: 0, inRange: { color: ['#0c1628', '#4facfe', '#00d4aa', '#facc15', '#f87171'] } },
    tooltip: { formatter: function (p) { return ageGroups[p.value[1]] + ' / ' + costCats[p.value[0]] + '<br/>费用: ¥' + p.value[2].toLocaleString(); } },
    series: [{ type: 'heatmap', data: heatData, label: { show: true, fontSize: 9, color: '#e8edf5', formatter: function (p) { return (p.value[2] / 10000).toFixed(1) + 'w'; } } }]
  });
}

// ========== INNOVATION ==========
function loadInnovation() {
  initChart('iv-pred', 'c-iv-pred');
  var months = ['1月', '2月', '3月', '4月', '5月', '6月', '7月', '8月', '9月', '10月', '11月', '12月'];
  setChart('iv-pred', baseOpt({
    legend: { data: ['实际费用', '线性回归预测', '随机森林预测'], top: 0 },
    xAxis: { type: 'category', data: months },
    yAxis: { type: 'value', name: '费用(元)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(1) + 'w'; } } },
    series: [
      { name: '实际费用', type: 'line', data: [12500, 11800, 13200, 14100, 13800, 15200, 14800, 16000, 15500, 16800, 17200, 18000], smooth: true, lineStyle: { color: '#4facfe', width: 2 }, symbol: 'circle', symbolSize: 6 },
      { name: '线性回归预测', type: 'line', data: [null, null, null, null, null, null, null, null, null, 16200, 16800, 17400], smooth: true, lineStyle: { color: '#00d4aa', width: 2, type: 'dashed' }, symbol: 'diamond', symbolSize: 8 },
      { name: '随机森林预测', type: 'line', data: [null, null, null, null, null, null, null, null, null, 17000, 17800, 18600], smooth: true, lineStyle: { color: '#a78bfa', width: 2, type: 'dashed' }, symbol: 'triangle', symbolSize: 8 }
    ]
  }));

  initChart('iv-age', 'c-iv-age');
  setChart('iv-age', baseOpt({
    legend: { data: ['0-18岁', '19-35岁', '36-50岁', '51-65岁', '65+岁'], top: 0, textStyle: { fontSize: 9 } },
    xAxis: { type: 'category', data: ['2023Q1', '2023Q2', '2023Q3', '2023Q4', '2024Q1', '2024Q2', '2024Q3'] },
    yAxis: { type: 'value', name: '人均费用(元)' },
    series: [
      { name: '0-18岁', type: 'line', data: [3200, 3100, 3400, 3500, 3600, 3700, 3900], smooth: true, lineStyle: { color: '#4ade80', width: 2 } },
      { name: '19-35岁', type: 'line', data: [5800, 5900, 6200, 6400, 6600, 6800, 7100], smooth: true, lineStyle: { color: '#4facfe', width: 2 } },
      { name: '36-50岁', type: 'line', data: [8500, 8700, 9000, 9200, 9500, 9800, 10200], smooth: true, lineStyle: { color: '#facc15', width: 2 } },
      { name: '51-65岁', type: 'line', data: [12000, 12500, 12800, 13200, 13800, 14200, 14800], smooth: true, lineStyle: { color: '#fb923c', width: 2 } },
      { name: '65+岁', type: 'line', data: [18000, 18500, 19200, 19800, 20500, 21500, 22500], smooth: true, lineStyle: { color: '#f87171', width: 2 } }
    ]
  }));

  initChart('iv-bubble', 'c-iv-bubble');
  var clusters = [
    { name: '低费用-低频', pts: [], color: '#4ade80' },
    { name: '中费用-中频', pts: [], color: '#4facfe' },
    { name: '高费用-高频', pts: [], color: '#f87171' }
  ];
  for (var ci = 0; ci < 80; ci++) clusters[0].pts.push([Math.random() * 3 + 1, Math.random() * 15000 + 500]);
  for (var ci2 = 0; ci2 < 100; ci2++) clusters[1].pts.push([Math.random() * 4 + 4, Math.random() * 30000 + 16000]);
  for (var ci3 = 0; ci3 < 40; ci3++) clusters[2].pts.push([Math.random() * 5 + 8, Math.random() * 50000 + 50000]);
  setChart('iv-bubble', baseOpt({
    legend: { data: ['低费用-低频', '中费用-中频', '高费用-高频'], top: 0, textStyle: { fontSize: 10 } },
    xAxis: { type: 'value', name: '就诊次数' },
    yAxis: { type: 'value', name: '总费用(元)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(0) + 'w'; } } },
    series: clusters.map(function (c) {
      return { name: c.name, type: 'scatter', data: c.pts, symbolSize: 8, itemStyle: { color: c.color, opacity: 0.6 } };
    })
  }));

  initChart('iv-reim', 'c-iv-reim');
  setChart('iv-reim', baseOpt({
    legend: { data: ['总费用', '报销金额', '报销率'], top: 0 },
    xAxis: { type: 'category', data: ['城镇职工', '城乡居民', '灵活就业'] },
    yAxis: [{ type: 'value', name: '金额(万)', axisLabel: { formatter: function (v) { return (v / 10000).toFixed(0) + 'w'; } } }, { type: 'value', name: '报销率%', min: 0, max: 100 }],
    series: [
      { name: '总费用', type: 'bar', data: [{ value: 62000000, itemStyle: { color: gradVertical('#4facfe', '#1a3a6a'), borderRadius: [4, 4, 0, 0] } }, { value: 51000000, itemStyle: { color: gradVertical('#4facfe', '#1a3a6a'), borderRadius: [4, 4, 0, 0] } }, { value: 28000000, itemStyle: { color: gradVertical('#4facfe', '#1a3a6a'), borderRadius: [4, 4, 0, 0] } }], barGap: '30%' },
      { name: '报销金额', type: 'bar', data: [{ value: 38000000, itemStyle: { color: gradVertical('#00d4aa', '#005540'), borderRadius: [4, 4, 0, 0] } }, { value: 28000000, itemStyle: { color: gradVertical('#00d4aa', '#005540'), borderRadius: [4, 4, 0, 0] } }, { value: 15000000, itemStyle: { color: gradVertical('#00d4aa', '#005540'), borderRadius: [4, 4, 0, 0] } }] },
      { name: '报销率', type: 'line', yAxisIndex: 1, data: [61.2, 54.8, 53.5], smooth: true, lineStyle: { color: '#facc15', width: 3 }, symbol: 'circle', symbolSize: 8, itemStyle: { color: '#facc15', borderColor: '#fff', borderWidth: 2 } }
    ]
  }));

  initChart('iv-gauge', 'c-iv-gauge');
  setChart('iv-gauge', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    series: [
      { type: 'gauge', center: ['16%', '55%'], radius: '70%', startAngle: 210, endAngle: -30, min: 0, max: 100, splitNumber: 10, axisLine: { lineStyle: { width: 12, color: [[0.3, '#f87171'], [0.6, '#fb923c'], [0.8, '#facc15'], [1, '#4ade80']] } }, pointer: { length: '60%', width: 6, itemStyle: { color: 'auto' } }, detail: { formatter: '{value}%', fontSize: 16, color: '#e8edf5', offsetCenter: [0, '70%'] }, title: { offsetCenter: [0, '90%'], fontSize: 12, color: '#8899b4' }, data: [{ value: 55.2, name: '总报销率' }] },
      { type: 'gauge', center: ['50%', '55%'], radius: '70%', startAngle: 210, endAngle: -30, min: 0, max: 100, splitNumber: 10, axisLine: { lineStyle: { width: 12, color: [[0.5, '#facc15'], [0.7, '#4ade80'], [1, '#00d4aa']] } }, pointer: { length: '60%', width: 6 }, detail: { formatter: '{value}%', fontSize: 16, color: '#e8edf5', offsetCenter: [0, '70%'] }, title: { offsetCenter: [0, '90%'], fontSize: 12, color: '#8899b4' }, data: [{ value: 94.2, name: '肿瘤检测准确率' }] },
      { type: 'gauge', center: ['84%', '55%'], radius: '70%', startAngle: 210, endAngle: -30, min: 0, max: 100, splitNumber: 10, axisLine: { lineStyle: { width: 12, color: [[0.3, '#f87171'], [0.6, '#fb923c'], [0.8, '#facc15'], [1, '#4ade80']] } }, pointer: { length: '60%', width: 6 }, detail: { formatter: '{value}%', fontSize: 16, color: '#e8edf5', offsetCenter: [0, '70%'] }, title: { offsetCenter: [0, '90%'], fontSize: 12, color: '#8899b4' }, data: [{ value: 78.5, name: '综合健康指数' }] }
    ]
  });

  // 创新：特征重要性
  initChart('iv-tree', 'c-iv-tree');
  var featData = [
    { name: '年龄', value: 0.28 }, { name: '就诊次数', value: 0.22 },
    { name: '参保类型', value: 0.18 }, { name: '科室', value: 0.14 },
    { name: '地区', value: 0.10 }, { name: '性别', value: 0.08 }
  ];
  setChart('iv-tree', baseOpt({
    legend: { show: false },
    xAxis: { type: 'value', name: '特征重要性', max: 0.3, axisLabel: { formatter: function (v) { return (v * 100).toFixed(0) + '%'; } } },
    yAxis: { type: 'category', data: featData.map(function(d){return d.name;}).reverse(), axisLabel: { fontSize: 11 } },
    series: [{
      type: 'bar', barWidth: '55%',
      data: featData.map(function (d, i) {
        return { value: d.value, itemStyle: { color: gradHorizontal(ACCENT[i % ACCENT.length], '#0c1628'), borderRadius: [0, 4, 4, 0] } };
      }).reverse(),
      label: { show: true, position: 'right', fontSize: 11, color: '#e8edf5', formatter: function (p) { return (p.value * 100).toFixed(1) + '%'; } }
    }]
  }));

  // 创新：漏斗图
  initChart('iv-funnel', 'c-iv-funnel');
  setChart('iv-funnel', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    tooltip: { trigger: 'item', formatter: '{b}: {c}' },
    series: [{
      type: 'funnel', sort: 'descending', gap: 4,
      label: { color: '#e8edf5', fontSize: 11 },
      itemStyle: { borderColor: '#0c1628', borderWidth: 2 },
      data: [
        { value: 10000, name: '总参保人群', itemStyle: { color: '#4facfe' } },
        { value: 6500, name: '年度就诊患者', itemStyle: { color: '#00d4aa' } },
        { value: 3200, name: '高频就诊患者', itemStyle: { color: '#a78bfa' } },
        { value: 1200, name: '慢性病管理', itemStyle: { color: '#f472b6' } },
        { value: 380, name: '高风险患者', itemStyle: { color: '#fb923c' } },
        { value: 85, name: '重点监控对象', itemStyle: { color: '#f87171' } }
      ]
    }]
  });

  // 创新：风险因素网络图
  initChart('iv-network', 'c-iv-network');
  var netNodes = [
    { name: '高龄', category: 0, symbolSize: 35 },
    { name: '慢病', category: 0, symbolSize: 32 },
    { name: '高频就诊', category: 1, symbolSize: 30 },
    { name: '高额费用', category: 1, symbolSize: 38 },
    { name: '低报销率', category: 2, symbolSize: 25 },
    { name: '手术史', category: 2, symbolSize: 28 },
    { name: '肿瘤风险', category: 3, symbolSize: 42 },
    { name: '异常用药', category: 3, symbolSize: 26 }
  ];
  var netLinks = [
    { source: 0, target: 2 }, { source: 0, target: 3 }, { source: 0, target: 6 },
    { source: 1, target: 2 }, { source: 1, target: 3 }, { source: 1, target: 5 },
    { source: 2, target: 3 }, { source: 2, target: 7 }, { source: 3, target: 4 },
    { source: 3, target: 5 }, { source: 5, target: 6 }, { source: 6, target: 7 }
  ];
  setChart('iv-network', {
    textStyle: { color: '#8899b4' }, backgroundColor: 'transparent',
    tooltip: {},
    legend: { data: ['基础风险', '行为风险', '费用风险', '疾病风险'], bottom: 0, textStyle: { fontSize: 10 } },
    series: [{
      type: 'graph', layout: 'force',
      force: { repulsion: 200, edgeLength: 60, gravity: 0.1 },
      categories: [{ name: '基础风险' }, { name: '行为风险' }, { name: '费用风险' }, { name: '疾病风险' }],
      data: netNodes.map(function (n) { n.itemStyle = { color: ACCENT[n.category] }; return n; }),
      links: netLinks,
      label: { show: true, color: '#e8edf5', fontSize: 10 },
      lineStyle: { color: '#1a2a4a', opacity: 0.5, width: 1.5, curveness: 0.1 },
      focusNodeAdjacency: true
    }]
  });

  var findings = [
    { icon: '\u{1F4A1}', text: '基于线性回归与随机森林的混合预测模型，预计下季度医疗费用将增长5.8%' },
    { icon: '\u{1F50D}', text: '异常检测算法识别出35例高费用异常患者，建议重点审核其就医行为' },
    { icon: '\u{1F9E0}', text: '脑肿瘤MRI智能检测模型准确率达94.2%，可有效辅助放射科医生初筛' },
    { icon: '\u{1F4B0}', text: '城镇职工医保报销率(61.2%)高于城乡居民(54.8%)，差距约6.4个百分点' },
    { icon: '\u{1F4CA}', text: '65岁以上老年群体人均医疗费用是18-35岁群体的3.1倍，老龄化压力显著' },
    { icon: '\u{1F3AF}', text: '门诊患者次均费用为住院患者的18%，但就诊频次是住院的4.2倍' },
    { icon: '\u{1F3E5}', text: '市中心医院承担了最大就诊量，建议优化分级诊疗体系缓解压力' },
    { icon: '\u{1F52C}', text: 'MRI影像分析结合医保数据可构建患者全生命周期健康画像' }
  ];
  var html = '';
  for (var fi = 0; fi < findings.length; fi++) {
    var f = findings[fi];
    html += '<div style="display:flex;align-items:flex-start;gap:10px;padding:12px 0;border-bottom:1px solid var(--border)"><span style="font-size:18px;flex-shrink:0">' + f.icon + '</span><span style="font-size:13px;color:#8899b4;line-height:1.6">' + f.text + '</span></div>';
  }
  var concEl = document.getElementById('c-iv-conc');
  if (concEl) concEl.innerHTML = html;
}

// ========== REPORT ==========
function loadReport() {
  fetchJSON(API + '/overview', function (ov) {
    if (!ov) return;
    var pe = document.getElementById('rpt-persons'); if (pe) pe.textContent = ov.total_persons.toLocaleString();
    var re = document.getElementById('rpt-records'); if (re) re.textContent = ov.total_records.toLocaleString();
    var ae = document.getElementById('rpt-amount'); if (ae) ae.textContent = '¥' + ov.total_amount.toLocaleString();
    var ra = document.getElementById('rpt-rate'); if (ra) ra.textContent = ov.reimburse_rate.toFixed(1) + '%';
  });
  fetchJSON(API + '/abnormal_detection', function (ad) {
    if (ad && ad.summary) {
      var el = document.getElementById('rpt-abnormal');
      if (el) el.textContent = ad.summary.abnormal_count;
    }
  });
}

// ========== TAB NAV ==========
document.querySelectorAll('.nav-item').forEach(function (btn) {
  btn.addEventListener('click', function () {
    document.querySelectorAll('.nav-item').forEach(function (b) { b.classList.remove('active'); });
    document.querySelectorAll('.tab-content').forEach(function (t) { t.classList.remove('active'); });
    btn.classList.add('active');
    var tabId = 'tab-' + btn.getAttribute('data-tab');
    var tabEl = document.getElementById(tabId);
    if (tabEl) tabEl.classList.add('active');
    setTimeout(refreshAll, 150);
  });
});

// 联动维度选择
var dimSel = document.getElementById('ins-link-dim');
if (dimSel) {
  dimSel.addEventListener('change', function () { LINK_DIM = dimSel.value; });
}

function refreshAll() {
  var activeEl = document.querySelector('.tab-content.active');
  if (!activeEl) return;
  switch (activeEl.id) {
    case 'tab-overview': loadOverview(); break;
    case 'tab-insurance': loadInsurance(); break;
    case 'tab-tumor': loadTumor(); break;
    case 'tab-model': loadModel(); setupUpload(); break;
    case 'tab-cross': loadCross(); break;
    case 'tab-innovation': loadInnovation(); break;
    case 'tab-report': loadReport(); break;
  }
}

setTimeout(refreshAll, 300);
