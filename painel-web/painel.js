/* Painel da sorveteria — lê window.DADOS (painel-web/dados.js) e desenha tudo em SVG, sem bibliotecas. */
(function () {
  "use strict";
  var D = window.DADOS;
  var NS = "http://www.w3.org/2000/svg";
  var CANAIS = ["todos", "balcão", "delivery", "app"];
  var NOME_CANAL = { todos: "Todos", "balcão": "Balcão", delivery: "Delivery", app: "App" };
  var MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
  var DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"];
  var HORAS = [11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22];

  var brl = function (n) { return n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }); };
  var brl0 = function (n) { return n.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }); };
  var num = function (n) { return n.toLocaleString("pt-BR"); };
  var pct = function (n) { return n.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%"; };
  var mil = function (n) { return n >= 1000 ? (n / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 1 }) + " mil" : String(n); };

  var estado = { canal: "todos", metrica: "unidades" };

  /* ---------- utilidades ---------- */
  function el(tag, attrs, pai, texto) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    if (texto != null) e.textContent = texto;
    if (pai) pai.appendChild(e);
    return e;
  }
  function limpa(id) { var c = document.getElementById(id); c.innerHTML = ""; return c; }
  function cortar(t, px) { var n = Math.max(6, Math.floor(px / 6.4)); return t.length > n ? t.slice(0, n - 1) + "…" : t; }

  var dica = document.getElementById("dica");
  function mostrar(html, ev) {
    dica.innerHTML = html;
    dica.style.opacity = 1;
    var x = ev.clientX + 14, y = ev.clientY + 14;
    if (x + dica.offsetWidth > window.innerWidth - 8) x = ev.clientX - dica.offsetWidth - 14;
    if (y + dica.offsetHeight > window.innerHeight - 8) y = ev.clientY - dica.offsetHeight - 14;
    dica.style.left = x + "px"; dica.style.top = y + "px";
  }
  function esconder() { dica.style.opacity = 0; }
  function dicaEm(no, fn) {
    no.addEventListener("mousemove", function (e) { mostrar(fn(), e); });
    no.addEventListener("mouseleave", esconder);
  }

  function tabela(id, colunas, linhas) {
    var h = '<div class="tabela-rolagem"><table><thead><tr>';
    colunas.forEach(function (c) { h += '<th class="' + (c.n ? "n" : "") + '">' + c.t + "</th>"; });
    h += "</tr></thead><tbody>";
    linhas.forEach(function (l) {
      h += "<tr>";
      l.forEach(function (v, i) { h += '<td class="' + (colunas[i].n ? "n" : "") + '">' + v + "</td>"; });
      h += "</tr>";
    });
    document.getElementById(id).innerHTML = h + "</tbody></table></div>";
  }

  function escala(max) {
    var mag = Math.pow(10, Math.floor(Math.log10(max / 4)));
    var cand = [1, 2, 2.5, 5, 10], passo = mag * 10;
    for (var i = 0; i < cand.length; i++) { if (max / (cand[i] * mag) <= 5) { passo = cand[i] * mag; break; } }
    return { passo: passo, teto: Math.ceil(max / passo) * passo };
  }

  /* ---------- gráficos ---------- */
  // Barras horizontais. rows: {rotulo, valor, texto, dica, op}
  function hbar(id, rows, o) {
    o = o || {};
    var box = limpa(id), W = box.clientWidth || 420, emp = !!o.empilhado;
    var rowH = emp ? 42 : 28, pad = 4;
    var labelW = emp ? 0 : Math.min(o.labelW || 190, W * 0.42);
    var valW = Math.min(o.valW || 96, W * 0.4);
    var bw = Math.max(40, W - labelW - valW - 8);
    var max = Math.max.apply(null, rows.map(function (r) { return r.valor; })) || 1;
    var s = el("svg", { width: W, height: rows.length * rowH + pad * 2, role: "img", "aria-label": o.aria || "" }, box);
    rows.forEach(function (r, i) {
      var y = pad + i * rowH, w = Math.max(2, bw * r.valor / max), h = emp ? 12 : 14;
      var by = emp ? y + 20 : y + (rowH - h) / 2, rad = Math.min(4, w);
      if (emp) el("text", { x: 0, y: y + 13, class: "forte" }, s, cortar(r.rotulo, W - 8));
      else el("text", { x: labelW - 8, y: y + rowH / 2 + 4, "text-anchor": "end", class: "forte" }, s, cortar(r.rotulo, labelW - 10));
      var d = "M" + labelW + " " + by + "h" + (w - rad) + "a" + rad + " " + rad + " 0 0 1 " + rad + " " + rad +
        "v" + (h - 2 * rad) + "a" + rad + " " + rad + " 0 0 1 -" + rad + " " + rad + "h-" + (w - rad) + "z";
      el("path", { d: d, fill: "var(--serie-1)", "fill-opacity": r.op == null ? 1 : r.op }, s);
      el("text", { x: labelW + w + 6, y: by + h - 2 }, s, r.texto);
      var alvo = el("rect", { x: 0, y: y, width: W, height: rowH, fill: "transparent" }, s);
      if (r.dica) dicaEm(alvo, function () { return r.dica; });
    });
  }

  // Linhas com 2 séries (gelados x açaí e bebidas), mira + dica ao passar o mouse
  function linhas(id, dados) {
    var box = limpa(id), W = box.clientWidth || 640, H = 300;
    var m = { l: 46, r: W < 560 ? 14 : 112, t: 24, b: 28 };
    var iw = W - m.l - m.r, ih = H - m.t - m.b;
    var max = Math.max.apply(null, dados.map(function (d) { return Math.max(d.gelados, d.outros); })) || 1;
    var e = escala(max);
    var X = function (i) { return m.l + iw * i / 11; }, Y = function (v) { return m.t + ih - ih * v / e.teto; };
    var s = el("svg", { width: W, height: H, role: "img", "aria-label": "Faturamento mensal de gelados e de açaí e bebidas" }, box);
    el("text", { x: 0, y: 8 }, s, "R$ por mês");
    for (var v = 0; v <= e.teto + 1e-9; v += e.passo) {
      el("line", { x1: m.l, x2: W - m.r, y1: Y(v), y2: Y(v), class: v === 0 ? "eixo-linha" : "grade-linha" }, s);
      el("text", { x: m.l - 8, y: Y(v) + 4, "text-anchor": "end" }, s, v === 0 ? "0" : mil(v));
    }
    var salto = iw / 11 < 30 ? 2 : 1;
    MESES.forEach(function (n, i) { if (i % salto === 0) el("text", { x: X(i), y: H - 8, "text-anchor": "middle" }, s, n); });
    [["gelados", "var(--serie-1)", "Gelados"], ["outros", "var(--serie-2)", "Açaí e bebidas"]].forEach(function (c) {
      var d = dados.map(function (p, i) { return (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(p[c[0]]).toFixed(1); }).join("");
      el("path", { d: d, fill: "none", stroke: c[1], "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, s);
    });
    if (W >= 560) {
      var y1 = Y(dados[11].gelados), y2 = Y(dados[11].outros);
      if (Math.abs(y1 - y2) < 15) { if (y1 < y2) { y1 -= 7; y2 += 7; } else { y1 += 7; y2 -= 7; } }
      el("text", { x: X(11) + 10, y: y1 + 4, class: "forte" }, s, "Gelados");
      el("text", { x: X(11) + 10, y: y2 + 4, class: "forte" }, s, "Açaí e bebidas");
    }
    var g = el("g", { style: "display:none" }, s);
    var mira = el("line", { y1: m.t, y2: m.t + ih, class: "eixo-linha" }, g);
    var c1 = el("circle", { r: 4.5, fill: "var(--serie-1)", stroke: "var(--superficie)", "stroke-width": 2 }, g);
    var c2 = el("circle", { r: 4.5, fill: "var(--serie-2)", stroke: "var(--superficie)", "stroke-width": 2 }, g);
    var area = el("rect", { x: m.l - 10, y: m.t, width: iw + 20, height: ih, fill: "transparent" }, s);
    area.addEventListener("mousemove", function (ev) {
      var r = s.getBoundingClientRect();
      var i = Math.max(0, Math.min(11, Math.round(((ev.clientX - r.left) - m.l) / iw * 11)));
      var p = dados[i];
      g.style.display = "";
      mira.setAttribute("x1", X(i)); mira.setAttribute("x2", X(i));
      c1.setAttribute("cx", X(i)); c1.setAttribute("cy", Y(p.gelados));
      c2.setAttribute("cx", X(i)); c2.setAttribute("cy", Y(p.outros));
      mostrar("<b>" + MESES[i] + "</b><br>Gelados: " + brl0(p.gelados) + "<br>Açaí e bebidas: " + brl0(p.outros) +
        "<br>Total: " + brl0(p.gelados + p.outros), ev);
    });
    area.addEventListener("mouseleave", function () { g.style.display = "none"; esconder(); });
  }

  // Mapa de calor dia da semana x hora
  function mapa(id, heat) {
    var box = limpa(id), W = box.clientWidth || 640, L = (box.clientWidth || 640) < 480 ? 34 : 62, T = 22, gap = 2;
    var cw = (W - L) / 12, ch = Math.max(26, Math.min(34, cw * 0.7));
    var max = Math.max.apply(null, heat.map(function (l) { return Math.max.apply(null, l); })) || 1;
    var s = el("svg", { width: W, height: T + 7 * ch + 34, role: "img", "aria-label": "Vendas por dia da semana e hora" }, box);
    var salto = cw < 30 ? 2 : 1;
    HORAS.forEach(function (h, c) { if (c % salto === 0) el("text", { x: L + c * cw + cw / 2, y: 14, "text-anchor": "middle" }, s, h + "h"); });
    DIAS.forEach(function (d, r) {
      el("text", { x: L - 8, y: T + r * ch + ch / 2 + 4, "text-anchor": "end", class: "forte" }, s, W < 480 ? d.slice(0, 3) : d);
      HORAS.forEach(function (h, c) {
        var v = heat[r][c], f = v / max, x = L + c * cw + gap / 2, y = T + r * ch + gap / 2;
        var cel = el("rect", { x: x, y: y, width: cw - gap, height: ch - gap, rx: 4, fill: "var(--serie-1)", "fill-opacity": (0.08 + 0.92 * f).toFixed(3) }, s);
        if (cw >= 38) el("text", { x: x + (cw - gap) / 2, y: y + (ch - gap) / 2 + 4, "text-anchor": "middle", style: "font-size:11px;fill:" + (f > 0.78 ? "#fff" : "var(--tinta)") }, s, v);
        dicaEm(cel, function () { return "<b>" + DIAS[r] + ", " + h + "h</b><br>" + num(v) + " vendas"; });
      });
    });
    var ly = T + 7 * ch + 18;
    el("text", { x: L, y: ly + 10 }, s, "menos");
    for (var k = 0; k < 6; k++) el("rect", { x: L + 44 + k * 22, y: ly, width: 20, height: 12, rx: 3, fill: "var(--serie-1)", "fill-opacity": (0.08 + 0.92 * k / 5).toFixed(2) }, s);
    el("text", { x: L + 44 + 6 * 22 + 6, y: ly + 10 }, s, "mais");
  }

  // Colunas (faixas de visitas)
  function colunas(id, rows) {
    var box = limpa(id), W = box.clientWidth || 420, H = 230, m = { l: 6, r: 6, t: 26, b: 28 };
    var iw = W - m.l - m.r, ih = H - m.t - m.b, passo = iw / rows.length, bw = Math.min(64, passo * 0.62);
    var max = Math.max.apply(null, rows.map(function (r) { return r.clientes; })) || 1;
    var s = el("svg", { width: W, height: H, role: "img", "aria-label": "Clientes por faixa de visitas" }, box);
    el("line", { x1: m.l, x2: W - m.r, y1: m.t + ih, y2: m.t + ih, class: "eixo-linha" }, s);
    rows.forEach(function (r, i) {
      var h = Math.max(2, ih * r.clientes / max), x = m.l + passo * i + (passo - bw) / 2, y = m.t + ih - h, rad = Math.min(4, h);
      var d = "M" + x + " " + (m.t + ih) + "v-" + (h - rad) + "a" + rad + " " + rad + " 0 0 1 " + rad + " -" + rad +
        "h" + (bw - 2 * rad) + "a" + rad + " " + rad + " 0 0 1 " + rad + " " + rad + "v" + (h - rad) + "z";
      var b = el("path", { d: d, fill: "var(--serie-1)" }, s);
      el("text", { x: x + bw / 2, y: y - 6, "text-anchor": "middle", class: "forte" }, s, num(r.clientes));
      el("text", { x: x + bw / 2, y: H - 8, "text-anchor": "middle" }, s, r.faixa);
      dicaEm(b, function () { return "<b>" + r.faixa + "</b><br>" + num(r.clientes) + " clientes"; });
    });
  }

  /* ---------- montagem ---------- */
  function segmento(id, opcoes, atual, aoClicar) {
    var c = document.getElementById(id); c.innerHTML = "";
    opcoes.forEach(function (o) {
      var b = document.createElement("button");
      b.type = "button"; b.textContent = o[1]; b.setAttribute("aria-pressed", o[0] === atual ? "true" : "false");
      b.addEventListener("click", function () { aoClicar(o[0]); });
      c.appendChild(b);
    });
  }

  function desenhar() {
    var d = D.por_canal[estado.canal], g = D.por_canal.todos, k = d.kpis, filtrado = estado.canal !== "todos";
    segmento("seg-canal", CANAIS.map(function (c) { return [c, NOME_CANAL[c]]; }), estado.canal, function (c) { estado.canal = c; location.hash = "canal=" + encodeURIComponent(c); });
    segmento("seg-prod", [["unidades", "Unidades"], ["receita", "Receita"]], estado.metrica, function (m) { estado.metrica = m; desenhar(); });

    var cards = [
      ["Faturamento", brl0(k.receita), filtrado ? pct(k.receita / g.kpis.receita * 100) + " do faturamento total" : "em 2025"],
      ["Vendas", num(k.vendas), filtrado ? pct(k.vendas / g.kpis.vendas * 100) + " das vendas totais" : "cupons emitidos"],
      ["Ticket médio", brl(k.ticket), filtrado ? "contra " + brl(g.kpis.ticket) + " no geral" : "por venda"],
      ["Lucro", brl0(k.lucro), "margem de " + pct(k.margem)],
      ["Clientes identificados", pct(k.pct_identificadas), "das vendas têm cliente cadastrado"]
    ];
    document.getElementById("kpis").innerHTML = cards.map(function (c) {
      return '<div class="kpi"><div class="rot">' + c[0] + '</div><div class="val">' + c[1] + '</div><div class="det">' + c[2] + "</div></div>";
    }).join("");

    // Q3
    linhas("g-mensal", d.mensal);
    document.getElementById("leg-mensal").innerHTML =
      '<span><i style="background:var(--serie-1)"></i>Gelados (sorvete, casquinha, picolé, milkshake, sundae)</span><span><i style="background:var(--serie-2)"></i>Açaí e bebidas</span>';
    tabela("t-mensal", [{ t: "Mês" }, { t: "Gelados", n: 1 }, { t: "Açaí e bebidas", n: 1 }, { t: "Total", n: 1 }],
      d.mensal.map(function (p) { return [MESES[p.mes - 1], brl0(p.gelados), brl0(p.outros), brl0(p.gelados + p.outros)]; }));

    // Q1
    var prods = d.produtos.slice().sort(function (a, b) { return b[estado.metrica] - a[estado.metrica]; });
    hbar("g-prod", prods.slice(0, 10).map(function (p) {
      return { rotulo: p.produto, valor: p[estado.metrica], texto: estado.metrica === "unidades" ? num(p.unidades) : brl0(p.receita),
        dica: "<b>" + p.produto + "</b><br>" + num(p.unidades) + " unidades<br>" + brl0(p.receita) };
    }), { aria: "Dez produtos mais vendidos", labelW: 190, valW: 70 });
    tabela("t-prod", [{ t: "Produto" }, { t: "Categoria" }, { t: "Unidades", n: 1 }, { t: "Receita", n: 1 }],
      prods.map(function (p) { return [p.produto, p.categoria, num(p.unidades), brl0(p.receita)]; }));

    // Q2
    var cats = d.categorias.slice().sort(function (a, b) { return b.lucro - a.lucro; });
    hbar("g-cat", cats.map(function (c) {
      return { rotulo: c.categoria, valor: c.lucro, texto: brl0(c.lucro) + " · " + pct(c.margem),
        dica: "<b>" + c.categoria + "</b><br>Receita: " + brl0(c.receita) + "<br>Lucro: " + brl0(c.lucro) + "<br>Margem: " + pct(c.margem) };
    }), { aria: "Lucro por categoria", labelW: 90, valW: 150 });
    tabela("t-cat", [{ t: "Categoria" }, { t: "Receita", n: 1 }, { t: "Lucro", n: 1 }, { t: "Margem", n: 1 }],
      cats.map(function (c) { return [c.categoria, brl0(c.receita), brl0(c.lucro), pct(c.margem)]; }));

    // Q4
    mapa("g-heat", d.heat);
    tabela("t-heat", [{ t: "Dia" }].concat(HORAS.map(function (h) { return { t: h + "h", n: 1 }; })),
      d.heat.map(function (l, i) { return [DIAS[i]].concat(l.map(num)); }));

    // Q5 (sempre os 3 canais)
    hbar("g-canal", D.canais.map(function (c) {
      return { rotulo: NOME_CANAL[c.canal], valor: c.ticket, texto: brl(c.ticket) + " · " + c.itens.toLocaleString("pt-BR") + " itens",
        op: !filtrado || c.canal === estado.canal ? 1 : 0.35,
        dica: "<b>" + NOME_CANAL[c.canal] + "</b><br>" + num(c.vendas) + " vendas<br>Receita: " + brl0(c.receita) };
    }), { aria: "Ticket médio por canal", labelW: 70, valW: 150 });
    tabela("t-canal", [{ t: "Canal" }, { t: "Vendas", n: 1 }, { t: "Receita", n: 1 }, { t: "Ticket médio", n: 1 }, { t: "Itens por venda", n: 1 }],
      D.canais.map(function (c) { return [NOME_CANAL[c.canal], num(c.vendas), brl0(c.receita), brl(c.ticket), c.itens.toLocaleString("pt-BR")]; }));

    // Q6
    hbar("g-pag", d.pagamentos.map(function (p) {
      var f = p.vendas / k.vendas * 100;
      return { rotulo: p.pagamento, valor: p.vendas, texto: pct(f),
        dica: "<b>" + p.pagamento + "</b><br>" + num(p.vendas) + " vendas<br>" + brl0(p.receita) };
    }), { aria: "Formas de pagamento", labelW: 130, valW: 60 });
    tabela("t-pag", [{ t: "Pagamento" }, { t: "Vendas", n: 1 }, { t: "%", n: 1 }, { t: "Receita", n: 1 }],
      d.pagamentos.map(function (p) { return [p.pagamento, num(p.vendas), pct(p.vendas / k.vendas * 100), brl0(p.receita)]; }));

    // Q7
    hbar("g-cli", d.clientes.map(function (c) {
      return { rotulo: c.cliente, valor: c.gasto, texto: brl0(c.gasto) + " · " + c.compras + " compras",
        dica: "<b>" + c.cliente + "</b><br>Bairro: " + c.bairro + "<br>" + c.compras + " compras<br>" + brl0(c.gasto) };
    }), { aria: "Dez clientes que mais gastaram", labelW: 130, valW: 140 });

    // Q8
    hbar("g-bairro", d.bairros.map(function (b) {
      return { rotulo: b.bairro, valor: b.receita, texto: brl0(b.receita),
        dica: "<b>" + b.bairro + "</b><br>" + brl0(b.receita) + "<br>" + b.clientes + " clientes · " + num(b.vendas) + " vendas" };
    }), { aria: "Receita por bairro", labelW: 130, valW: 80 });
    tabela("t-bairro", [{ t: "Bairro" }, { t: "Receita", n: 1 }, { t: "Vendas", n: 1 }, { t: "Clientes", n: 1 }],
      d.bairros.map(function (b) { return [b.bairro, brl0(b.receita), num(b.vendas), num(b.clientes)]; }));

    // Q9
    hbar("g-combo", d.combos.map(function (c) {
      return { rotulo: c.par.join(" + "), valor: c.vendas, texto: num(c.vendas) + " vendas",
        dica: "<b>" + c.par.join(" + ") + "</b><br>" + num(c.vendas) + " vendas" };
    }), { aria: "Pares de produtos mais comprados juntos", empilhado: true, valW: 90 });
    tabela("t-combo", [{ t: "Par de produtos" }, { t: "Vendas", n: 1 }],
      d.combos.map(function (c) { return [c.par.join(" + "), num(c.vendas)]; }));

    // Q10
    var f = d.fidelidade;
    document.getElementById("sub-fid").textContent = f.sumidos + " de " + f.total + " clientes identificados não compram há mais de 60 dias" +
      (filtrado ? " neste canal" : "") + ". Barras: clientes por número de visitas.";
    colunas("g-fid", f.faixas);
    tabela("t-fid", [{ t: "Visitas" }, { t: "Clientes", n: 1 }], f.faixas.map(function (x) { return [x.faixa, num(x.clientes)]; }));
  }

  function lerHash() {
    var m = /canal=([^&]+)/.exec(location.hash), c = m ? decodeURIComponent(m[1]) : "todos";
    estado.canal = CANAIS.indexOf(c) >= 0 ? c : "todos";
  }
  window.addEventListener("hashchange", function () { lerHash(); desenhar(); });
  var t;
  window.addEventListener("resize", function () { clearTimeout(t); t = setTimeout(desenhar, 120); });
  lerHash();
  desenhar();
})();
