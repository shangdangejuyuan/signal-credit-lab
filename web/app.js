"use strict";
const el = key => document.getElementById(key);
const text = (key, value) => el(key).textContent = value;
const html = (key, value) => el(key).innerHTML = value;
const {radio, credit} = JSON.parse(el("dataset").textContent);
const green = "#087968", orange = "#d05a32", grid = "#dbe4e3", ink = "#284a51";
const fmt = n => n.toLocaleString("en-US");
const pct = (n, d = 2) => n == null ? "无样本" : ((n + Number.EPSILON)*100).toFixed(d)+"%";
const frozen = Math.round(credit.selected_threshold * 100);
const initial = {db:10, rho:0.9, detector:"mmse", threshold:frozen, period:"test"};
const state = {...initial};
const range = el("range");
let wireless = true, cursorX = 0, cursorSpan = 0;

function buttons(id, entries, key, onChange) {
  const block = el(id);
  block.replaceChildren();
  for (const [label,value] of entries) {
    const button = document.createElement("button");
    button.textContent = label;
    button.setAttribute("aria-pressed", String(state[key] === value));
    button.onclick = () => {
      state[key] = value;
      for (const item of block.children) item.setAttribute("aria-pressed",String(item===button));
      onChange();
    };
    block.append(button);
  }
}

const stat = (label, value, c="") => '<div class="stat"><small>'+label+'</small><b class="'+c+'">'+value+'</b></div>';
const key = (label, c="") => '<span><i class="'+c+'"></i>'+label+'</span>';
const line = (x1,y1,x2,y2,c=grid,dash="") =>
  `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-dasharray="${dash}"/>`;
const label = (x,y,value,anchor="middle",style="") =>
  `<text x="${x}" y="${y}" text-anchor="${anchor}" class="${style}">${value}</text>`;
const dot = (x,y,r,c,attrs="") => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" ${attrs}/>`;
const box = (x,y,w,h,c,attrs="") => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}" ${attrs}/>`;
const path = (pts,c,width=2.6) =>
  `<polyline points="${pts.map(p=>p.join(",")).join(" ")}" fill="none" stroke="${c}" stroke-width="${width}" stroke-linejoin="round" stroke-linecap="round"/>`;

function draw(id, description, render) {
  const panel = el(id), w = panel.clientWidth, h = panel.clientHeight;
  if (w < 5 || h < 5) return;
  panel.innerHTML = `<svg role="img" aria-label="${description}" viewBox="0 0 ${w} ${h}">${render(w,h)}</svg>`;
}

function mainChart() {
  const points = wireless ? radio.mimo.filter(v=>v.rho===state.rho) : credit[state.period].curve;
  draw("chart",wireless ? "两种检测器的误码率随每比特信噪比变化" : "审批阈值与模拟总净收益", (w,h) => {
    const left = wireless ? 49:37, right = w-18, top = 17, bottom = h-33;
    const x = i => left + i/(points.length-1)*(right-left);
    cursorX=left; cursorSpan=right-left;
    const focus = wireless ? radio.db.indexOf(state.db):state.threshold-1;
    const ticks = wireless ? [0.5,0.1,0.03,0.01,0.003,0.001] : [-10,-5,0,5,10,15,20];
    const y = v => {
      const fraction = wireless ? (Math.log10(0.5)-Math.log10(Math.max(v,0.001)))/Math.log10(500)
                                : (20 - v) / 30;
      return top + (bottom-top)*fraction;
    };
    let svg = "";
    for (const v of ticks) {
      svg+=line(left,y(v),right,y(v),v===0?"#7a9395":grid);
      svg+=label(left-7,y(v)+4,wireless?Number((v*100).toPrecision(2))+"%":v,"end");
    }
    const xticks=wireless ? (w<440?[0,2,4,6,8,10]:radio.db.map((_,i)=>i)) :
                            (w<440?[0,9,19,29,39]:[0,4,9,14,19,24,29,34,39]);
    for(const i of xticks) {
      svg+=label(x(i),bottom+21,wireless?points[i].db:(i+1)+"%","middle",i===focus?"highlight":"");
    }
    svg+=line(x(focus),top-2,x(focus),bottom+4,ink,"4 4");
    if(!wireless && focus!==frozen-1) svg+=line(x(frozen-1),top,x(frozen-1),bottom,orange,"2 3");
    const series = wireless ? [["zf",orange],["mmse",green]] : [["profit",green]];
    for (const [k,c] of series) {
      const xy=points.map((p,i)=>[x(i),y(wireless?p[k].ber:p.profit/10000)]);
      svg+=path(xy,c);
      xy.forEach(([cx,cy],i)=>{
        if(!wireless && i!==focus && i!==frozen-1) return;
        const r=i===focus?5.5:3.5;
        if(i===focus) svg+=dot(cx,cy,10,c,'opacity=".16"');
        const border='stroke="white" stroke-width="1.5"';
        svg+=k==="zf" ? box(cx-r,cy-r,r*2,r*2,c,border) :
             dot(cx,cy,r,!wireless && i===frozen-1 && i!==focus ? orange:c,border);
      });
    }
    return svg;
  });
}

