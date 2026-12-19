/* Knowlib 试题 Markdown 解析器（QuizParser.ets 的 JS 移植）
 * 把「Knowlib 试题 Markdown」解析成题目数组；再由 mdToHtml 转成答题页所需的 HTML 字段。
 * 全局导出：window.KnowlibQuiz = { parse, typeName, defaultScore, mdToHtml, buildDataJson, toBase64Url }
 */
(function () {
  var QT_CHOICE = 'choice', QT_BLANK = 'blank', QT_JUDGE = 'judge', QT_SHORT = 'short', QT_CALC = 'calc';

  function typeName(t) {
    if (t === QT_CHOICE) { return '选择题'; }
    if (t === QT_BLANK) { return '填空题'; }
    if (t === QT_JUDGE) { return '判断题'; }
    if (t === QT_SHORT) { return '简答题'; }
    if (t === QT_CALC) { return '计算题'; }
    return '题目';
  }
  function defaultScore(t) {
    if (t === QT_CHOICE || t === QT_BLANK || t === QT_JUDGE) { return 2; }
    if (t === QT_SHORT) { return 5; }
    if (t === QT_CALC) { return 10; }
    return 2;
  }

  var seq = 0;
  function newId() { seq++; return 'qy_' + Date.now() + '_' + seq; }

  // ---------- md -> html（与 QuizShare.ets 的 mdToHtml 一致）----------
  function escHtml(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function mdLists(s) {
    var lines = s.split('\n'), out = [], i = 0;
    while (i < lines.length) {
      var t = lines[i].trim();
      if (t.indexOf('- ') === 0 || t.indexOf('* ') === 0 || t.indexOf('• ') === 0) {
        var items = [];
        while (i < lines.length) {
          var u = lines[i].trim();
          if (u.indexOf('- ') === 0 || u.indexOf('* ') === 0 || u.indexOf('• ') === 0) { items.push(u.substring(2).trim()); i++; }
          else { break; }
        }
        var h = '<ul class="pul">';
        for (var k = 0; k < items.length; k++) { h += '<li>' + items[k] + '</li>'; }
        out.push(h + '</ul>');
      } else { out.push(lines[i]); i++; }
    }
    return out.join('\n');
  }
  function mdStripRow(row) { return String(row).trim().replace(/^>\s?/, ''); }
  function mdSplitRow(row) {
    var r = mdStripRow(row);
    if (r.charAt(0) === '|') { r = r.substring(1); }
    if (r.charAt(r.length - 1) === '|') { r = r.substring(0, r.length - 1); }
    return r.split('|').map(function (c) { return c.trim(); });
  }
  function mdIsSepRow(row) {
    var cells = mdSplitRow(row), ok = 0;
    for (var i = 0; i < cells.length; i++) { if (/^:?-{2,}:?$/.test(cells[i])) { ok++; } }
    return ok > 0 && ok === cells.length;
  }
  function mdIsRow(row) { return mdStripRow(row).indexOf('|') >= 0; }
  function mdTableHtml(rows) {
    if (rows.length === 0) { return ''; }
    var cells = rows.map(mdSplitRow), head = null, body = cells;
    if (cells.length >= 2) {
      var sep = true;
      for (var i = 0; i < cells[1].length; i++) { if (!/^:?-{2,}:?$/.test(cells[1][i])) { sep = false; } }
      if (sep) { head = cells[0]; body = cells.slice(2); }
    }
    var h = '<table class="ptab">';
    if (head) { h += '<tr>'; for (var a = 0; a < head.length; a++) { h += '<th>' + head[a] + '</th>'; } h += '</tr>'; }
    for (var r = 0; r < body.length; r++) { h += '<tr>'; for (var c = 0; c < body[r].length; c++) { h += '<td>' + body[r][c] + '</td>'; } h += '</tr>'; }
    return h + '</table>';
  }
  function mdTables(s) {
    // 表格被挤在一行时先拆行： || -> |\n| ；「：|」前换行
    var _l = s.split('\n');
    for (var _i = 0; _i < _l.length; _i++) {
      var _L = _l[_i];
      if (_L.indexOf('|') >= 0 && /-{2,}/.test(_L) && (_L.indexOf('||') >= 0 || /[:：]\s*\|/.test(_L))) {
        _l[_i] = _L.replace(/\|\|/g, '|\n|').replace(/([:：])\s*\|/g, '$1\n|');
      }
    }
    s = _l.join('\n');
    var lines = s.split('\n'), out = [], i = 0;
    while (i < lines.length) {
      if (mdIsRow(lines[i])) {
        var j = i, block = [];
        while (j < lines.length && (mdIsRow(lines[j]) || mdIsSepRow(lines[j]))) { block.push(lines[j]); j++; }
        var sep = false;
        for (var k = 0; k < block.length; k++) { if (mdIsSepRow(block[k])) { sep = true; } }
        if (block.length >= 2 && sep) { out.push(mdTableHtml(block)); i = j; }
        else { out.push(lines[i]); i++; }
      } else { out.push(lines[i]); i++; }
    }
    return out.join('\n');
  }
  function mdToHtml(s) {
    if (s == null || s === '') { return ''; }
    var re = /!\[[^\]]*\]\(([^)\s]+)\)/g, out = '', last = 0, m = re.exec(s);
    while (m) {
      out += escHtml(s.substring(last, m.index));
      out += '<img class="stemimg" src="' + escHtml(m[1]) + '" alt="">';
      last = m.index + m[0].length;
      m = re.exec(s);
    }
    out += escHtml(s.substring(last));
    out = out.replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');
    // 源里要点没换行时：句末后的「- 」拆成新行
    out = out.replace(/([。；;！？!?])\s*-\s+/g, '$1\n- ');
    out = mdLists(out);
    out = mdTables(out);
    return out;
  }

  // ---------- 解析器 ----------
  function sectionOf(line) {
    var l = line.trim();
    var m = /^(#{1,2})\s+(.*)$/.exec(l);
    if (m === null) { return ''; }
    var t = m[2];
    // 必须放在「选择题」之前：像「多项选择题」这种写法也含「选择题」
    if (t.indexOf('多选') >= 0) { return 'sec_multi'; }
    if (t.indexOf('选择题') >= 0 || t.indexOf('单选') >= 0) { return QT_CHOICE; }
    if (t.indexOf('判断题') >= 0) { return QT_JUDGE; }
    if (t.indexOf('填空题') >= 0) { return QT_BLANK; }
    if (t.indexOf('简答题') >= 0) { return QT_SHORT; }
    if (t.indexOf('计算题') >= 0) { return QT_CALC; }
    // 其它板块（如「一、基础题」「二、案例分析」）不丢弃、也不硬套类型：
    // 开一个新板块，逐题按内容自动判定交互类型
    return 'auto';
  }

  /** 判断题答案归一：对/错 或 IELTS 的 YES/NO/TRUE/FALSE/NOT GIVEN */
  function judgeCanon(s) {
    var raw = String(s == null ? '' : s).trim();
    var u = raw.replace(/\s+/g, ' ').toUpperCase();
    if (raw === '对' || raw === '正确' || raw === '√' || raw === '✓' || raw === '是') { return '对'; }
    if (raw === '错' || raw === '错误' || raw === '×' || raw === '✗' || raw === '✘' || raw === '否') { return '错'; }
    if (u === 'T') { return '对'; }
    if (u === 'F') { return '错'; }
    if (u === 'YES') { return 'YES'; }
    if (u === 'NO') { return 'NO'; }
    if (u === 'TRUE') { return 'TRUE'; }
    if (u === 'FALSE') { return 'FALSE'; }
    if (u === 'NOT GIVEN' || u === 'NOTGIVEN' || u === 'NG') { return 'NOT GIVEN'; }
    return '';
  }
  function judgeOptsFor(canon, hint) {
    if (canon === '对' || canon === '错') { return null; }
    if (hint === 'TFNG' || canon === 'TRUE' || canon === 'FALSE') { return ['TRUE', 'FALSE', 'NOT GIVEN']; }
    if (hint === 'YNNG' || canon === 'YES' || canon === 'NO') { return ['YES', 'NO', 'NOT GIVEN']; }
    return ['YES', 'NO', 'NOT GIVEN'];
  }
  function mapJudgeAns(canon, opts) {
    if (!opts || opts.indexOf(canon) >= 0) { return canon; }
    if (canon === 'YES' && opts.indexOf('TRUE') >= 0) { return 'TRUE'; }
    if (canon === 'NO' && opts.indexOf('FALSE') >= 0) { return 'FALSE'; }
    if (canon === 'TRUE' && opts.indexOf('YES') >= 0) { return 'YES'; }
    if (canon === 'FALSE' && opts.indexOf('NO') >= 0) { return 'NO'; }
    return canon;
  }

  /** 按题干/选项/答案的内容猜题型（用于「按 md 原样分板块」的情况） */
  function detectType(block) {
    var lines = block.split('\n');
    var head = stripNumber((lines[0] || '').trim());
    var opts = collectOptions(block);
    if (opts.length >= 2) { return QT_CHOICE; }
    var bm = /[（(]\s*\*\*\s*([^）)\n]{1,26})\s*\*\*\s*[）)]/.exec(head);
    if (bm) {
      var raw = bm[1].trim();
      if (judgeCanon(raw) !== '') { return QT_JUDGE; }
      if (/^[A-Za-z]{1,26}$/.test(raw)) { return QT_CHOICE; }
    }
    if (/_{2,}|＿{2,}/.test(block) || /<span[^>]*border-bottom/.test(block)) { return QT_BLANK; }
    if (/(解答|参考答案|答案)\s*[:：]/.test(block)) { return QT_SHORT; }
    return QT_SHORT;
  }
  function htmlToMd(s) {
    var out = s;
    out = out.replace(/<b>([\s\S]*?)<\/b>/g, '**$1**');
    out = out.replace(/<strong>([\s\S]*?)<\/strong>/g, '**$1**');
    out = out.replace(/<sup>([\s\S]*?)<\/sup>/g, '$$^{$1}$$');
    out = out.replace(/<sub>([\s\S]*?)<\/sub>/g, '$$_{$1}$$');
    out = out.replace(/<[^>]*>/g, '');
    out = out.replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"');
    return out.trim();
  }
  function stripNumber(block) { return block.replace(/^\s*#{0,4}\s*\d+\s*[.、．]\s*/, ''); }
  function normJudge(s) {
    var t = s.trim();
    if (t === '对' || t === '正确' || t === '√' || t === '✓' || t === 'T' || t === 'true' || t === '是') { return '对'; }
    if (t === '错' || t === '错误' || t === '×' || t === '✗' || t === '✘' || t === 'F' || t === 'false' || t === '否') { return '错'; }
    return t;
  }

  function splitBlocks(lines, type) {
    var out = [], buf = [];
    var answered = false;   // 当前块是否已进入「答案区」（答案列表里的 1. 2. 3. 不能再当新题切开）
    function push() {
      var b = buf.join('\n').trim();
      if (b !== '') { out.push(b); }
      buf = [];
      answered = false;
    }
    for (var i = 0; i < lines.length; i++) {
      var l = lines[i];
      var t = l.trim();
      if (t === '---') { push(); continue; }
      var isHashStart = /^#{1,4}\s*\d+\s*[.、．]/.test(t);          // 「### 1. 题干」一定是新题
      var isPlainStart = /^\d+\s*[.、．]/.test(t);                    // 裸「1.」要结合上下文
      if (buf.length > 0 && (isHashStart || (isPlainStart && !answered))) { push(); }
      // 「**答案：**」「答案：」「解析：」出现后，本块进入答案区
      if ((type === QT_SHORT || type === QT_CALC) && /(答案|参考答案|解答|解析|分析)\s*[:：]/.test(t)) { answered = true; }
      buf.push(l);
    }
    push();
    return out;
  }
  function isMetaLine(t) {
    if (t === '') { return false; }
    if (t.indexOf('---') === 0) { return true; }
    if (t.charAt(0) === '>') { return true; }
    if (/^\**\s*(参考答案|答案|解析|题目|解答|解\b)\s*[:：]/.test(t)) { return true; }
    if (/^\**\s*(注|注意)\s*[:：]/.test(t)) { return true; }
    return false;
  }
  function _optBoundary(text, idx) {
    if (idx <= 0) { return true; }
    var c = text.charAt(idx - 1);
    if (c === '\n' || c === '>' || c === '|' || c === '*') { return true; }
    if (c === ' ' || c === '\t' || c === '\u3000') {
      if (idx < 2) { return true; }
      var c2 = text.charAt(idx - 2);
      return c2 === '\n' || c2 === '>' || c2 === ' ' || c2 === '\t' || c2 === '\u3000' || c2 === '|' || c2 === '；' || c2 === ';';
    }
    return false;
  }
  function collectOptions(block) {
    var out = [];
    var hasSpan = block.indexOf('<span') >= 0;
    var lines = block.split('\n'), keep = [];
    for (var i = 0; i < lines.length; i++) { if (!isMetaLine(lines[i].trim())) { keep.push(lines[i]); } }
    var text = keep.join('\n');
    if (hasSpan) {
      var spanRe = /<span[^>]*>([\s\S]*?)<\/span>/g, m = spanRe.exec(text);
      while (m) {
        var inner = m[1];
        var bold = inner.indexOf('<b>') >= 0 || inner.indexOf('**') >= 0;
        var txt = htmlToMd(inner).replace(/\*\*/g, '').trim();
        var om = /^\**\s*([A-Za-z])\s*[.、．]\s*([\s\S]*)$/.exec(txt);
        if (om) { out.push({ label: om[1].toUpperCase(), text: om[2].replace(/\*\*/g, '').trim(), bold: bold }); }
        m = spanRe.exec(text);
      }
      if (out.length > 0) { return out; }
    }
    var marks = [], starts = [], labelRe = /([A-Z])\s*[.、．]\s*/g, mm = labelRe.exec(text);
    while (mm) {
      if (!_optBoundary(text, mm.index)) { mm = labelRe.exec(text); continue; }
      marks.push(mm[1]); starts.push(mm.index + mm[0].length); mm = labelRe.exec(text);
    }
    for (var j = 0; j < marks.length; j++) {
      var segEnd = (j + 1 < marks.length) ? starts[j + 1] : text.length;
      var seg = text.substring(starts[j], segEnd);
      seg = seg.replace(/[A-Z]\s*[.、．]\s*$/, '');
      seg = htmlToMd(seg).replace(/\*\*/g, '').trim();
      var bold2 = seg.indexOf('**') >= 0 || text.substring(starts[j], segEnd).indexOf('**') >= 0;
      if (seg !== '') { out.push({ label: marks[j], text: seg, bold: bold2 }); }
    }
    return out;
  }
  function extractAnalysis(lines) {
    var idx = -1;
    for (var i = 0; i < lines.length; i++) {
      var _raw = lines[i];
      var _t = _raw.replace(/^\s*>\s*/, '').trim();
      // 【解析】/ 解析：/ 答案解析：/ 分析：/ 详解：/ 解答：
      if (/^\**\s*[【\[]?\s*(答案解析|答案分析|解析|分析|详解|解答)\s*[】\]]?\s*[:：]/.test(_t)) { idx = i; break; }
      // 引用块/正文里的 ✅ ✔ 标记
      if (_t.indexOf('✅') >= 0 || _t.indexOf('✔') >= 0) { idx = i; break; }
      // 引用块里出现「解析/分析/详解」字样
      if (_raw.trim().charAt(0) === '>' && _t.length > 2 && /解析|分析|详解/.test(_t)) { idx = i; break; }
    }
    if (idx < 0) { return ''; }
    var buf = [];
    for (var k = idx; k < lines.length; k++) {
      var t = lines[k];
      if (k > idx && t.trim() === '---') { break; }
      buf.push(t);
    }
    var s = buf.join('\n');
    s = s.replace(/^[ \t]*>[ \t]?/gm, '');
    s = s.replace(/^[ \t]*✅[ \t]*/gm, '');
    s = s.replace(/^\s*\**\s*[A-Ja-j对错]\s*\**\s*[—\-–]\s*/, '');
    s = s.replace(/^\s*\**\s*(解析|答案)\s*[:：]\s*\**\s*/, '');
    s = s.replace(/^\s*\**\s*解析\s*[:：]\s*\**\s*/, '');
    return s.trim();
  }
  function extractInlineAnswer(lines) {
    for (var i = 0; i < lines.length; i++) {
      var t = lines[i].trim();
      var m = /^\**\s*(参考答案|答案)\s*[:：]\s*(.*)$/.exec(t);
      if (m === null) { continue; }
      var v = m[2].replace(/\**/g, '').trim();
      if (v !== '') { return v; }
      for (var j = i + 1; j < lines.length; j++) {
        var u = lines[j].replace(/\**/g, '').trim();
        if (u === '' || u === '---') { continue; }
        return u;
      }
    }
    return '';
  }
  function spanAnswers(block) {
    var parts = [], re = /<span[^>]*border-bottom[^>]*>([\s\S]*?)<\/span>/g, m = re.exec(block);
    while (m) { var t = htmlToMd(m[1]).replace(/\*\*/g, '').trim(); if (t !== '') { parts.push(t); } m = re.exec(block); }
    return parts.join('、');
  }

  function stemOf(lines, stop) {
    var keep = [];
    var end = stop < lines.length ? stop : lines.length;
    for (var i = 0; i < end; i++) {
      var tt = lines[i].trim();
      if (tt === '' || isMetaLine(tt)) { continue; }
      keep.push(i === 0 ? stripNumber(tt) : tt);
    }
    return keep.join('\n').trim();
  }
  function choiceStop(lines) {
    for (var i = 0; i < lines.length; i++) {
      var tt = lines[i].trim();
      if (i > 0 && isMetaLine(tt)) { return i; }
      if (/<div[^>]*display:\s*flex/i.test(tt)) { return i; }
      if (/^\**\s*[A-Z]\s*[.、．]\s*/.test(tt)) { return i; }
      if (/<span[^>]*>[\s\S]*[A-Z]\s*[.、．]/.test(tt)) { return i; }
    }
    return lines.length;
  }
  function buildChoice(block) {
    var q = { type: QT_CHOICE, options: [], answer: '', analysis: '', stem: '' };
    var lines = block.split('\n');
    var head = stemOf(lines, choiceStop(lines));
    var opts = collectOptions(block);
    for (var i = 0; i < opts.length; i++) { q.options.push({ label: opts[i].label, text: opts[i].text }); }
    var ans = '';
    var am = /(?:参考答案|答案)\s*[:：]\s*\**\s*([A-Za-z](?:[\s、,，;；/]*[A-Za-z])*)/.exec(block);
    if (am) { ans = am[1].replace(/[^A-Za-z]/g, '').toUpperCase(); }
    if (ans === '') {
      var bm = /[（(]\s*\*\*\s*([A-Za-z]{1,26})\s*\*\*\s*[）)]/.exec(head);
      if (bm) { ans = bm[1].toUpperCase(); }
    }
    if (ans === '') {
      var boldLabels = '';
      for (var k = 0; k < opts.length; k++) { if (opts[k].bold) { boldLabels += opts[k].label; } }
      if (boldLabels !== '') { ans = boldLabels; }
    }
    q.stem = head.replace(/[（(]\s*\*\*\s*[A-Za-z]{1,26}\s*\*\*\s*[）)]/g, '（　）').trim();
    q.answer = ans;
    q.analysis = extractAnalysis(lines);
    return q;
  }
  function buildBlank(block) {
    var q = { type: QT_BLANK, options: [], answer: '', analysis: '', stem: '' };
    var lines = block.split('\n');
    var head = stemOf(lines, lines.length);
    var ans = extractInlineAnswer(lines);
    if (ans === '') { ans = spanAnswers(block); }
    var stem = head.replace(/<span[^>]*border-bottom[^>]*>[\s\S]*?<\/span>/g, '＿＿＿');
    q.stem = htmlToMd(stem).trim();
    q.answer = ans;
    q.analysis = extractAnalysis(lines);
    return q;
  }
  function buildJudge(block, hint) {
    var q = { type: QT_JUDGE, options: [], answer: '', analysis: '', stem: '' };
    var lines = block.split('\n');
    var head = stemOf(lines, lines.length);
    var ans = '';
    // 题干括号里的答案：（**√ 正确**）/（**对**）/（**YES**）/（**NOT GIVEN**）
    var bm = /[（(]\s*\*\*\s*([^）)\n]+?)\s*\*\*\s*[）)]/.exec(head);
    if (bm) {
      var raw = bm[1].trim();
      ans = judgeCanon(raw);
      head = head.replace(bm[0], '').trim();
    }
    head = head.replace(/[（(]\s*[）)]\s*[。.]?\s*$/g, '').trim();
    q.stem = htmlToMd(head).trim();
    if (ans === '') {
      var m = /(?:参考答案|答案)\s*[:：]\s*\**\s*(NOT\s*GIVEN|YES|NO|TRUE|FALSE|正确|错误|对|错|√|×|✓|✗|T|F|是|否)/i.exec(block);
      if (m) { ans = judgeCanon(m[1]); }
    }
    if (ans !== '对' && ans !== '错') {
      var opts = judgeOptsFor(ans, hint);
      q.judgeOpts = opts;
      ans = mapJudgeAns(ans, opts);
    }
    q.answer = ans;
    q.analysis = extractAnalysis(lines);
    return q;
  }
  function buildLong(block) {
    var q = { type: QT_SHORT, options: [], answer: '', analysis: '', stem: '' };
    var lines = block.split('\n');
    var start = stripNumber(lines[0].trim()).replace(/^#+\s*/, '').trim();
    var cut = -1;
    for (var i = 1; i < lines.length; i++) {
      var t = lines[i].trim();
      if (/^\**\s*(解答|参考答案|答案)\s*[:：]?\**\s*$/.test(t) || /^\**\s*(解答|参考答案|答案)\s*[:：]/.test(t)) { cut = i; break; }
    }
    if (cut < 0) {
      q.stem = start;
      var rest = [];
      for (var j = 1; j < lines.length; j++) { rest.push(lines[j]); }
      q.answer = rest.join('\n').trim();
      return q;
    }
    var stemLines = [start];
    for (var a = 1; a < cut; a++) { var tt = lines[a].trim(); if (tt !== '') { stemLines.push(tt); } }
    q.stem = stemLines.join('\n\n');
    var ansLines = [];
    for (var b = cut; b < lines.length; b++) { ansLines.push(lines[b]); }
    var ans = ansLines.join('\n').trim();
    ans = ans.replace(/^\**\s*(解答|参考答案|答案)\s*[:：]?\**\s*/, '').trim();
    q.answer = ans;
    q.analysis = '';
    return q;
  }

  var lastReport = null;
  function getLastReport() { return lastReport; }
  function _qno(blk, fallback) {
    var m = /^\s*#{0,4}\s*(\d+)\s*[.、．]/.exec(String(blk).split('\n')[0]);
    return m ? m[1] : String(fallback);
  }
  function _validateQ(q) {
    if (!q) { return '内容无法解析'; }
    if (!String(q.stem || '').trim()) { return '题干为空'; }
    if (q.type === QT_CHOICE) {
      if (!q.options || q.options.length < 2) { return '选项少于 2 个（选项要写成「A. 内容」一行一个）'; }
      if (!q.answer) { return '没识别到答案（题干括号写（**A**）或写「参考答案：A」）'; }
      var labs = {};
      for (var i = 0; i < q.options.length; i++) { labs[q.options[i].label] = 1; }
      var ans = String(q.answer).toUpperCase();
      for (var j = 0; j < ans.length; j++) {
        var ch = ans.charAt(j);
        if (ch >= 'A' && ch <= 'Z' && !labs[ch]) { return '答案「' + ans + '」里有不存在的选项 ' + ch; }
      }
    } else if (q.type === QT_JUDGE) {
      var jopts = q.judgeOpts && q.judgeOpts.length ? q.judgeOpts : ['对', '错'];
      if (!q.answer || jopts.indexOf(q.answer) < 0) { return '没识别到判断答案（' + jopts.join('/') + '）'; }
    } else {
      if (!String(q.answer || '').trim()) { return '没识别到答案'; }
    }
    return '';
  }
  function parseWithReport(md) {
    var qs = parse(md);
    return { questions: qs, report: lastReport || { total: 0, ok: 0, byType: {}, failed: [] } };
  }
  function parse(md) {
    var text = md.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
    var lines = text.split('\n');
    var secs = [], cur = null;
    for (var i = 0; i < lines.length; i++) {
      var t = sectionOf(lines[i]);
      if (t !== '') {
        var _nm = String(lines[i]).replace(/^#{1,3}\s*/, '').trim();
        cur = { type: t, lines: [], name: _nm };
        secs.push(cur);
      } else if (cur !== null) { cur.lines.push(lines[i]); }
    }
    var out = [];
    var rep = { total: 0, ok: 0, byType: {}, failed: [] };
    lastReport = rep;
    for (var s = 0; s < secs.length; s++) {
      if (secs[s].type === 'skip') { continue; }
      var isMultiSec = (secs[s].type === 'sec_multi');
      var isAuto = (secs[s].type === 'auto');
      var realType = isMultiSec ? QT_CHOICE : (isAuto ? QT_CHOICE : secs[s].type);
      var blocks = splitBlocks(secs[s].lines, realType);
      var _secText = secs[s].lines.join('\n');
      var _jhint = /\b(TRUE|FALSE)\b/i.test(_secText) ? 'TFNG' : (/\b(YES|NO)\b/i.test(_secText) ? 'YNNG' : '');
      for (var b = 0; b < blocks.length; b++) {
        var blk = blocks[b];
        // auto 板块：只收「看起来是题目」的块（题号开头），避免把说明文字当题
        if (isAuto) {
          var head20 = blk.trim().substring(0, 24);
          if (!/\d+\s*[.、．]/.test(head20)) { continue; }
        }
        var bt = isAuto ? detectType(blk) : realType;
        var q = build(blk, bt, _jhint);
        rep.total++;
        if (q === null) {
          rep.failed.push({ no: _qno(blk, rep.total), type: typeName(bt), reason: '内容无法解析' });
          continue;
        }
        if (q !== null) {
          if (isMultiSec) { q.multi = true; }
          if (isAuto && q.options && q.options.length > 1 && String(q.answer || '').length > 1) {
            q.multi = true;
          }
          q.id = newId(); q.score = defaultScore(q.type);
          if (secs[s].name) { q.section = secs[s].name; }
          out.push(q);
          var _vr = _validateQ(q);
          if (_vr) {
            rep.failed.push({ no: _qno(blk, rep.total), type: typeName(q.type), reason: _vr });
          } else {
            rep.ok++;
            rep.byType[q.type] = (rep.byType[q.type] || 0) + 1;
          }
        }
      }
    }
    return out;
  }
  function build(block, type, hint) {
    if (type === QT_CHOICE) { return buildChoice(block); }
    if (type === QT_BLANK) { return buildBlank(block); }
    if (type === QT_JUDGE) { return buildJudge(block, hint); }
    var q = buildLong(block); q.type = type; return q;
  }

  // ---------- 组装给答题页用的 DATA（字段为 HTML）----------
  function buildDataJson(title, questions, total) {
    var items = [];
    for (var i = 0; i < questions.length; i++) {
      var q = questions[i], opts = [];
      for (var j = 0; j < (q.options || []).length; j++) {
        opts.push({ label: q.options[j].label, text: mdToHtml(q.options[j].text) });
      }
      var stemHtml = mdToHtml(q.stem);
      if (q.img) { stemHtml += '<div class="qimgbox"><img src="' + escHtml(q.img) + '" alt="题目插图"></div>'; }
      items.push({
        type: q.type, typeName: typeName(q.type), section: q.section || '', stem: stemHtml, score: q.score,
        options: opts, answer: q.answer, answerMd: mdToHtml(q.answer), analysis: mdToHtml(q.analysis),
        multi: q.multi === true, img: q.img || ''
      });
      if (q.judgeOpts && q.judgeOpts.length) { items[items.length - 1].judgeOpts = q.judgeOpts; }
    }
    return JSON.stringify({ title: title, total: total, used: '0 分 0 秒', logo: '', questions: items });
  }
  function toBase64Url(str) {
    var b64 = btoa(unescape(encodeURIComponent(str)));
    return b64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }

  // ---------- HTML 反向：把导出页里的 HTML 字段转回 markdown ----------
  function mdFromHtml(h) {
    if (h == null) { return ''; }
    var s = String(h);
    s = s.replace(/<b>([\s\S]*?)<\/b>/gi, '**$1**');
    s = s.replace(/<strong>([\s\S]*?)<\/strong>/gi, '**$1**');
    s = s.replace(/<img[^>]*src="([^"]*)"[^>]*>/gi, '![]($1)');
    s = s.replace(/<br\s*\/?>/gi, '\n');
    s = s.replace(/<\/li>/gi, '\n').replace(/<li[^>]*>/gi, '- ');
    s = s.replace(/<\/(ul|ol|p|div|tr|table)>/gi, '\n');
    s = s.replace(/<\/(td|th)>/gi, ' | ');
    s = s.replace(/<[^>]+>/g, '');
    s = s.replace(/&nbsp;/g, ' ').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&amp;/g, '&');
    return s.replace(/\n{3,}/g, '\n\n').trim();
  }
  /** 从 Knowlib 导出的单文件 HTML 中提取 `var DATA = {...}` */
  function extractDataFromHtml(html) {
    var i = html.indexOf('var DATA');
    if (i < 0) { return null; }
    var k = html.indexOf('=', i);
    if (k < 0) { return null; }
    k = k + 1;
    var depth = 0, j = k, inStr = false, q = '', esc = false, started = false;
    for (; j < html.length; j++) {
      var c = html.charAt(j);
      if (inStr) { if (esc) { esc = false; } else if (c === '\\') { esc = true; } else if (c === q) { inStr = false; } continue; }
      if (c === '"' || c === "'") { inStr = true; q = c; started = true; continue; }
      if (c === '{') { depth++; started = true; } else if (c === '}') { depth--; if (depth === 0) { j++; break; } }
    }
    var json = html.slice(k, j).trim();
    try { return JSON.parse(json); } catch (e) { return null; }
  }

  window.KnowlibQuiz = {
    parse: parse, parseWithReport: parseWithReport, getLastReport: getLastReport, typeName: typeName, defaultScore: defaultScore, mdToHtml: mdToHtml,
    buildDataJson: buildDataJson, toBase64Url: toBase64Url,
    mdFromHtml: mdFromHtml, extractDataFromHtml: extractDataFromHtml
  };
})();
