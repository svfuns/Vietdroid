'use strict';

(function () {
  /* =========================================================================
     Live GPU WebGL Fluted-Glass Cyan-Teal Aurora Shader (Verity signature look)
     Falls back smoothly to animated Canvas 2D if WebGL is unavailable.
     Zero external dependencies, 100% CSP 'self' compliant.
     ========================================================================= */
  var VERT_SRC = [
    'attribute vec2 a_pos;',
    'varying vec2 v_uv;',
    'void main() {',
    '  v_uv = a_pos * 0.5 + 0.5;',
    '  gl_Position = vec4(a_pos, 0.0, 1.0);',
    '}'
  ].join('\n');

  var FRAG_SRC = [
    'precision highp float;',
    'varying vec2 v_uv;',
    'uniform vec2 u_res;',
    'uniform float u_time;',
    'uniform float u_mode;',
    'uniform float u_seed;',
    'uniform vec2 u_mouse;',
    '',
    'float hash(vec2 p) {',
    '  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);',
    '}',
    '',
    '// Moody Verity-style travelling localized cyan-teal pools over deep black #0D0D0F',
    'float flowField(vec2 p, float t) {',
    '  vec2 uv = p;',
    '  if (u_mode > 1.5 && u_mode < 2.5) {',
    '    uv.y = 1.0 - uv.y;',
    '  } else if (u_mode > 2.5) {',
    '    uv = vec2(1.0 - p.y, 1.0 - p.x);',
    '  }',
    '',
    '  // Subtle mouse pull on the light field',
    '  vec2 mShift = (u_mouse - 0.5) * 0.08;',
    '  uv += mShift;',
    '',
    '  // Travelling asymmetric diagonal light pools (keeps ~65% dark/moody, 1-2 glowing pools)',
    '  float a1 = 0.62 + u_seed * 0.53;',
    '  float a2 = 2.18 + u_seed * 0.37;',
    '  vec2 d1 = vec2(cos(a1), sin(a1));',
    '  vec2 d2 = vec2(cos(a2), sin(a2));',
    '',
    '  float flow1 = dot(uv, d1) * 1.65 + sin(dot(uv, d2) * 2.1 + t * 0.55) * 0.32 + t * 0.28;',
    '  float flow2 = dot(uv, d2.yx) * 1.45 + cos(dot(uv, d1.yx) * 1.9 - t * 0.48) * 0.28;',
    '',
    '  float gradT = (sin(flow1 * 1.55) * 0.5 + 0.5);',
    '  gradT += cos(flow2 * 1.35) * 1.25;',
    '  gradT += sin(dot(uv, d1 + d2) * 2.4 + t * 1.45) * 1.15;',
    '',
    '  float wave = smoothstep(0.65, 3.85, gradT);',
    '',
    '  // Concentrated sweeping glowing spotlight pool gliding horizontally along bottom',
    '  float spotX = 0.5 + 0.38 * sin(t * 0.52 + u_seed);',
    '  float spotY = 0.14 + 0.10 * cos(t * 0.68 + u_seed * 1.4);',
    '  float spot = exp(-pow((uv.x - spotX) * 2.6, 2.0) - pow((uv.y - spotY) * 2.9, 2.0));',
    '',
    '  float spot2X = 0.5 - 0.42 * cos(t * 0.37 + u_seed * 2.1);',
    '  float spot2Y = 0.22 + 0.12 * sin(t * 0.44);',
    '  float spot2 = exp(-pow((uv.x - spot2X) * 2.2, 2.0) - pow((uv.y - spot2Y) * 2.6, 2.0)) * 0.62;',
    '',
    '  float energy = clamp(wave * 0.58 + spot * 0.88 + spot2 * 0.65, 0.0, 1.0);',
    '',
    '  // Keep upper-center hero dark & clean while letting side curves rise smoothly',
    '  if (u_mode < 0.5) {',
    '    float horizon = 0.48 + 0.10 * sin(uv.x * 3.2 - t * 0.45) + 0.12 * pow(abs(uv.x - 0.42), 1.6);',
    '    float vMask = smoothstep(horizon + 0.16, 0.02, uv.y);',
    '    energy *= vMask;',
    '  }',
    '  return energy;',
    '}',
    '',
    'vec3 samplePalette(float t) {',
    '  vec3 c0 = vec3(0.051, 0.051, 0.059);',
    '  vec3 c1 = vec3(0.020, 0.105, 0.138);',
    '  vec3 c2 = vec3(0.032, 0.275, 0.345);',
    '  vec3 c3 = vec3(0.082, 0.590, 0.695);',
    '  vec3 c4 = vec3(0.180, 0.855, 0.945);',
    '',
    '  float s = clamp(t, 0.0, 1.0) * 4.0;',
    '  vec3 col = c0;',
    '  col = mix(col, c1, smoothstep(0.0, 1.0, s));',
    '  col = mix(col, c2, smoothstep(1.0, 2.0, s));',
    '  col = mix(col, c3, smoothstep(2.0, 3.0, s));',
    '  col = mix(col, c4, smoothstep(3.0, 4.0, s));',
    '  return col;',
    '}',
    '',
    'vec3 spectrumWeight(float f) {',
    '  float r = smoothstep(0.65, 0.0, f);',
    '  float g = sin(f * 3.14159265);',
    '  float b = smoothstep(0.35, 1.0, f);',
    '  return vec3(r, g, b);',
    '}',
    '',
    'void main() {',
    '  vec2 uv = v_uv;',
    '  float t = u_time * 0.65;',
    '',
    '  // Crisp architectural reeded/fluted glass prisms (~17px wide on desktop)',
    '  float ribPx = (u_mode < 0.5) ? 17.5 : 14.0;',
    '  float ribs = max(18.0, u_res.x / ribPx);',
    '  float cell = fract(uv.x * ribs);',
    '  float localX = (cell - 0.5) * 2.0;',
    '  float cylCurve = localX / sqrt(1.0 + 0.35 * localX * localX);',
    '  float lensEdge = localX * localX;',
    '',
    '  vec3 accum = vec3(0.0);',
    '  vec3 norm = vec3(0.0);',
    '',
    '  // 8-sample chromatic glass dispersion through each vertical flute',
    '  for (int i = 0; i < 8; i++) {',
    '    float fi = float(i) / 7.0;',
    '    float disp = (fi - 0.5) * 0.022 * (0.4 + 0.6 * lensEdge);',
    '    float refractX = cylCurve * (1.25 / ribs) + disp;',
    '    float refractY = (0.5 - lensEdge) * 0.012;',
    '    vec2 warped = vec2(clamp(uv.x + refractX, 0.0, 1.0), clamp(uv.y + refractY, 0.0, 1.0));',
    '',
    '    float e = flowField(warped, t);',
    '    vec3 col = samplePalette(e);',
    '    vec3 w = spectrumWeight(fi);',
    '    accum += col * w;',
    '    norm += w;',
    '  }',
    '',
    '  vec3 color = accum / max(norm, vec3(0.001));',
    '',
    '  // Crisp translucent glass prism bevel: dark left shadow + bright refracted right highlight',
    '  // Modulated by local light intensity so dark areas stay pure smooth #0D0D0F',
    '  float lum = dot(color - vec3(0.051), vec3(0.25, 0.60, 0.15));',
    '  float activeGlow = smoothstep(0.015, 0.25, lum);',
    '  float prismShade = mix(1.0, 0.42 + 0.72 * smoothstep(-1.0, 0.75, localX), activeGlow * 0.82);',
    '  float brightEdge = smoothstep(0.24, 0.03, abs(cell - 0.84)) * activeGlow * 0.32;',
    '  float darkSeam = smoothstep(0.11, 0.0, cell) * activeGlow * 0.55;',
    '',
    '  vec3 bg = vec3(0.051, 0.051, 0.059);',
    '  color = mix(bg, color * prismShade, 1.0 - darkSeam);',
    '  color += vec3(0.28, 0.88, 0.98) * brightEdge;',
    '',
    '  float grain = (hash(gl_FragCoord.xy + fract(u_time) * 43.0) - 0.5) * 0.012;',
    '  color = clamp(color + grain, 0.0, 1.0);',
    '  gl_FragColor = vec4(color, 1.0);',
    '}'
  ].join('\n');

  function createWebGLAurora(canvas, modeValue, seed) {
    var gl = canvas.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'low-power' })
          || canvas.getContext('experimental-webgl');
    if (!gl) return null;

    function compile(type, source) {
      var shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
        gl.deleteShader(shader);
        return null;
      }
      return shader;
    }

    var vs = compile(gl.VERTEX_SHADER, VERT_SRC);
    var fs = compile(gl.FRAGMENT_SHADER, FRAG_SRC);
    if (!vs || !fs) return null;

    var prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return null;

    var buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);

    var aPos = gl.getAttribLocation(prog, 'a_pos');
    var uRes = gl.getUniformLocation(prog, 'u_res');
    var uTime = gl.getUniformLocation(prog, 'u_time');
    var uMode = gl.getUniformLocation(prog, 'u_mode');
    var uSeed = gl.getUniformLocation(prog, 'u_seed');
    var uMouse = gl.getUniformLocation(prog, 'u_mouse');

    return function render(timeSec, mx, my) {
      var dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      var w = Math.max(1, Math.floor(canvas.clientWidth * dpr));
      var h = Math.max(1, Math.floor(canvas.clientHeight * dpr));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      gl.viewport(0, 0, w, h);
      gl.useProgram(prog);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.enableVertexAttribArray(aPos);
      gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
      gl.uniform2f(uRes, w, h);
      gl.uniform1f(uTime, timeSec);
      gl.uniform1f(uMode, modeValue);
      gl.uniform1f(uSeed, seed);
      if (uMouse) gl.uniform2f(uMouse, mx, my);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    };
  }

  function createCanvas2DAurora(canvas, modeValue, seed) {
    var ctx = canvas.getContext('2d');
    if (!ctx) return null;
    return function render(timeSec) {
      var w = Math.max(1, Math.floor(canvas.clientWidth));
      var h = Math.max(1, Math.floor(canvas.clientHeight));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
      ctx.fillStyle = '#09090B';
      ctx.fillRect(0, 0, w, h);

      var ribW = modeValue < 0.5 ? 24 : 18;
      var count = Math.ceil(w / ribW);
      for (var i = 0; i < count; i++) {
        var nx = (i + 0.5) / count;
        var wave = Math.sin(nx * 5.2 + timeSec * 0.7 + seed) * 0.5 + 0.5;
        var wave2 = Math.cos(nx * 3.1 - timeSec * 0.45 + seed) * 0.5 + 0.5;
        var arch = modeValue < 0.5 ? Math.exp(-Math.pow((nx - 0.5) * 1.45, 2)) : 0.9;
        var intensity = (0.35 + 0.65 * (wave * 0.6 + wave2 * 0.4)) * arch;
        var x = i * ribW;
        var grad = modeValue > 1.5 && modeValue < 2.5
          ? ctx.createLinearGradient(x, 0, x, h * 0.85)
          : ctx.createLinearGradient(x, h, x, h * 0.08);
        grad.addColorStop(0, 'rgba(200, 252, 255, ' + (0.68 * intensity).toFixed(3) + ')');
        grad.addColorStop(0.28, 'rgba(33, 210, 237, ' + (0.58 * intensity).toFixed(3) + ')');
        grad.addColorStop(0.62, 'rgba(10, 108, 134, ' + (0.28 * intensity).toFixed(3) + ')');
        grad.addColorStop(1, 'rgba(9, 9, 11, 0)');
        ctx.fillStyle = grad;
        ctx.fillRect(x + 1, 0, ribW - 2, h);

        ctx.fillStyle = 'rgba(255, 255, 255, ' + (0.09 * intensity).toFixed(3) + ')';
        ctx.fillRect(x + 2, 0, 2, h);
      }
    };
  }

  function setupAuroras() {
    var canvases = document.querySelectorAll('.aurora-canvas');
    if (!canvases.length) return;
    var modeMap = { hero: 0.0, card: 1.0, panel: 1.0, banner: 0.0, tall: 2.0, cta: 3.0 };
    var entries = [];
    var targetMouseX = 0.5;
    var targetMouseY = 0.5;
    var mouseX = 0.5;
    var mouseY = 0.5;

    window.addEventListener('pointermove', function (ev) {
      if (window.innerWidth > 0 && window.innerHeight > 0) {
        targetMouseX = ev.clientX / window.innerWidth;
        targetMouseY = 1.0 - ev.clientY / window.innerHeight;
      }
    }, { passive: true });

    canvases.forEach(function (canvas) {
      var modeKey = canvas.getAttribute('data-aurora') || 'card';
      var modeValue = modeMap[modeKey] !== undefined ? modeMap[modeKey] : 1.0;
      var seed = parseFloat(canvas.getAttribute('data-seed') || '0.5') || 0.5;
      var renderFn = createWebGLAurora(canvas, modeValue, seed) || createCanvas2DAurora(canvas, modeValue, seed);
      if (renderFn) {
        entries.push({ canvas: canvas, render: renderFn, visible: true });
      }
    });

    if (!entries.length) return;

    if ('IntersectionObserver' in window) {
      var observer = new IntersectionObserver(function (items) {
        items.forEach(function (item) {
          for (var i = 0; i < entries.length; i++) {
            if (entries[i].canvas === item.target) {
              entries[i].visible = item.isIntersecting;
            }
          }
        });
      }, { rootMargin: '120px' });
      entries.forEach(function (entry) { observer.observe(entry.canvas); });
    }

    var start = performance.now();
    function frame(now) {
      var t = (now - start) * 0.001;
      mouseX += (targetMouseX - mouseX) * 0.05;
      mouseY += (targetMouseY - mouseY) * 0.05;
      for (var i = 0; i < entries.length; i++) {
        if (entries[i].visible) {
          entries[i].render(t, mouseX, mouseY);
        }
      }
      window.requestAnimationFrame(frame);
    }
    window.requestAnimationFrame(frame);
  }

  /* =========================================================================
     Interactive UI (Use Cases, FAQ, Mobile Menu) — Pure Frontend, Zero Network
     ========================================================================= */
  var USE_CASES = {
    qa: {
      caption: 'VietDroid · Không gian Android 14',
      badge: 'Android 14 · CH Play',
      img: 'assets/screen-dashboard.png',
      title: '100 dòng máy thật sẵn sàng sử dụng',
      desc: 'Chọn nhanh mẫu máy bằng ô tìm kiếm, mở CH Play để cài ứng dụng hoặc chọn trực tiếp tệp APK có sẵn trên Windows.',
      stats: [
        ['Mẫu máy', '100 dòng máy'],
        ['Cài ứng dụng', 'CH Play + Tệp APK'],
        ['Chế độ chạy', 'Mượt / Siêu nhẹ']
      ]
    },
    profiles: {
      caption: 'VietDroid · Quản lý nhiều hồ sơ độc lập',
      badge: '100 mẫu máy',
      img: 'assets/screen-models.png',
      title: 'Mỗi máy ảo là một thiết bị tách biệt',
      desc: 'Các máy dùng chung bộ cài nền Android 14 để tiết kiệm ổ đĩa, nhưng tách riêng hoàn toàn dữ liệu, tài khoản và thông số thiết bị.',
      stats: [
        ['Lưu trữ', 'Tùy chọn ổ đĩa'],
        ['Tài khoản', 'Tách biệt từng máy'],
        ['Lối tắt', 'Mở thẳng từ Desktop']
      ]
    },
    weakpc: {
      caption: 'VietDroid · Tối ưu tự động cho máy yếu',
      badge: 'Siêu nhẹ · 2 GB',
      img: 'assets/screen-weakpc.png',
      title: 'Tự động phát hiện máy yếu ngay lúc mở',
      desc: 'Máy Windows cấu hình thấp được chọn sẵn chế độ Siêu nhẹ 2 GB RAM kèm tính năng lưu trạng thái mở nhanh.',
      stats: [
        ['RAM cấp', '2 GB tiết kiệm'],
        ['Khởi động', 'Lưu trạng thái nhanh'],
        ['Đồ họa', 'Tự động theo máy']
      ]
    },
    security: {
      caption: 'VietDroid · Tự tải Android 14 & cập nhật an toàn',
      badge: 'FREE FOREVER',
      img: 'assets/screen-autosetup.png',
      title: 'Miễn phí trọn đời, tải và cập nhật an toàn',
      desc: 'Không quảng cáo, không phần mềm cài kèm, không thu thập dữ liệu. Tự động tải Android 14 và cập nhật phiên bản mới ngay trong ứng dụng.',
      stats: [
        ['Chi phí', 'FREE FOREVER'],
        ['Quảng cáo', 'Không quảng cáo'],
        ['Cập nhật', 'Tự động an toàn']
      ]
    }
  };

  function setupUseCases() {
    var tabs = document.querySelectorAll('.usecase-tab');
    var caption = document.getElementById('preview-caption');
    var badge = document.getElementById('preview-badge');
    var img = document.getElementById('preview-img');
    var title = document.getElementById('preview-title');
    var desc = document.getElementById('preview-desc');
    var statsBox = document.getElementById('preview-stats');
    if (!tabs.length || !statsBox) return;

    function selectCase(key) {
      var data = USE_CASES[key];
      if (!data) return;
      tabs.forEach(function (btn) {
        var active = btn.getAttribute('data-case') === key;
        btn.classList.toggle('is-active', active);
        btn.setAttribute('aria-selected', active ? 'true' : 'false');
      });
      if (caption) caption.textContent = data.caption;
      if (badge) badge.textContent = data.badge;
      if (img && data.img) {
        img.setAttribute('src', data.img);
        img.setAttribute('alt', data.title);
      }
      if (title) title.textContent = data.title;
      if (desc) desc.textContent = data.desc;

      while (statsBox.firstChild) {
        statsBox.removeChild(statsBox.firstChild);
      }
      data.stats.forEach(function (entry) {
        var card = document.createElement('div');
        card.className = 'dash-stat';
        var label = document.createElement('span');
        label.className = 'dash-stat-label';
        label.textContent = entry[0];
        var val = document.createElement('strong');
        val.className = 'dash-stat-value';
        val.textContent = entry[1];
        card.appendChild(label);
        card.appendChild(val);
        statsBox.appendChild(card);
      });
    }

    tabs.forEach(function (btn) {
      btn.addEventListener('click', function () {
        selectCase(btn.getAttribute('data-case'));
      });
    });
  }

  function setupFaq() {
    var triggers = document.querySelectorAll('.faq-trigger');
    triggers.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var expanded = btn.getAttribute('aria-expanded') === 'true';
        var panel = btn.nextElementSibling;
        btn.setAttribute('aria-expanded', expanded ? 'false' : 'true');
        if (panel) panel.hidden = expanded;
      });
    });
  }

  function setupMobileMenu() {
    var toggle = document.querySelector('.nav-toggle');
    var menu = document.getElementById('mobile-menu');
    if (!toggle || !menu) return;
    toggle.addEventListener('click', function () {
      var open = toggle.getAttribute('aria-expanded') === 'true';
      toggle.setAttribute('aria-expanded', open ? 'false' : 'true');
      menu.hidden = open;
    });
    menu.querySelectorAll('a').forEach(function (link) {
      link.addEventListener('click', function () {
        toggle.setAttribute('aria-expanded', 'false');
        menu.hidden = true;
      });
    });
  }

  function setupLightbox() {
    var box = document.getElementById('lightbox');
    var imgEl = document.getElementById('lightbox-img');
    var capEl = document.getElementById('lightbox-caption');
    var closeBtn = document.getElementById('lightbox-close');
    if (!box || !imgEl) return;

    function close() {
      box.hidden = true;
    }

    document.querySelectorAll('.zoomable').forEach(function (target) {
      target.addEventListener('click', function () {
        imgEl.setAttribute('src', target.getAttribute('src') || '');
        imgEl.setAttribute('alt', target.getAttribute('alt') || 'VietDroid');
        if (capEl) capEl.textContent = target.getAttribute('alt') || '';
        box.hidden = false;
      });
    });

    if (closeBtn) closeBtn.addEventListener('click', close);
    box.addEventListener('click', function (ev) {
      if (ev.target === box) close();
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape' && !box.hidden) close();
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    setupAuroras();
    setupUseCases();
    setupFaq();
    setupMobileMenu();
    setupLightbox();
  });
})();