function scatter(row) {
  const points = row[state.detector].points, limit=2, ideal=Math.SQRT1_2;
  const visible = points.filter(([a,b])=>Math.max(Math.abs(a),Math.abs(b))<=limit);
  draw("aux","第一条数据流均衡后的同相和正交分量",(w,h)=>{
    const side=Math.min(w-40,h-34), u=(w-side)/2, v=(h-side)/2;
    const X=a=>u+(a+limit)*side/(2*limit), Y=b=>v+(limit-b)*side/(2*limit);
    let svg=box(u,v,side,side,"#f9fbfb");
    for (const g of [-2,-1,0,1,2]){
      const color = g===0 ? "#829a9d" : grid;
      svg+=line(X(g),v,X(g),v+side,color)+line(u,Y(g),u+side,Y(g),color);
      if(g!==0)svg+=label(X(g),v+side+15,g)+label(u-5,Y(g)+4,g,"end");
    }
    svg+=label(u+side+8,Y(0)+4,"I","start")+label(X(0),v-5,"Q");
    const colors=[green,"#4f71bf",orange,"#a15c9e"];
    for(const [a,b,q] of visible) svg+=dot(X(a),Y(b),3.2,colors[q],'opacity="0.8"');
    for(const i of [-1,1])for(const j of [-1,1]) {
      const a=X(i*ideal), b=Y(j*ideal);
      svg+=dot(a,b,6,"white",'stroke="'+ink+'" stroke-width="1.5"')+line(a-3,b,a+3,b,ink)+line(a,b-3,a,b+3,ink);
    }
    return svg;
  });
  text("aux-info",`第一路前 ${points.length} 个点按发送象限着色，十字为理想点。图外 ${points.length-visible.length} 个点仍计入误码。`);
}

function calibration(set) {
  draw("aux","按预测风险从低到高等分为十组，对比预测和实际违约率",(w,h)=>{
    const l=40,r=w-15,t=18,b=h-32;
    const X=i=>l+(r-l)*(i+0.5)/10;
    const ymax=Math.max(0.5,...set.deciles.map(d=>Math.ceil(10*Math.max(d.observed,d.predicted))/10));
    const Y=a=>b-(b-t)*a/ymax;
    let svg="";
    for(let i=0;i<=Math.round(ymax*10);i++){
      svg+=line(l,Y(i/10),r,Y(i/10))+label(l-7,Y(i/10)+4,i*10+"%","end");
    }
    const width=(r-l)/15;
    set.deciles.forEach((d,i)=>{
      svg+=box(X(i)-width/2,Y(d.observed),width,b-Y(d.observed),"#c5e6df",'rx="2"')+label(X(i),b+20,i+1);
    });
    svg+=path(set.deciles.map((d,i)=>[X(i),Y(d.predicted)]),orange,2);
    set.deciles.forEach((d,i)=>{svg+=dot(X(i),Y(d.predicted),3,orange)});
    return svg;
  });
  const high=set.deciles[9];
  text("aux-info",`按预测风险从低到高分组。最高风险组的平均预测值为 ${pct(high.predicted)}，实际违约率为 ${pct(high.observed)}。`);
}

function audit(rows, headers, marked) {
  return '<div class="scroll"><table><thead><tr>'+headers.map(v=>"<th>"+v+"</th>").join("")+
    "</tr></thead><tbody>"+rows.map((row,i)=>'<tr class="'+(marked===i?"mark":"")+'">'+
      row.map(v=>"<td>"+v+"</td>").join("")+"</tr>").join("")+"</tbody></table></div>";
}

function update() {
  const t = state.threshold, d = state.db;
  if(wireless){
    range.value = d;
    text("readout",d+" dB");
    const row=radio.mimo.find(v=>v.rho===state.rho && v.db===d);
    const diff=row.zf.errors-row.mmse.errors;
    const change=row.zf.errors?diff/row.zf.errors:null;
    html("stats",stat("ZF 误码率",pct(row.zf.ber,3),"orange")+
         stat("MMSE 误码率",pct(row.mmse.ber,3),"green")+stat("相对降幅",pct(change,1)));
    text("extra","当前显示 "+state.detector.toUpperCase()+" 检测结果，坐标范围为 ±2。");
    text("finding-title","同一组接收信号");
    text("finding",`在 ${fmt(row.bits)} 个比特中，ZF 判错 ${fmt(row.zf.errors)} 个，MMSE 判错 ${fmt(row.mmse.errors)} 个。两者相差 ${fmt(Math.abs(diff))} 个。试着改变发射相关系数，观察检测差距。`);
    html("audit-data","单天线白噪声信道用于检查归一化。理论误码率为 ½ erfc(√(Eᵦ/N₀))。有限样本下未观测到误码时，真实误码率仍可能大于零。"+
      audit(radio.awgn.map(a=>[a.db,fmt(a.bits),fmt(a.errors),a.ber.toExponential(4),a.theory.toExponential(4)]),
      ["每流 Eᵦ/N₀ (dB)","比特数","误码数","实测 BER","理论 BER"],radio.db.indexOf(d)));
    scatter(row);
  } else {
    range.value=t;
    text("readout",t+"%");
    const set = credit[state.period], row=set.curve[t-1];
    const val = credit.validation.curve[t-1], test = credit.test.curve[t-1];
    html("stats",stat("通过率",pct(row.approval_rate))+
       stat("通过后坏账率",pct(row.bad_rate),"orange")+stat("模拟净收益",(row.profit/10000).toFixed(2)+" 万","green"));
    text("extra",`AUC ${set.auc.toFixed(4)}　KS ${set.ks.toFixed(4)}　Brier ${set.brier.toFixed(4)}`);
    text("chart-info",`${set.start} 至 ${set.end}，共 ${fmt(set.n)} 笔。通过 ${fmt(row.approved)} 笔，其中 ${fmt(row.defaults)} 笔违约。`);
    text("finding-title",t===frozen?"验证期选定策略":"手动情景试算");
    text("finding",`阈值为 ${t}% 时，通过样本的坏账率在验证期为 ${pct(val.bad_rate)}，测试期为 ${pct(test.bad_rate)}。`+
         (t===frozen?"同一个阈值在不同时间段的表现会变化。":"橙色虚线标记验证期选定的 "+frozen+"%。手动调整仅供分析，新策略需用独立样本检验。"));
    html("audit-data","仅验证期用于选取模拟净收益最高的阈值。表中展示当前所选时期的结果。"+
      audit(set.curve.map(a=>[pct(a.threshold,0),fmt(a.approved),fmt(a.defaults),pct(a.approval_rate),pct(a.bad_rate),fmt(a.profit)]),
      ["阈值","通过笔数","违约笔数","通过率","通过后坏账率","净收益（元）"],t-1));
    calibration(set);
  }
  mainChart();
}

function setup() {
  wireless = location.hash !== "#credit";
  for (const [id,active] of [["go-radio",wireless],["go-credit",!wireless]]) {
    if(active)el(id).setAttribute("aria-current","page");
    else el(id).removeAttribute("aria-current");
  }
  const prior = wireless ? "radio" : "credit";
  const hasChanged = document.body.dataset.lab !== prior;
  document.body.dataset.lab=prior;
  if(hasChanged)el("audit").open=el("how").open=false;
  text("title",wireless ? "2×2 MIMO 检测对比":"信贷审批阈值回测");
  document.title=el("title").textContent+" | Signal & Credit Lab";
  el("method").href="https://github.com/shangdangejuyuan/signal-credit-lab/tree/main/"+prior;
  if (wireless) {
    text("description","两个发射信道越相似，接收端越难分开两路信号。比较 ZF 和 MMSE 在同一组瑞利信道下的表现。");
    text("slider-title","每流 Eᵦ/N₀");
    text("choice","发射相关系数 ρ");
    buttons("options",radio.rho.map(v=>[v.toFixed(2),v]),"rho",update);
    buttons("detectors",[["ZF","zf"],["MMSE","mmse"]],"detector",update);
    Object.assign(range,{min:0,max:20,step:2});
    text("main-heading","误码率曲线");
    html("legend",key("ZF","warm")+key("MMSE"));
    text("chart-info","横轴为每流 Eᵦ/N₀（dB），纵轴为对数刻度。点击曲线区域切换信噪比。");
    text("aux-heading","QPSK 星座图");
    text("audit-title","检查单天线 AWGN 理论值与仿真结果");
    html("notes",`<p>每条流使用单位能量的 Gray QPSK。两个接收机共用符号、信道和噪声。每种条件模拟 ${fmt(radio.symbols)} 次双流传输，种子为 ${radio.seed}。页面切换的是 Python 已计算的样本。</p>
      <p>ZF 直接解线性方程，信道两列接近平行时容易放大噪声。MMSE 使用噪声功率作为正则项，以残余干扰换取更小的噪声放大。</p>
      <p>模型假设接收端准确知道独立采样的平坦衰落信道与噪声功率。没有引入信道估计误差、信道编码或同步偏差。</p>`);
  } else {
    text("description","用 20,000 笔合成申请检验一条规则。仅当预测的 90 天违约概率不超过阈值时通过。仅供教学。");
    text("slider-title","审批阈值");
    text("choice","回测区间");
    buttons("options",[["验证期","validation"],["测试期","test"]],"period",update);
    html("detectors","");
    Object.assign(range,{min:1,max:40,step:1});
    text("main-heading","模拟净收益（万元）");
    html("legend",key("当前阈值")+"<span>验证期选定 "+frozen+"%</span>");
    text("aux-heading","分组校准");
    html("detectors",'<div class="legend">'+key("实际").replace("<i ","<i style=\"background:#aedbd1\" ")+key("预测","warm")+'</div>');
    text("audit-title","查看全部 40 档策略的通过率、坏账率和收益");
    html("notes",`<p>生成 ${fmt(credit.train.n)} 笔训练样本、${fmt(credit.validation.n)} 笔验证样本和 ${fmt(credit.test.n)} 笔测试样本，种子为 ${credit.seed}。SQLite 只汇总申请前 90 天已入账的模拟流水。每段之间均留出 90 天观察期。</p>
      <p>模型用训练期的均值、标准差与逻辑回归系数计算风险。正常履约贡献 100 元，违约损失 900 元，拒绝不计损益。仅按验证期净收益选阈值，收益相同取更低阈值。</p>
      <p>十组校准使用所选期间全部样本，不随阈值变化。AUC 和 KS 衡量区分能力，Brier 分数衡量概率误差。模拟未计入资金成本、贷款额度、回收率或拒绝样本偏差，不能用于真实信贷决策。</p>`);
  }
  update();
}

range.oninput=()=>{state[wireless?"db":"threshold"]=Number(range.value);update()};
el("chart").onclick=event=>{
  const fraction=(event.clientX-el("chart").getBoundingClientRect().left-cursorX)/cursorSpan;
  const ratio=Math.max(0,Math.min(1,fraction));
  if(wireless)state.db=radio.db[Math.round(ratio*(radio.db.length-1))];
  else state.threshold=1+Math.round(ratio*39);
  update();
};
el("reset").onclick=()=>{
  if(wireless)Object.assign(state,{db:initial.db,rho:initial.rho,detector:initial.detector});
  else Object.assign(state,{period:initial.period,threshold:frozen});
  setup();
};

el("export").onclick=()=>{
  const rows=wireless?
    [["rho","eb_n0_db","bits","zf_errors","mmse_errors","zf_ber","mmse_ber"],
      ...radio.mimo.map(a=>[a.rho,a.db,a.bits,a.zf.errors,a.mmse.errors,a.zf.ber,a.mmse.ber])]:
    [["period","frozen_threshold","threshold","approved","defaults","approval_rate","bad_rate","profit_cny"],
      ...["validation","test"].flatMap(k=>credit[k].curve.map(a=>[k,credit.selected_threshold,
        a.threshold,a.approved,a.defaults,a.approval_rate,a.bad_rate,a.profit]))];
  const uri=URL.createObjectURL(new Blob([rows.map(row=>row.join(",")).join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"}));
  const a=document.createElement("a");
  a.href=uri;
  a.download=wireless?"mimo-results.csv":"credit-backtest.csv";
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(()=>URL.revokeObjectURL(uri),1500);
};
window.addEventListener("hashchange",setup);
setup();
new ResizeObserver(()=>{
  mainChart();
  if(wireless)scatter(radio.mimo.find(x=>x.rho===state.rho&&x.db===state.db));
  else calibration(credit[state.period]);
}).observe(el("chart"));
