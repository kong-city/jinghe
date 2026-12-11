/* 精核 · 本地界面逻辑（原生 JS，无依赖） */
"use strict";

(function () {
  var POLL_MS = 400;
  var $ = function (id) { return document.getElementById(id); };

  var el = {
    inputPath: $("inputPath"),
    outPath: $("outPath"),
    btnPickFiles: $("btnPickFiles"),
    btnBrowseOut: $("btnBrowseOut"),
    btnPreview: $("btnPreview"),
    btnPreviewInline: $("btnPreviewInline"),
    btnRun: $("btnRun"),
    btnRunAndIngest: $("btnRunAndIngest"),
    btnCancel: $("btnCancel"),
    btnOpenMerged: $("btnOpenMerged"),
    optOpenMerged: $("optOpenMerged"),
    btnRefreshHistory: $("btnRefreshHistory"),
    historyList: $("historyList"),
    historyEmpty: $("historyEmpty"),
    errorBar: $("errorBar"),
    runStatus: $("runStatus"),
    progressBar: $("progressBar"),
    inputMeta: $("inputMeta"),
    dropZone: $("dropZone"),
    toast: $("toast"),
    fileListTitle: $("fileListTitle"),
    fileList: $("fileList"),
    fileListEmpty: $("fileListEmpty"),
    btnToggleFiles: $("btnToggleFiles"),
    fileCheckAll: $("fileCheckAll"),
    fileCheckAllWrap: $("fileCheckAllWrap"),
    mSuccess: $("mSuccess"),
    mSuccessLabel: $("mSuccessLabel"),
    mFailed: $("mFailed"),
    mDeferred: $("mDeferred"),
    mElapsed: $("mElapsed"),
    overviewHint: $("overviewHint"),
    degradedTable: $("degradedTable"),
    degradedBody: $("degradedBody"),
    degradedEmpty: $("degradedEmpty"),
    degradedBadge: $("degradedBadge"),
    logBox: $("logBox"),
    btnSummarize: $("btnSummarize"),
    btnExportDocx: $("btnExportDocx"),
    btnWordEnhance: $("btnWordEnhance"),
    btnAudioTranscribe: $("btnAudioTranscribe"),
    btnAudioCancel: $("btnAudioCancel"),
    btnVideoTranscribe: $("btnVideoTranscribe"),
    btnVideoCancel: $("btnVideoCancel"),
    // S5：视频链接 → .md
    linkUrls: $("linkUrls"),
    linkCookie: $("linkCookie"),
    btnLinkRun: $("btnLinkRun"),
    btnLinkInspect: $("btnLinkInspect"),
    btnLinkCancel: $("btnLinkCancel"),
    linkStatus: $("linkStatus"),
    linkCap: $("linkCap"),
    // v1.1.0：知识库页（S9 后端端点已实现，此前首页按钮仅是「规划中」占位）
    btnKbIngest: $("btnKbIngest"),
    btnKbRefresh: $("btnKbRefresh"),
    btnKbRebuild: $("btnKbRebuild"),
    btnKbReset: $("btnKbReset"),
    kbMaintStatus: $("kbMaintStatus"),
    kbStatus: $("kbStatus"),
    kbStats: $("kbStats"),
    kbQuery: $("kbQuery"),
    btnKbQuery: $("btnKbQuery"),
    kbResults: $("kbResults"),
    kbDocTree: $("kbDocTree"),
    kbBlocks: $("kbBlocks"),
    kbSource: $("kbSource"),
    btnKbBrowse: $("btnKbBrowse"),
    // S12a：订阅博主/频道
    subUrl: $("subUrl"),
    subName: $("subName"),
    subCookie: $("subCookie"),
    subInterval: $("subInterval"),
    subSchedHint: $("subSchedHint"),
    subCapHint: $("subCapHint"),
    subStatus: $("subStatus"),
    subEvents: $("subEvents"),
    subList: $("subList"),
    btnSubAdd: $("btnSubAdd"),
    btnSubSyncAll: $("btnSubSyncAll"),
    btnSubCancel: $("btnSubCancel"),
    btnSubRefresh: $("btnSubRefresh"),
    toolStatus: $("toolStatus"),
    // 左侧导航与页面
    appShell: $("appShell"),
    sidebar: $("sidebar"),
    navResizer: $("navResizer"),
    pageTitle: $("pageTitle"),
    pageSub: $("pageSub"),
    headerTag: $("headerTag"),
    themeTag: $("themeTag"),
    btnHeaderMenu: $("btnHeaderMenu"),
    headerMenuPop: $("headerMenuPop"),
    pages: {
      home: $("page-home"),
      kb: $("page-kb"),
      refine: $("page-refine"),
      revise: $("page-revise"),
      settings: $("page-settings"),
      about: $("page-about")
    },
    // 设置页
    setLangZh: $("setLangZh"),
    setLangEn: $("setLangEn"),
    setThemeLight: $("setThemeLight"),
    setThemeDark: $("setThemeDark"),
    cmdOverlay: $("cmdOverlay"),
    cmdInput: $("cmdInput"),
    cmdList: $("cmdList"),
    // v1.7.3：首次启动组件向导
    setupOverlay: $("setupOverlay"),
    setupList: $("setupList"),
    setupStatus: $("setupStatus"),
    setupInstall: $("setupInstall"),
    setupSkip: $("setupSkip"),
    setupSkipX: $("setupSkipX"),
    doneSummary: $("doneSummary"),
    doneSummaryText: $("doneSummaryText"),
    btnDoneOpenMerged: $("btnDoneOpenMerged"),
    setAutoExit: $("setAutoExit"),
    setExitGrace: $("setExitGrace"),
    setRememberPaths: $("setRememberPaths"),
    setAutoInstallComponents: $("setAutoInstallComponents"),
    setDefaultOutdir: $("setDefaultOutdir"),
    setDefaultIndir: $("setDefaultIndir"),
    btnPickIndir: $("btnPickIndir"),
    btnPickOutdir: $("btnPickOutdir"),
    setOcrScale: $("setOcrScale"),
    setOcrLowConf: $("setOcrLowConf"),
    setOcrTimeout: $("setOcrTimeout"),
    setTranscribeTimeout: $("setTranscribeTimeout"),
    setVideoTimeout: $("setVideoTimeout"),
    setPageParallel: $("setPageParallel"),
    btnSaveSettings: $("btnSaveSettings"),
    btnResetSettings: $("btnResetSettings"),
    settingsStatus: $("settingsStatus"),
    // S10：相关组件列表
    componentList: $("componentList"),
    componentsCard: $("componentsCard"),
    componentManifestStatus: $("componentManifestStatus"),  // v1.6.1：清单对齐状态
    btnComponentEnv: $("btnComponentEnv"),               // v1.8.2：环境诊断
    componentEnvReport: $("componentEnvReport"),
    // S7d：精读 / 修订页 + 后端配置
    refineCap: $("refineCap"),
    refineSource: $("refineSource"),
    refineModel: $("refineModel"),
    btnPickRefine: $("btnPickRefine"),
    btnStartRefine: $("btnStartRefine"),
    btnCancelRefine: $("btnCancelRefine"),
    refineProgress: $("refineProgress"),
    refineResult: $("refineResult"),
    refineResultPath: $("refineResultPath"),
    refinePreview: $("refinePreview"),
    refineToc: $("refineToc"),
    reviseToc: $("reviseToc"),
    btnOpenRefine: $("btnOpenRefine"),
    btnSendToRevise: $("btnSendToRevise"),
    reviseCap: $("reviseCap"),
    reviseSource: $("reviseSource"),
    reviseInstruction: $("reviseInstruction"),
    btnPickRevise: $("btnPickRevise"),
    btnStartRevise: $("btnStartRevise"),
    btnCancelRevise: $("btnCancelRevise"),
    reviseProgress: $("reviseProgress"),
    reviseResult: $("reviseResult"),
    revisePreviewHtml: $("revisePreviewHtml"),
    revisePreviewMd: $("revisePreviewMd"),
    btnOpenReviseHtml: $("btnOpenReviseHtml"),
    reviseSyncCheck: $("reviseSyncCheck"),
    refineArtifactSel: $("refineArtifactSel"),
    btnReloadArtifacts: $("btnReloadArtifacts"),
    btnOpenArtifact: $("btnOpenArtifact"),
    revisePreviewMdEl: $("revisePreviewMd"),
    beKind: $("beKind"),
    beMode: $("beMode"),
    beRounds: $("beRounds"),
    beAllowSupplement: $("beAllowSupplement"),
    beEndpoint: $("beEndpoint"),
    beApiKey: $("beApiKey"),
    beModel: $("beModel"),
    btnSaveBackend: $("btnSaveBackend"),
    btnProbeBackend: $("btnProbeBackend"),
    backendStatus: $("backendStatus"),
    // 关于页 · 版本更新（v0.4.9：「最新版本」信息格已取消）
    aboutVersion: $("aboutVersion"),
    btnCheckUpdate: $("btnCheckUpdate"),
    btnUpdateNow: $("btnUpdateNow"),
    btnUpdateCancel: $("btnUpdateCancel"),
    updateStatus: $("updateStatus"),
    updateProgress: $("updateProgress"),
    updateProgressBar: $("updateProgressBar"),
    updateProgressText: $("updateProgressText"),
    // 关于页 · 运行日志
    aboutPython: $("aboutPython"),
    aboutPlatform: $("aboutPlatform"),
    aboutLog: $("aboutLog"),
    btnOpenAboutLog: $("btnOpenAboutLog"),
    aboutSettingsFile: $("aboutSettingsFile"),
    btnOpenAboutSettings: $("btnOpenAboutSettings"),
    btnExportData: $("btnExportData"),
    exportIncludeLogs: $("exportIncludeLogs"),
    exportDataStatus: $("exportDataStatus")
  };

  // 后端 app.log 路径（来自 /api/state.log_file）；启动即可用，按钮常亮
  var logFile = "";

  var running = false;
  var previewing = false;
  // v1.5.0 一键流水线：本次提取是否要「提取后自动提纯入库」
  var pipelineMode = false;
  var pollTimer = null;
  var pollFails = 0;
  var since = 0;
  var summary = null;
  var lastTotal = 0;
  var stateName = "idle";
  var lastDoneOutdir = null;

  /* 多选文件路径；空数组表示单选（输入框路径）或文件夹模式 */
  var sel = { inputs: [] };

  /* v0.4.9：已识别清单的逐项数据（name / kind / path）与勾选状态。
     preview 时若清单有勾选，则只对勾选的文件预览分流。*/
  var fileItems = [];      // [{name, kind, path}]
  var fileChecked = [];    // 与 fileItems 等长的布尔数组

  function currentInputs() {
    return sel.inputs.length ? sel.inputs.slice() : [];
  }

  /* ------------------------------ 基础工具 ------------------------------ */
  function api(path, body, timeoutMs) {
    var opt = { method: body === undefined ? "GET" : "POST", headers: {} };
    if (body !== undefined) {
      opt.headers["Content-Type"] = "application/json";
      opt.body = JSON.stringify(body);
    }
    // 只有显式传入 timeoutMs>0 的请求才加 AbortController：
    // pick-* 类要等用户操作原生对话框，绝不能 abort（第三参数传 0）。
    // 裸 fetch 无超时是可证实的机制缺陷；连接层异常时它可能永久不 settle，
    // 此处为根治隐患（非针对已复现的故障），是唯一能强制结束挂起的手段。
    var ctrl = ("AbortController" in window) ? new AbortController() : null;
    var timer = null;
    var timedOut = false;
    if (timeoutMs > 0 && ctrl) {
      opt.signal = ctrl.signal;
      timer = setTimeout(function () {
        timedOut = true;
        ctrl.abort();
      }, timeoutMs);
    }
    return fetch(path, opt).then(function (res) {
      return res.text().then(function (text) {
        var data = null;
        if (text) {
          try { data = JSON.parse(text); } catch (e) {
            throw new Error("服务返回了非 JSON 内容（HTTP " + res.status + "）");
          }
        }
        if (!res.ok) {
          throw new Error((data && data.error) || ("HTTP " + res.status));
        }
        return data || {};
      });
    }).catch(function (err) {
      // 仅把本函数自己触发的超时归一化成可读中文；其它网络错误、
      // HTTP 错误、JSON 解析错误一律原样透传给调用方的 catch。
      if (timedOut) { throw new Error("请求超时，已自动恢复，请重试"); }
      throw err;
    }).finally(function () {
      // 只清 timer；状态位复位绝不依赖这里（见 doPreview 的 finally / finish / init）。
      if (timer !== null) { clearTimeout(timer); timer = null; }
    });
  }

  // v1.7.6：原生标题栏隐藏后由页面显示标题文字，真源仍是 document.title
  // （/api/state 返回版本时会更新），这里只做单向同步，不另建状态。
  function syncShellTitle() {
    var node = document.getElementById("shellTitleText");
    if (node) node.textContent = document.title || "精核 · 文件提取";
  }

  // v1.7.6：标题栏上的菜单按钮是原生菜单的页面入口，标签由主进程下发，
  // 与 Menu.setApplicationMenu 同一份双语模板，绝不在此复制一套翻译。
  function syncShellMenu(payload) {
    var nav = document.getElementById("shellMenu");
    if (!nav) return;
    var keys = ["file", "edit", "view", "help"];
    var labels = (payload && payload.labels) || payload || [];
    var buttons = nav.querySelectorAll("[data-menu-key]");
    for (var i = 0; i < buttons.length; i += 1) {
      var idx = keys.indexOf(buttons[i].getAttribute("data-menu-key"));
      if (idx >= 0 && labels[idx]) buttons[i].textContent = labels[idx];
    }
  }

  function initShellMenu() {
    var nav = document.getElementById("shellMenu");
    if (!nav) return;
    var menu = (typeof window !== "undefined") ? window.desktopMenu : null;
    // 纯浏览器调试没有外壳桥，菜单行保持隐藏（原生菜单也不存在）。
    if (!menu || !menu.available || typeof menu.open !== "function") return;
    nav.hidden = false;
    nav.addEventListener("click", function (e) {
      var btn = e.target && e.target.closest ? e.target.closest("[data-menu-key]") : null;
      if (!btn) return;
      menu.open(btn.getAttribute("data-menu-key"));
    });
    if (typeof menu.getLabels === "function") {
      menu.getLabels().then(syncShellMenu).catch(function () {});
    }
    if (typeof menu.onLabelsChanged === "function") menu.onLabelsChanged(syncShellMenu);
  }

  // v1.7.6：组件状态读取重试。探测偶发超时/后端尚未就绪时，自动重试 3 次，
  // 间隔递增（350ms / 700ms），最后一次仍失败才把错误与「重试」按钮交给用户。
  // 只读 GET，不产生任何下载副作用；下载始终由用户点「启用」触发。
  function apiWithRetry(path, body, timeoutMs, attempts, onRetry) {
    var total = Math.max(1, attempts || 1);
    function run(left) {
      return api(path, body, timeoutMs).catch(function (err) {
        if (left <= 1) throw err;
        if (onRetry) onRetry(total - left, total, err);
        return new Promise(function (resolve, reject) {
          setTimeout(function () {
            run(left - 1).then(resolve, reject);
          }, 350 * (total - left));
        });
      });
    }
    return run(total);
  }

  function pad(n) { return n < 10 ? "0" + n : String(n); }

  function nowHMS() {
    var d = new Date();
    return pad(d.getHours()) + ":" + pad(d.getMinutes()) + ":" + pad(d.getSeconds());
  }

  function defaultOutdir() {
    if (settings.default_outdir) return settings.default_outdir;
    // 用户 2026-11-19 裁决：产物直接放系统临时目录，不再在前端拼
    // ".\out-YYYYMMDD-HHmm" 这类带随机名的相对路径子目录——相对路径会
    // 随程序工作目录漂移，老是提示「文件夹不存在」。
    // 绝对路径由后端 /api/settings 的 default_outdir_path 提供。
    if (settings.default_outdir_path) return settings.default_outdir_path;
    return "";
  }

  // ---- 桌面端便利：跨重启记住路径 ------------------------------------- //
  // 服务端的「上次输入/输出」只活在本次进程内，退出软件就没了；
  // localStorage 让桌面软件像桌面软件那样记住上次的输入与输出目录。
  var LS_INPUT = "jinghe.input";
  var LS_OUTDIR = "jinghe.outdir";

  function lsGet(key) {
    // 「记住路径」关掉后，路径类记录一律不读不写
    if ((key === LS_INPUT || key === LS_OUTDIR) && settings.remember_paths === false) return "";
    try { return window.localStorage.getItem(key) || ""; }
    catch (e) { return ""; }   // 隐私模式 / 存储被禁用：静默降级
  }

  function lsSet(key, value) {
    if ((key === LS_INPUT || key === LS_OUTDIR) && settings.remember_paths === false) return;
    try { window.localStorage.setItem(key, value || ""); }
    catch (e) { /* 存不了就算了，不影响主流程 */ }
  }

  function rememberPaths() {
    lsSet(LS_INPUT, el.inputPath.value.trim());
    lsSet(LS_OUTDIR, el.outPath.value.trim());
  }

  // ---- 左侧导航：折叠状态 + 页面切换 ------------------------------------- //
  var LS_NAV = "jinghe.nav.collapsed";
  var LS_NAV_W = "jinghe.nav.width";
  var NAV_W_MIN = 148;   // 再窄文字会被挤掉
  var NAV_W_MAX = 360;   // 再宽内容区太窄
  var NAV_W_DEFAULT = 184;
  var currentPage = "home";

  // 后端设置（来自 /api/settings）；remember_paths 决定路径要不要记
  var settings = {
    lang: "zh",
    auto_exit: true,
    exit_grace_seconds: 90,
    remember_paths: true,
    default_outdir: "",
    // 默认输入路径（留空 = 用后端下发的桌面）
    default_indir: "",
    // 后端给的默认输出目录绝对路径（%TEMP%\jinghe-out，兜底）
    default_outdir_path: "",
    // 后端下发的桌面绝对路径（默认输入/输出的占位与恢复默认用）
    default_desktop: ""
  };

  function defaultIndir() {
    if (settings.default_indir) return settings.default_indir;
    return settings.default_desktop || "";
  }

  // ---- v1.6.4：界面语言（第一步：左上角导航按钮 + 页头）--------------------
  // 只覆盖导航区与页头；页面正文仍保持中文。字典内嵌、纯前端、零网络请求，
  // 切语言只改 DOM 文本，不触碰 data-page / data-extract-tab 等功能属性。
  var I18N = window.JINGHE_I18N || { zh: {}, en: {} };
  var currentLang = "zh";

  function tr(key) {
    var dict = I18N[currentLang] || I18N.zh;
    return (dict[key] !== undefined) ? dict[key] : (I18N.zh[key] !== undefined ? I18N.zh[key] : key);
  }

  function applyLang(lang) {
    currentLang = (lang === "en") ? "en" : "zh";
    var nodes, i;
    nodes = document.querySelectorAll("[data-i18n]");
    for (i = 0; i < nodes.length; i += 1) {
      nodes[i].textContent = tr(nodes[i].getAttribute("data-i18n"));
    }
    nodes = document.querySelectorAll("[data-i18n-title]");
    for (i = 0; i < nodes.length; i += 1) {
      nodes[i].setAttribute("title", tr(nodes[i].getAttribute("data-i18n-title")));
    }
    nodes = document.querySelectorAll("[data-i18n-ph]");
    for (i = 0; i < nodes.length; i += 1) {
      nodes[i].setAttribute("placeholder", tr(nodes[i].getAttribute("data-i18n-ph")));
    }
    nodes = document.querySelectorAll("[data-i18n-aria]");
    for (i = 0; i < nodes.length; i += 1) {
      nodes[i].setAttribute("aria-label", tr(nodes[i].getAttribute("data-i18n-aria")));
    }
    // 页头跟着当前页 + 当前语言走
    if (el.pageTitle) el.pageTitle.textContent = tr("page." + currentPage + ".title");
    if (el.pageSub) el.pageSub.textContent = tr("page." + currentPage + ".sub");
    if (el.setLangZh) el.setLangZh.checked = (currentLang === "zh");
    if (el.setLangEn) el.setLangEn.checked = (currentLang === "en");
    // v1.8.6 / v1.8.7：页头两个按钮在此同步渲染——语言变化会同时改变
    // 中英（中↔EN）与深浅（浅/深↔L/D）的文字。保持函数体自包含，
    // 运行时测试只抽本函数执行，不依赖外部辅助函数。
    if (el.headerTag) el.headerTag.textContent = (currentLang === "en") ? "EN" : "中";
    if (el.themeTag) {
      el.themeTag.textContent = (currentTheme === "dark")
        ? ((currentLang === "en") ? "D" : "深")
        : ((currentLang === "en") ? "L" : "浅");
    }
    if (document.documentElement) {
      document.documentElement.setAttribute("lang", currentLang === "zh" ? "zh-CN" : "en");
    }
    // 原生菜单不属于网页 DOM，i18n 管不到：经预加载白名单通知外壳同步重建。
    // 纯浏览器调试时 desktopMenu 不存在，静默跳过（不影响源码态）。
    if (typeof window !== "undefined" && window.desktopMenu &&
        window.desktopMenu.available &&
        typeof window.desktopMenu.setLang === "function") {
      window.desktopMenu.setLang(currentLang);
    }
  }

  // v1.7.0：界面主题。只切 <html data-theme>，不动任何功能属性；
  // 纯浏览器调试时 document.documentElement 仍存在，逻辑一样生效。
  var currentTheme = "light";
  function applyTheme(theme) {
    currentTheme = (theme === "dark") ? "dark" : "light";
    if (document.documentElement) {
      document.documentElement.setAttribute("data-theme", currentTheme);
    }
    if (el.setThemeLight) el.setThemeLight.checked = (currentTheme === "light");
    if (el.setThemeDark) el.setThemeDark.checked = (currentTheme === "dark");
    // v1.7.5 / v1.7.6：原生菜单条由 Electron 绘制、标题栏由 OS 外框绘制，
    // 网页 CSS 都管不到；经 preload 白名单把主题同步给主进程，分别切
    // themeSource（菜单）与 titleBarOverlay（标题栏）。浏览器调试时静默跳过。
    if (typeof window !== "undefined" && window.desktopMenu &&
        window.desktopMenu.available &&
        typeof window.desktopMenu.setTheme === "function") {
      window.desktopMenu.setTheme(currentTheme);
    }
    // v1.8.7：主题变化同步页头深浅按钮文字（浅/深 ↔ L/D）。
    // 与 applyLang 里的渲染保持一致；函数体自包含，便于运行时测试抽取。
    if (el.themeTag) {
      el.themeTag.textContent = (currentTheme === "dark")
        ? ((currentLang === "en") ? "D" : "深")
        : ((currentLang === "en") ? "L" : "浅");
    }
  }

  // v1.7.1：用户显式选择过的界面偏好（语言 / 主题）。
  //
  // 修复的缺陷：此前点「深色」只改前端 DOM，从不落盘。切到别的页面再回设置页时，
  // loadSettingsIntoForm() 会拉回后端仍是 light 的旧值，applySettings() 把它盖回去，
  // 表现为「界面变深色了，但转一圈回来又变浅色」。
  //
  // 现在点选即落盘（persistUiPref），后端成为唯一真源；
  // 这里额外记一份本地覆盖，用于兜住「保存请求在途时切页返回」的竞态——
  // 那时 GET 可能先于 POST 返回旧值，不该把用户刚选的偏好打回原形。
  var uiPrefOverride = { lang: null, theme: null };

  function persistUiPref(field, value) {
    var payload = {};
    payload[field] = value;
    api("/api/settings", { settings: payload }, 10000).then(function (r) {
      if (!r || !r.ok) {
        showError("保存失败：" + ((r && r.error) || "未知错误"));
        return;
      }
      // 只回写这一个字段：后端返回的是完整设置，直接整体覆盖会把
      // 用户尚未保存的其他表单改动一并冲掉。
      if (r.settings && r.settings[field] !== undefined) {
        settings[field] = r.settings[field];
      }
      if (el.settingsStatus) el.settingsStatus.textContent = "已保存";
    }).catch(function (err) {
      showError("保存失败：" + (err.message || err));
    });
  }

  var PAGE_META = {
    home: { title: "① 获取 · 统一提取台", sub: "文档 / 音频 / 视频（含链接）/ 订阅四类来源同等级切换，产物统一落到产物中心" },
    kb: { title: "③ 沉淀 · 知识库", sub: "把产物入库为可检索条目 + 维护索引，全部保存在本机；订阅博主在首页统一提取台" },
    refine: { title: "② 加工 · 提纯核心", sub: "加工流程第 1 步：对 md 提取核心知识点，默认抽取式（原文原句、可逐字回溯）" },
    revise: { title: "② 加工 · 改写补充", sub: "加工流程第 2 步：术语归一 / 合并去重 / 改写补充，变更以颜色标记区分" },
    settings: { title: "系统 · 设置", sub: "提纯方式与迭代轮数、组件、路径——只保存在本机，改动即时生效" },
    // v2.0.2：关于恢复为独立页面（整页展示），入口在「帮助 → 关于精核」菜单。
    about: { title: "系统 · 关于", sub: "版本、系统信息、更新与隐私说明" }
  };

  // S14 步骤条映射函数已移除（用户 2026-11-23 裁决：删除全局步骤条）。

  function setNavCollapsed(collapsed) {
    if (!el.appShell) return;
    el.appShell.classList.toggle("nav-collapsed", !!collapsed);
    lsSet(LS_NAV, collapsed ? "1" : "");
  }

  // 侧栏宽度写在 .app 的 --sidebar-w 上：折叠态由 CSS 覆盖为 58px，
  // 展开后自动回到用户上次拖出来的宽度。拖动时临时关掉 transition 跟手。
  function applyNavWidth(px) {
    var w = Math.max(NAV_W_MIN, Math.min(NAV_W_MAX, Math.round(px)));
    if (el.appShell) el.appShell.style.setProperty("--sidebar-w", w + "px");
    return w;
  }

  function initNavResize() {
    if (!el.navResizer || !el.sidebar) return;
    var saved = parseInt(lsGet(LS_NAV_W), 10);
    if (saved >= NAV_W_MIN && saved <= NAV_W_MAX) applyNavWidth(saved);

    var dragging = false;
    var startX = 0;
    var startW = NAV_W_DEFAULT;
    var targetW = NAV_W_DEFAULT;   // 记录钳制后的目标宽度，不读动画中间帧

    el.navResizer.addEventListener("mousedown", function (e) {
      if (el.appShell.classList.contains("nav-collapsed")) return;
      dragging = true;
      startX = e.clientX;
      startW = el.sidebar.getBoundingClientRect().width;
      targetW = startW;
      el.appShell.classList.add("nav-resizing");
      document.body.style.cursor = "col-resize";
      document.body.style.userSelect = "none";
      e.preventDefault();
    });
    document.addEventListener("mousemove", function (e) {
      if (!dragging) return;
      targetW = applyNavWidth(startW + (e.clientX - startX));
    });
    document.addEventListener("mouseup", function () {
      if (!dragging) return;
      dragging = false;
      el.appShell.classList.remove("nav-resizing");
      document.body.style.cursor = "";
      document.body.style.userSelect = "";
      // 保存目标值：此时 transition 可能仍在从旧宽度动画到新宽度，
      // getBoundingClientRect() 会读到中间帧，直接用 targetW 才准确。
      lsSet(LS_NAV_W, String(targetW));
    });
    el.navResizer.addEventListener("dblclick", function () {
      targetW = applyNavWidth(NAV_W_DEFAULT);
      lsSet(LS_NAV_W, String(targetW));
    });
  }

  // v1.8.5：首页流程指引条同步当前阶段。
  // 三段映射：home→①取内容；refine/revise→②加工（流程条②指向 refine）；kb→③沉淀。
  function syncStrip(name) {
    var flowStage = (name === "kb") ? "kb"
                  : ((name === "refine" || name === "revise") ? "refine" : "home");
    var stripSteps = document.querySelectorAll(".strip-step");
    for (var f = 0; f < stripSteps.length; f += 1) {
      stripSteps[f].classList.toggle("is-current",
        stripSteps[f].getAttribute("data-goto") === flowStage);
    }
  }

  function activatePage(name) {
    if (!el.pages[name]) name = "home";
    currentPage = name;
    Object.keys(el.pages).forEach(function (key) {
      if (el.pages[key]) el.pages[key].hidden = (key !== name);
    });
    var items = document.querySelectorAll(".nav-item");
    for (var i = 0; i < items.length; i += 1) {
      var on = items[i].getAttribute("data-page") === name;
      items[i].classList.toggle("active", on);
    }
    var meta = PAGE_META[name] || PAGE_META.home;
    if (el.pageTitle) el.pageTitle.textContent = tr("page." + name + ".title");
    if (el.pageSub) el.pageSub.textContent = tr("page." + name + ".sub");
    // v1.7.1：首页流程指引条同步当前阶段。
    syncStrip(name);
    // v2.0.2：关于恢复为独立页面（整页展示）——进入时刷新系统信息/版本/日志。
    if (name === "settings") { loadSettingsIntoForm(); loadBackendForm(); loadComponents(); }
    if (name === "about") loadAbout();
    if (name === "refine" || name === "revise") refreshRefineCap();
    // v1.8.5：加工页已删，工具能力刷新只随首页加载（按钮「未启用」判定依赖它）
    // v1.6.2：音视频转写迁入首页，进入首页也刷新工具能力
    if (name === "home") loadTools();
    // v1.1.0：进入知识库页时刷新真实状态（S9 端点早已实现）
    if (name === "kb") loadKbStatus();
    // v1.6.3：思源式块视图——进入知识库页同时加载块浏览数据
    if (name === "kb") loadKbBrowse();
    // v1.6.2：订阅表单迁入首页，订阅列表在首页加载时刷新
    if (name === "home") loadSubList();
    if (name === "kb") loadSubList();
    // v1.0.8：进入精读页时刷新本次产物清单
    if (name === "refine") loadArtifacts();
  }

  // v2.2.5：可调参数的当前生效值与合法区间（由 /api/settings 下发）。
  // 前端只读它渲染区间，不硬编码——后端是唯一真源。
  var stateTuning = {};

  function applySettings(cfg) {
    // 合并而非整体替换：default_outdir_path / default_desktop 是后端下发的绝对路径，
    // 不在 settings 落盘内容里，整体替换会把它抹掉（保存设置后即失效）。
    if (cfg && typeof cfg === "object") {
      var keepPath = settings.default_outdir_path;
      var keepDesktop = settings.default_desktop;
      settings = cfg;
      if (!settings.default_outdir_path && keepPath) {
        settings.default_outdir_path = keepPath;
      }
      if (!settings.default_desktop && keepDesktop) {
        settings.default_desktop = keepDesktop;
      }
    }
    var lang = settings.lang === "en" ? "en" : "zh";
    // v1.7.1：本会话内用户显式选过的偏好优先，避免「保存请求在途 → 切页 → GET 拿回旧值」
    // 把刚选的主题/语言打回原形（这正是「点深色又变回浅色」的成因）。
    if (uiPrefOverride.lang) lang = uiPrefOverride.lang;
    applyLang(lang);
    var theme = settings.theme === "dark" ? "dark" : "light";
    if (uiPrefOverride.theme) theme = uiPrefOverride.theme;
    applyTheme(theme);
    if (el.setAutoExit) el.setAutoExit.checked = settings.auto_exit !== false;
    if (el.setExitGrace) el.setExitGrace.value = settings.exit_grace_seconds;
    if (el.setRememberPaths) el.setRememberPaths.checked = settings.remember_paths !== false;
    if (el.setAutoInstallComponents) el.setAutoInstallComponents.checked = settings.auto_install_components === true;
    if (el.setDefaultOutdir) el.setDefaultOutdir.value = settings.default_outdir || "";
    if (el.setDefaultIndir) el.setDefaultIndir.value = settings.default_indir || "";
    // v2.2.5：可调参数回填（用户值优先；没有用户值则用后端当前生效值）
    var tuningVals = settings.tuning || {};
    if (el.setOcrScale) el.setOcrScale.value = tuningVals.ocr_scale != null ? tuningVals.ocr_scale : (stateTuning.ocr_scale || "");
    if (el.setOcrLowConf) el.setOcrLowConf.value = tuningVals.ocr_low_conf != null ? tuningVals.ocr_low_conf : (stateTuning.ocr_low_conf || "");
    if (el.setOcrTimeout) el.setOcrTimeout.value = tuningVals.ocr_timeout != null ? tuningVals.ocr_timeout : (stateTuning.ocr_timeout || "");
    if (el.setTranscribeTimeout) el.setTranscribeTimeout.value = tuningVals.transcribe_timeout != null ? tuningVals.transcribe_timeout : (stateTuning.transcribe_timeout || "");
    if (el.setVideoTimeout) el.setVideoTimeout.value = tuningVals.video_timeout != null ? tuningVals.video_timeout : (stateTuning.video_timeout || "");
    if (el.setPageParallel) {
      var pp = tuningVals.page_parallel != null ? tuningVals.page_parallel : (stateTuning.page_parallel || "");
      el.setPageParallel.value = (pp === "1" || pp === "0") ? pp : "";
    }
  }

  function loadSettingsIntoForm() {
    api("/api/settings", undefined, 10000).then(function (r) {
      if (!r || !r.ok) return;
      // v2.2.5：先记下可调参数现状（值 + 区间），再回填表单
      if (r.tuning) {
        stateTuning = {};
        Object.keys(r.tuning).forEach(function (k) {
          stateTuning[k] = (r.tuning[k] && r.tuning[k].value !== undefined)
            ? r.tuning[k].value : r.tuning[k];
          // v2.2.5：合法区间由**后端下发**（前端不硬编码——后端是唯一真源）
          var desc = r.tuning[k];
          if (desc && typeof desc === "object" && desc.min !== undefined) {
            var box = el["set" + k.charAt(0).toUpperCase() + k.slice(1)];
            if (box && box.setAttribute) {
              if (desc.min !== "") box.setAttribute("min", String(desc.min));
              if (desc.max !== "") box.setAttribute("max", String(desc.max));
            }
          }
        });
      }
      applySettings(r.settings);
      // 默认输出目录（绝对路径）由后端下发，前端不再自己拼
      if (r.default_outdir_path) settings.default_outdir_path = r.default_outdir_path;
      // 桌面绝对路径：默认输入/输出的占位与恢复默认用
      if (r.default_desktop) settings.default_desktop = r.default_desktop;
      // init() 先于本回调执行，那时尚无后端路径 → 这里补齐，
      // 避免输入框/输出框留空导致「请先填写」
      if (el.outPath && !el.outPath.value.trim()) {
        var dflt = defaultOutdir();
        if (dflt) el.outPath.value = dflt;
      }
      if (el.inputPath && !el.inputPath.value.trim()) {
        var din = defaultIndir();
        if (din) el.inputPath.value = din;
      }
      // 设置页两个路径框：用户从未设置时显示桌面默认值作为占位/回填
      if (el.setDefaultIndir && !el.setDefaultIndir.value.trim() && settings.default_desktop) {
        el.setDefaultIndir.value = settings.default_desktop;
      }
      if (el.setDefaultOutdir && !el.setDefaultOutdir.value.trim() && settings.default_desktop) {
        el.setDefaultOutdir.value = settings.default_desktop;
      }
    }).catch(function () { /* 设置读不到时保持现状，不打断使用 */ });
  }

  function saveSettings(payload, okText) {
    el.settingsStatus.textContent = "保存中…";
    api("/api/settings", { settings: payload }, 10000).then(function (r) {
      if (!r || !r.ok) {
        el.settingsStatus.textContent = "保存失败：" + ((r && r.error) || "未知错误");
        return;
      }
      applySettings(r.settings);
      el.settingsStatus.textContent = okText || "已保存";
      if (settings.default_outdir) el.outPath.value = settings.default_outdir;
      if (settings.default_indir) el.inputPath.value = settings.default_indir;
    }).catch(function (err) {
      el.settingsStatus.textContent = "保存失败：" + (err.message || err);
    });
  }

  // v2.2.5：收集可调参数——**空值或非法值不传该键**（后端会保留原值；
  // 传 null 会被 normalize 当作非法 → 回退默认，反而覆盖了用户设置）。
  function _collectTuning() {
    var out = {};
    var pairs = [
      ["ocr_scale", el.setOcrScale], ["ocr_low_conf", el.setOcrLowConf],
      ["ocr_timeout", el.setOcrTimeout],
      ["transcribe_timeout", el.setTranscribeTimeout],
      ["video_timeout", el.setVideoTimeout]
    ];
    pairs.forEach(function (p) {
      if (!p[1]) return;
      var raw = String(p[1].value || "").trim();
      if (!raw) return;                       // 空 = 不设置
      var num = parseFloat(raw);
      if (isNaN(num)) return;                // 非法 = 不设置
      out[p[0]] = num;
    });
    if (el.setPageParallel) out.page_parallel = el.setPageParallel.value;
    return out;
  }

  function readSettingsForm() {
    return {
      lang: (el.setLangEn && el.setLangEn.checked) ? "en" : "zh",
      theme: (el.setThemeDark && el.setThemeDark.checked) ? "dark" : "light",
      auto_exit: el.setAutoExit.checked,
      exit_grace_seconds: parseInt(el.setExitGrace.value, 10) || 90,
      remember_paths: el.setRememberPaths.checked,
      auto_install_components: !!(el.setAutoInstallComponents && el.setAutoInstallComponents.checked),
      default_outdir: el.setDefaultOutdir.value.trim(),
      default_indir: el.setDefaultIndir.value.trim(),
      // v2.2.5：可调参数（空值 = 用默认；越界由后端收敛）
      tuning: _collectTuning()
    };
  }

  // 设置页：为默认输入/输出框选择文件夹（后端原生对话框，pick-* 不设超时）
  function pickDefaultFolder(inputEl) {
    if (!inputEl) return;
    api("/api/pick-folder", { path: inputEl.value.trim() }, 0).then(function (r) {
      if (r && r.ok === false && r.error) { showToast(r.error, true); return; }
      var p = (r && r.path) || "";
      if (p) inputEl.value = p;
    }).catch(function (err) {
      showToast("选择文件夹失败：" + (err.message || err), true);
    });
  }

  function loadAbout() {
    api("/api/state", undefined, 10000).then(function (st) {
      if (!st) return;
      var ver = st.version || "—";
      if (el.aboutVersion) el.aboutVersion.textContent = ver;
      if (el.aboutPython) el.aboutPython.textContent = st.python || "—";
      if (el.aboutPlatform) el.aboutPlatform.textContent = st.platform || "—";
      if (el.aboutLog) el.aboutLog.textContent = st.log_file || "—";
      // v1.0.1：设置文件路径从设置页迁来，与日志行并排显示
      api("/api/settings", undefined, 10000).then(function (sr) {
        if (el.aboutSettingsFile && sr && sr.settings_file) {
          el.aboutSettingsFile.textContent = sr.settings_file;
        }
      }).catch(function () {});
      // v1.8.6：页头徽章已改为中英切换按钮，版本号不再写这里；
      // 当前版本仍由本函数渲染到 aboutVersion（见上）。
    }).catch(function () { /* 读不到就保持占位符 */ });
  }

  /* v0.4.8：关于页「版本更新」改两步走
       ① 检查更新 → 只查版本，如实回显「当前版本 / 最新版本 / 是否有新版本」；
       ② 立即更新 → 后台下载安装包并替换运行中的程序，进度条实时显示百分比，
          替换完成后程序自动重启。
     离线、发布里没有安装包、下载失败都如实回显，绝不谎报"已是最新"。*/
  var updatePollTimer = null;
  var updateSince = 0;
  var updateRunning = false;  // v0.4.9：更新任务门闩，更新期间禁止再次点「检查更新」

  function setUpdateStatus(text, cls) {
    if (!el.updateStatus) return;
    var s = text || "";
    el.updateStatus.textContent = s;
    el.updateStatus.hidden = !s;
    el.updateStatus.className = "update-status" + (cls && s ? " " + cls : "");
  }

  function setUpdateProgress(percent, text) {
    if (!el.updateProgress) return;
    var p = Math.max(0, Math.min(100, Math.round(percent || 0)));
    el.updateProgress.hidden = false;
    if (el.updateProgressBar) el.updateProgressBar.style.width = p + "%";
    if (el.updateProgressText) el.updateProgressText.textContent = text || (p + "%");
  }

  function hideUpdateProgress() {
    if (el.updateProgress) el.updateProgress.hidden = true;
    if (el.updateProgressBar) el.updateProgressBar.style.width = "0";
  }

  /* ==================================================================== *
   * v1.2.0：Electron 外壳自更新（方案 A）——经 preload 白名单走 IPC。
   * 纯浏览器（源码调试）下 window.desktopUpdater 不存在，自动回落到下方
   * 原有的 /api/update/* HTTP 通道；两条通道互斥，同一时刻只走一条。
   * ==================================================================== */
  function hasShellUpdater() {
    return !!(window.desktopUpdater && window.desktopUpdater.available);
  }

  // Electron 外壳：检查更新 → 有新版本直接下载 → 下载完安装重启。
  function shellCheckUpdate() {
    var u = window.desktopUpdater;
    if (!el.btnCheckUpdate) return;
    if (updateRunning) { showToast("正在更新中，请稍候", false); return; }
    var old = el.btnCheckUpdate.textContent;
    el.btnCheckUpdate.disabled = true;
    el.btnCheckUpdate.textContent = "检查中…";
    setUpdateStatus("", "");
    hideUpdateProgress();
    u.check().then(function (r) {
      if (!r) throw new Error("无响应");
      if (r.dev) {
        showToast("开发模式不检查更新", false);
        return;
      }
      if (!r.ok) {
        var why = r.error || "检查更新失败";
        setUpdateStatus(why, "is-err");
        showToast(why, true);
        return;
      }
      var latest = r.latest || "—";
      if (r.up_to_date !== false) {
        setUpdateStatus("", "");
        if (el.btnUpdateNow) el.btnUpdateNow.hidden = true;
        showToast("当前是最新版本", false);
        return;
      }
      // 有新版本：显示「立即更新」并直接进入下载流程。
      if (el.btnUpdateNow) {
        el.btnUpdateNow.hidden = false;
        el.btnUpdateNow.textContent = "立即更新到 " + latest;
      }
      setUpdateStatus("发现新版本 " + latest + "，正在更新…", "is-new");
      shellStartUpdate();
    }).catch(function (err) {
      var msg = "检查更新失败：" + (err.message || String(err));
      setUpdateStatus(msg, "is-err");
      showToast(msg, true);
    }).finally(function () {
      el.btnCheckUpdate.disabled = false;
      el.btnCheckUpdate.textContent = old;
    });
  }

  var shellUnsub = null;  // 退订函数，避免重复订阅造成进度回显多次触发

  function shellStartUpdate() {
    var u = window.desktopUpdater;
    if (!el.btnUpdateNow || updateRunning) return;
    updateRunning = true;
    el.btnUpdateNow.disabled = true;
    el.btnUpdateNow.textContent = "更新中…";
    if (el.btnUpdateCancel) el.btnUpdateCancel.hidden = false;
    setUpdateStatus("正在下载更新包…", "is-new");
    setUpdateProgress(0, "0%");

    if (shellUnsub) { shellUnsub(); shellUnsub = null; }
    shellUnsub = u.onProgress(function (p) {
      if (p && typeof p.percent === "number") setUpdateProgress(p.percent, Math.round(p.percent) + "%");
    });
    // 下载完成事件：安装器接管前给一次明确回显。
    var unsubStatus = u.onStatus(function (s) {
      if (s && s.state === "downloaded") setUpdateStatus("更新包已下载，正在安装…", "is-new");
      if (s && s.state === "error") {
        updateRunning = false;
        if (shellUnsub) { shellUnsub(); shellUnsub = null; }
        if (unsubStatus) unsubStatus();
        hideUpdateProgress();
        setUpdateStatus("更新失败：" + (s.error || "未知错误"), "is-err");
        if (el.btnUpdateCancel) el.btnUpdateCancel.hidden = true;
      }
    });

    u.download().then(function (r) {
      if (!r || !r.ok) throw new Error((r && r.error) || "下载失败");
      setUpdateProgress(100, "100%");
      setUpdateStatus("正在安装，程序即将重启…", "is-new");
      return u.install();
    }).then(function (r) {
      if (!r || !r.ok) throw new Error((r && r.error) || "安装失败");
      setUpdateStatus("更新完成，程序即将重启…", "is-ok");
    }).catch(function (err) {
      updateRunning = false;
      if (shellUnsub) { shellUnsub(); shellUnsub = null; }
      if (unsubStatus) unsubStatus();
      hideUpdateProgress();
      setUpdateStatus("更新失败：" + (err.message || String(err)), "is-err");
      if (el.btnUpdateCancel) el.btnUpdateCancel.hidden = true;
    });
  }

  function shellCancelUpdate() {
    var u = window.desktopUpdater;
    u.cancel().then(function () {
      updateRunning = false;
      if (shellUnsub) { shellUnsub(); shellUnsub = null; }
      hideUpdateProgress();
      setUpdateStatus("已取消更新安装", "is-new");
      if (el.btnUpdateCancel) el.btnUpdateCancel.hidden = true;
    }).catch(function (err) {
      setUpdateStatus("取消失败：" + (err.message || String(err)), "is-err");
    });
  }

  /* v0.4.9：点击检查更新 →
       · 已是最新版本 → 弹「当前是最新版本」轻提示，3 秒自动消失；
       · 有新版本 → 直接进入更新流程（无需再点「立即更新」）；
       · 离线 / 报错 → 如实回显，绝不谎报「已是最新」。
     关键修复：/api/update/check 是 GET 端点，body 必须传 undefined，
     否则 api() 会把它当 POST 发出，命中「未知接口」404。*/
  function checkUpdate() {
    if (!el.btnCheckUpdate) return;
    // 外壳环境优先走 IPC 白名单通道（方案 A）；浏览器调试回落 HTTP。
    if (hasShellUpdater()) { shellCheckUpdate(); return; }
    // 更新进行中再次点击：只做一次轻提示，绝不重复启动更新任务。
    if (updateRunning) {
      showToast("正在更新中，请稍候", false);
      return;
    }
    var old = el.btnCheckUpdate.textContent;
    el.btnCheckUpdate.disabled = true;
    el.btnCheckUpdate.textContent = "检查中…";
    setUpdateStatus("", "");
    hideUpdateProgress();  // 清掉上一次更新残留的进度条
    api("/api/update/check", undefined, 20000).then(function (r) {
      if (!r) throw new Error("无响应");
      if (r.offline) {
        var offMsg = "无法连接版本服务，请检查网络后重试";
        setUpdateStatus(offMsg, "is-err");
        showToast(offMsg, true);
        return;
      }
      if (r.error && !r.latest) {
        var why = r.error || "检查更新失败";
        setUpdateStatus(why, "is-err");
        showToast(why, true);
        return;
      }
      var latest = r.latest_version || r.latest || "—";
      if (r.up_to_date === true) {
        setUpdateStatus("", "");
        if (el.btnUpdateNow) el.btnUpdateNow.hidden = true;
        showToast("当前是最新版本", false);
        return;
      }
      if (r.up_to_date === false) {
        if (!r.has_asset) {
          var noAsset = "发现新版本 " + latest + "，但发布里没有安装包，请到发布页手动下载";
          setUpdateStatus(noAsset, "is-err");
          if (el.btnUpdateNow) el.btnUpdateNow.hidden = true;
          return;
        }
        // 有新版本：直接进入更新流程，不再要求用户二次点击「立即更新」。
        if (el.btnUpdateNow) {
          el.btnUpdateNow.hidden = false;
          el.btnUpdateNow.textContent = "立即更新到 " + latest;
          el.btnUpdateNow.title = r.can_install ? "" : (r.install_reason || "");
        }
        setUpdateStatus("发现新版本 " + latest + "，正在更新…", "is-new");
        startUpdate();
        return;
      }
      var unknown = r.error || "无法比较版本，请稍后重试";
      setUpdateStatus(unknown, "is-err");
      showToast(unknown, true);
    }).catch(function (err) {
      var msg = "检查更新失败：" + (err.message || String(err));
      setUpdateStatus(msg, "is-err");
      showToast(msg, true);
    }).finally(function () {
      el.btnCheckUpdate.disabled = false;
      el.btnCheckUpdate.textContent = old;
    });
  }

  /* 启动更新：后端跑后台任务（查版本 → 下载 → 替换 → 重启），
     前端只轮询进度，绝不长时间阻塞在一次请求上。*/
  function startUpdate() {
    if (!el.btnUpdateNow) return;
    if (hasShellUpdater()) { shellStartUpdate(); return; }
    if (updateRunning) return;
    updateRunning = true;
    el.btnUpdateNow.disabled = true;
    el.btnUpdateNow.textContent = "更新中…";
    if (el.btnUpdateCancel) el.btnUpdateCancel.hidden = false;
    setUpdateStatus("正在更新…", "is-new");
    setUpdateProgress(0, "0%");
    updateSince = 0;
    api("/api/update/start", {}, 20000).then(function (r) {
      if (!r || !r.ok) throw new Error((r && r.error) || "无法启动更新");
      pollUpdateStatus();
    }).catch(function (err) {
      updateRunning = false;
      setUpdateStatus("更新失败：" + (err.message || String(err)), "is-err");
      el.btnUpdateNow.disabled = false;
      el.btnUpdateNow.textContent = "立即更新";
      if (el.btnUpdateCancel) el.btnUpdateCancel.hidden = true;
    });
  }

  function pollUpdateStatus() {
    if (updatePollTimer) { window.clearTimeout(updatePollTimer); updatePollTimer = null; }
    api("/api/update/status?since=" + updateSince, undefined, 8000).then(function (s) {
      if (!s) return;
      if (s.next) updateSince = s.next;
      var evs = s.events || [];
      if (evs.length && s.message) {
        if (s.percent) setUpdateProgress(s.percent, s.percent + "%");
        setUpdateStatus(s.message, "is-new");
      }
      if (s.state === "done" || s.state === "failed" ||
          s.state === "cancelled" || s.state === "restarting") {
        finishUpdate(s);
        return;
      }
      updatePollTimer = window.setTimeout(pollUpdateStatus, 700);
    }).catch(function () {
      // 轮询失败不打断更新本身，退避后重试
      updatePollTimer = window.setTimeout(pollUpdateStatus, 1500);
    });
  }

  function finishUpdate(s) {
    updateRunning = false;
    if (updatePollTimer) { window.clearTimeout(updatePollTimer); updatePollTimer = null; }
    if (el.btnUpdateCancel) el.btnUpdateCancel.hidden = true;
    if (el.btnUpdateNow) { el.btnUpdateNow.hidden = true; }
    if (s.state === "restarting") {
      setUpdateProgress(100, "100%");
      setUpdateStatus("更新完成，程序即将重启…", "is-ok");
      return;
    }
    if (s.state === "done") {
      setUpdateProgress(100, "100%");
      setUpdateStatus(s.message || "更新完成", "is-ok");
      return;
    }
    if (s.state === "cancelled") {
      hideUpdateProgress();
      setUpdateStatus("更新已取消", "is-err");
      return;
    }
    hideUpdateProgress();
    setUpdateStatus(s.error || "更新失败", "is-err");
  }

  function cancelUpdate() {
    if (hasShellUpdater()) { shellCancelUpdate(); return; }
    api("/api/update/cancel", {}, 5000).then(function (r) {
      if (!r || !r.ok) setUpdateStatus((r && r.error) || "取消失败", "is-err");
      else setUpdateStatus("已请求取消更新", "is-new");
    }).catch(function (err) {
      setUpdateStatus("取消失败：" + (err.message || err), "is-err");
    });
  }

  function showBar(kind, message) {
    el.errorBar.className = "bar " + (kind === "notice" ? "bar-notice" : "bar-error");
    el.errorBar.textContent = message;
    el.errorBar.hidden = false;
  }

  function showError(message) { showBar("error", message); }
  function showNotice(message) { showBar("notice", message); }

  // v1.7.0：提取结果前置——把成功摘要放到「开始提取」按钮正下方，
  // 用户不用滚到页面末尾的结果 tab 就能看到本次产出。
  var doneSummaryTimer = null;
  function showDoneSummary(s) {
    if (!el.doneSummary || !s) return;
    if (doneSummaryTimer) { window.clearTimeout(doneSummaryTimer); doneSummaryTimer = null; }
    var ok = s.success != null ? s.success : (s.produced || 0);
    var failed = s.failed || 0;
    var elapsed = s.elapsed != null ? Number(s.elapsed).toFixed(1) : "—";
    var msg = tr("本次完成") + " " + ok + " " + tr("项") +
      " · " + tr("未成功") + " " + failed +
      " · " + tr("耗时") + " " + elapsed + "s";
    if (el.doneSummaryText) el.doneSummaryText.textContent = msg;
    if (el.btnDoneOpenMerged) el.btnDoneOpenMerged.hidden = !(s.outdir || lastDoneOutdir);
    el.doneSummary.hidden = false;
    doneSummaryTimer = window.setTimeout(function () {
      if (el.doneSummary) el.doneSummary.hidden = true;
    }, 20000);
  }

  /* v0.4.9：轻量提示 toast——无新版本时「当前是最新版本」，3 秒自动消失。
     用 setTimeout 而非 CSS 动画计时，确保「显示→淡出→隐藏」三段可控、可重复触发。*/
  var toastTimer = null;
  var toastFadeTimer = null;
  function showToast(message, isError) {
    if (!el.toast) return;
    if (toastTimer) { window.clearTimeout(toastTimer); toastTimer = null; }
    if (toastFadeTimer) { window.clearTimeout(toastFadeTimer); toastFadeTimer = null; }
    el.toast.textContent = message || "";
    el.toast.className = "toast" + (isError ? " is-err" : "");
    el.toast.hidden = false;
    toastTimer = window.setTimeout(function () {
      el.toast.classList.add("is-fade");
      toastFadeTimer = window.setTimeout(function () {
        el.toast.hidden = true;
        el.toast.classList.remove("is-fade");
      }, 260);
    }, 3000);
  }
  function clearBar() { el.errorBar.hidden = true; el.errorBar.textContent = ""; }

  function openLogFile() {
    if (!logFile) { showError("日志路径尚未就绪，请稍候重试。"); return; }
    api("/api/open", { path: logFile }, 10000)
      .then(function (r) {
        if (!r || !r.ok) showError("打开日志失败：" + ((r && r.error) || "未知"));
      })
      .catch(function (err) { showError("打开日志失败：" + (err.message || err)); });
  }

  /* v1.1.9：导出本机数据备份（设置 + 知识库 + 可选日志）为 .zip。
     另存为对话框要等用户操作，第三参数传 0：绝不能 abort。 */
  function exportData() {
    if (!el.btnExportData) return;
    var includeLogs = !!(el.exportIncludeLogs && el.exportIncludeLogs.checked);
    var btn = el.btnExportData;
    var old = btn.textContent;
    btn.disabled = true;
    btn.textContent = "导出中…";
    if (el.exportDataStatus) el.exportDataStatus.textContent = "正在打开另存为对话框…";
    api("/api/export-data", { path: "", include_logs: includeLogs }, 0)
      .then(function (r) {
        if (!r || !r.ok) {
          if (r && r.cancelled) {
            if (el.exportDataStatus) el.exportDataStatus.textContent = "已取消导出";
          } else {
            var msg = (r && r.error) || "未知错误";
            if (el.exportDataStatus) el.exportDataStatus.textContent = "导出失败：" + msg;
            showError("导出数据失败：" + msg);
          }
          return;
        }
        var size = Math.max(1, Math.round((r.bytes || 0) / 1024));
        var txt = "已导出 " + (r.entries || 0) + " 项（约 " + size + " KB）→ " + r.path;
        if (el.exportDataStatus) el.exportDataStatus.textContent = txt;
        showNotice("数据备份完成，已保存到你选择的位置。");
      })
      .catch(function (err) {
        if (el.exportDataStatus) el.exportDataStatus.textContent = "导出失败：" + (err.message || err);
        showError("导出数据失败：" + (err.message || err));
      })
      .finally(function () {
        btn.disabled = false;
        btn.textContent = old;
      });
  }

  function setState(name) {
    stateName = name;
    var map = { idle: "就绪", running: "运行中", cancelled: "已取消", failed: "失败" };
    // v1.0.2：状态栏信息已取消，状态机逻辑保留但不再写 DOM
  }

  function setProgress(ratio) {
    var pct = Math.max(0, Math.min(1, ratio || 0)) * 100;
    el.progressBar.style.width = pct.toFixed(1) + "%";
  }

  function updateControls() {
    var lock = running || previewing;
    var ids = ["inputPath", "outPath", "btnPickFiles", "btnBrowseOut",
      "btnRun", "btnPreview", "btnPreviewInline"];
    ids.forEach(function (id) { $(id).disabled = lock; });
    el.btnCancel.disabled = !running;
  }

  /* ------------------------------ 分流展示 ------------------------------ */
  var KIND_CLASS = {
    "文本类": "text",
    "富文档": "rich",
    "阶段3预留": "deferred",
    "需预处理": "legacy",
    "不支持": "unsupported"
  };

  // v1.7.0（借鉴 MDFlux 逐文件诊断）：分流类别 → 处理预期徽标。
  // 预览阶段即可让用户看出每个文件「将会怎样被处理」，不用等真正提取。
  // label / note 存中文原文，展示时经 tr() 翻译，跟随界面语言。
  var KIND_DIAG = {
    "文本类":   { label: "可直接提取", cls: "diag-ok",      note: "内置零依赖解析，直接产出 Markdown" },
    "富文档":   { label: "增强解析",   cls: "diag-info",    note: "按文档结构还原标题 / 表格 / 图片" },
    "阶段3预留": { label: "音视频·待工具", cls: "diag-defer", note: "需本机 whisper / ffmpeg，缺失时诚实降级、不伪转写" },
    "需预处理":  { label: "需预处理",   cls: "diag-warn",    note: "大文件或非 UTF-8 编码，建议先拆分后再提取" },
    "不支持":   { label: "不支持",     cls: "diag-stop",    note: "当前版本不识别该格式，会被跳过" }
  };

  var FILE_LIST_MAX = 500;

  /* v0.3.8：已识别清单已从输入卡片移到右列独立卡片，常显不隐藏；
     空态时显示提示文字并隐藏列表与「收起」按钮，避免右列留一大块空白。*/
  function clearFileList() {
    el.fileList.textContent = "";
    el.fileList.hidden = true;
    fileItems = [];
    fileChecked = [];
    if (el.fileListTitle) el.fileListTitle.textContent = "已识别 0 个文件";
    if (el.btnToggleFiles) el.btnToggleFiles.hidden = true;
    if (el.fileCheckAllWrap) el.fileCheckAllWrap.hidden = true;
    if (el.fileCheckAll) el.fileCheckAll.checked = true;
    if (el.fileListEmpty) el.fileListEmpty.hidden = false;
  }

  /* 全选/取消全选：同时刷新每行的复选框、行高亮与内部勾选数组。*/
  function setAllChecked(checked) {
    fileChecked = fileItems.map(function () { return !!checked; });
    var boxes = el.fileList.querySelectorAll('input[type="checkbox"][data-file-idx]');
    for (var i = 0; i < boxes.length; i += 1) {
      var idx = Number(boxes[i].getAttribute("data-file-idx"));
      boxes[i].checked = !!checked;
      var row = boxes[i].closest ? boxes[i].closest(".file-item") : boxes[i].parentNode;
      if (row) row.classList.toggle("is-selected", !!checked);
      if (Number.isNaN(idx)) continue;
      fileChecked[idx] = !!checked;
    }
  }

  function renderFileList(data) {
    var items = Array.isArray(data.items) ? data.items : [];
    if (!items.length) { clearFileList(); return; }

    // 保存逐项数据与勾选状态（默认全选）
    fileItems = items.map(function (it) {
      return {name: it.name || "", kind: it.kind || "未知", path: it.path || ""};
    });
    fileChecked = fileItems.map(function () { return true; });

    el.fileList.textContent = "";
    var shown = items.length > FILE_LIST_MAX ? items.slice(0, FILE_LIST_MAX) : items;

    shown.forEach(function (item, i) {
      var li = document.createElement("li");
      li.className = "file-item is-selected";

      var check = document.createElement("input");
      check.type = "checkbox";
      check.setAttribute("data-file-idx", String(i));
      check.checked = true;
      check.title = "勾选后点「预览分流」只预览选中的文件";
      check.addEventListener("change", function () {
        var idx = Number(check.getAttribute("data-file-idx"));
        if (!Number.isNaN(idx) && idx < fileChecked.length) fileChecked[idx] = check.checked;
        li.classList.toggle("is-selected", check.checked);
        syncCheckAll();
      });
      li.appendChild(check);

      var kind = item.kind || "未知";
      var chip = document.createElement("span");
      chip.className = "file-kind kind-" + (KIND_CLASS[kind] || "other");
      chip.textContent = kind;
      li.appendChild(chip);

      // v1.7.0：逐文件诊断徽标——预览阶段就标出处理预期，点开看原因。
      var diag = KIND_DIAG[kind];
      if (diag) {
        var badge = document.createElement("button");
        badge.type = "button";
        badge.className = "file-diag " + diag.cls;
        badge.textContent = item.hint ? (tr(diag.label) + " · " + tr("注意")) : tr(diag.label);
        badge.title = tr(diag.note) + (item.hint ? "；" + item.hint : "");
        badge.setAttribute("aria-label", tr("诊断") + "：" + kind + "，" + tr(diag.note));
        badge.addEventListener("click", function (ev) {
          ev.preventDefault();
          ev.stopPropagation();
          showNotice("「" + (item.name || "—") + "」· " + kind + "：" +
            tr(diag.note) + (item.hint ? "；" + item.hint : ""));
        });
        li.appendChild(badge);
      }

      var name = document.createElement("span");
      name.className = "file-name";
      name.textContent = item.name || "—";
      name.title = it_path_title(item);
      li.appendChild(name);

      // v1.3.10：超大非 UTF-8 文本的「建议先拆分」提示（SPEC §6.4 限制 B）
      if (item.hint) {
        var hint = document.createElement("span");
        hint.className = "file-hint";
        hint.textContent = "建议先拆分：" + item.hint;
        hint.title = item.hint;
        li.appendChild(hint);
      }

      el.fileList.appendChild(li);
    });

    if (items.length > shown.length) {
      var more = document.createElement("li");
      more.className = "file-more";
      more.textContent = "…还有 " + (items.length - shown.length) + " 个文件未列出（未列出的按全选处理）";
      el.fileList.appendChild(more);
    }

    var counted = Number(data.total || 0);
    if (!counted) counted = items.length;
    el.fileListTitle.textContent = "已识别 " + counted + " 个文件";

    el.fileList.hidden = false;
    if (el.fileListEmpty) el.fileListEmpty.hidden = true;
    if (el.btnToggleFiles) {
      el.btnToggleFiles.hidden = false;
      el.btnToggleFiles.textContent = "收起";
    }
    if (el.fileCheckAllWrap) el.fileCheckAllWrap.hidden = false;
    if (el.fileCheckAll) el.fileCheckAll.checked = true;
  }

  function it_path_title(item) {
    return item.path ? (item.name + "\n" + item.path) : (item.name || "");
  }

  function syncCheckAll() {
    if (!el.fileCheckAll) return;
    var anyFalse = fileChecked.some(function (v) { return !v; });
    var anyTrue = fileChecked.some(function (v) { return !!v; });
    el.fileCheckAll.checked = !anyFalse;
    el.fileCheckAll.indeterminate = anyTrue && anyFalse;
  }

  /* 取勾选文件的真实路径作为预览输入；无 path 时回退用 name。
     全不选返回空数组，由调用方给出「请先勾选」提示，避免误判成预览全部。*/
  function checkedFilePaths() {
    var out = [];
    for (var i = 0; i < fileItems.length; i += 1) {
      if (fileChecked[i]) out.push(fileItems[i].path || fileItems[i].name);
    }
    return out;
  }

  /* ------------------------------ 预览 ------------------------------ */
  /* forcedInputs：v0.4.9 清单勾选后传入的选中文件路径；为空则走原有全量输入。*/
  function doPreview(forcedInputs) {
    var input = el.inputPath.value.trim();
    var explicit = Array.isArray(forcedInputs) ? forcedInputs.slice() : [];
    if (!input && !explicit.length) { showError("请先填写输入路径"); return; }
    if (running || previewing) { showNotice("正在处理，请稍候…"); return; }
    rememberPaths();
    clearBar();
    previewing = true;
    updateControls();
    var oldInline = el.btnPreviewInline.textContent;
    var oldMain = el.btnPreview.textContent;
    el.btnPreviewInline.textContent = "预览中…";
    el.btnPreview.textContent = "预览中…";

    var chosen = explicit.length ? explicit : currentInputs();
    var body = chosen.length ? { inputs: chosen } : { input: input };
    // v0.4.9 交互打磨：勾选预览是「只读盘点」，只用选中文件算一次分类统计，
    // 绝不能拿子集去重建「已识别清单」——那会让未勾选的文件凭空消失、勾选态归零。
    var isSubsetPreview = explicit.length > 0;
    // 40000 = 后端 _dry_run 的 DRY_RUN_TIMEOUT(30s) + 10s 余量，
    // 避免前端误杀合法的长盘点。
    api("/api/dry-run", body, 40000).then(function (r) {
      if (!r.ok) throw new Error(r.error || "预览分流失败");
      if (!isSubsetPreview) renderFileList(r);
      // U1：常驻可见的完成反馈，每次重写且带本地时间戳，
      // 即便数字与上次完全相同，用户也能看出「这次点下去了、程序回应了」。
      var b = r.buckets || {};
      var total = Number(r.total || 0);
      var stamp = nowHMS();
      var lead = isSubsetPreview
        ? "已按勾选的 " + chosen.length + " 个文件预览 · 命中 " + total + " 个 · "
        : "预览完成 · 共 " + total + " 个文件 · ";
      if (total > 0) {
        el.inputMeta.textContent = lead +
          "文本类 " + Number(b["文本类"] || 0) + " / 富文档 " + Number(b["富文档"] || 0) +
          " / 阶段3预留 " + Number(b["阶段3预留"] || 0) + " / 需预处理 " +
          Number(b["需预处理"] || 0) + " / 不支持 " + Number(b["不支持"] || 0) +
          " · " + stamp;
      } else {
        el.inputMeta.textContent = isSubsetPreview
          ? "勾选的 " + chosen.length + " 个文件未发现可识别内容 · " + stamp
          : "预览完成 · 未发现可识别文件 · " + stamp;
      }
      el.inputMeta.classList.add("filled");
    }).catch(function (err) {
      // U1：失败同样给带时间的明确文案，不只写「预览失败」。
      el.inputMeta.textContent = "预览失败 · " + (err.message || String(err)) + " · " + nowHMS();
      el.inputMeta.classList.remove("filled");
      clearFileList();
      showError(err.message || String(err));
    }).finally(function () {
      // 成功、失败、catch 自身抛错、api reject/abort 四条路径都会走到这里。
      // 绝不能写成 .then(cleanup)：catch 抛错时会跳过它，导致 previewing 永久 true。
      previewing = false;
      el.btnPreviewInline.textContent = oldInline;
      el.btnPreview.textContent = oldMain;
      updateControls();
    });
  }

  /* ------------------------------ 输出目录打开 ------------------------------ */
  // 首页输出区「打开」：只在系统文件管理器中浏览当前输出**文件夹**，
  // 不再弹「选择文件夹」对话框、也不接受文件（后端只收目录）。
  // 想改输出目录可直接编辑输入框。
  function browseOutput() {
    // 反馈统一走顶部 toast：errorBar 位于页面底部（约 1000px 以下），
    // 用户在输出卡片点按钮时看不见它，会误以为「点了没反应」。
    if (running || previewing) {
      showToast("任务进行中，完成后再打开输出文件夹", true);
      return;
    }
    var target = (el.outPath.value || "").trim();
    if (!target) {
      showToast("请先设置输出目录（在上方输入框填写，或先完成一次提取）", true);
      return;
    }
    api("/api/open-folder", { path: target }, 10000).then(function (r) {
      if (!r || !r.ok) {
        showToast("打开文件夹失败：" + ((r && r.error) || "未知"), true);
        return;
      }
      showToast("已打开输出文件夹", false);
    }).catch(function (err) {
      showToast("打开文件夹失败：" + (err.message || err), true);
    });
  }

  /* ------------------------------ 拖拽输入（v0.4.9） ------------------------------ */
  /* 普通 Edge 页面拿不到拖入文件的本地绝对路径，只能把文件内容上传到本机后端，
     由 /api/drop-files 落到暂存目录后返回真实路径，再走既有 dry-run 识别。 */
  function uploadDropped(fileList) {
    var files = [];
    for (var i = 0; i < fileList.length; i += 1) files.push(fileList[i]);
    if (!files.length) return;
    if (running || previewing) { showNotice("正在处理，请稍候…"); return; }
    var zone = el.dropZone;
    if (zone) zone.classList.add("is-busy");
    var oldMeta = el.inputMeta.textContent;
    el.inputMeta.textContent = "正在接收 " + files.length + " 个拖入文件…";
    el.inputMeta.classList.remove("filled");

    var paths = [];
    var errors = [];
    var chain = Promise.resolve();
    files.forEach(function (file) {
      chain = chain.then(function () {
        return fetch("/api/drop-files?name=" + encodeURIComponent(file.name || "dropped.bin"), {
          method: "POST",
          headers: {"Content-Type": "application/octet-stream"},
          body: file
        }).then(function (res) {
          return res.text().then(function (text) {
            var data = null;
            try { data = JSON.parse(text); } catch (e) { data = null; }
            if (!res.ok || !data || !data.ok) {
              throw new Error((data && data.error) || ("HTTP " + res.status));
            }
            paths.push(data.path);
          });
        }).catch(function (err) {
          errors.push((file.name || "文件") + "：" + (err.message || err));
        });
      });
    });

    chain.then(function () {
      if (zone) zone.classList.remove("is-busy");
      if (!paths.length) {
        el.inputMeta.textContent = "拖入失败 · " + errors.join("；");
        showError(errors.join("；") || "拖入失败");
        return;
      }
      sel.inputs = paths;
      el.inputPath.value = paths[0];
      el.inputPath.title = paths.join("\n");
      el.inputMeta.textContent = "已接收 " + paths.length + " 个拖入文件" +
        (errors.length ? "（" + errors.length + " 个失败：" + errors.join("；") + "）" : "");
      el.inputMeta.classList.add("filled");
      // 接收完成后直接识别分流，与「打开」按钮保持一致的体验。
      doPreview();
    });
  }

  function setupDropZone() {
    var zone = el.dropZone;
    if (!zone) return;
    // v0.4.9：整页兜底——拖到框外的文件若被浏览器默认处理会直接打开文件、
    // 跳出应用。整页禁掉 dragover/drop 默认行为，引导用户拖进框内。
    ["dragover", "drop"].forEach(function (evt) {
      document.addEventListener(evt, function (e) { e.preventDefault(); });
    });
    // 点击拖拽框 = 触发原生多选（与「打开」一致），文件或目录都支持。
    zone.addEventListener("click", function () {
      if (!running && !previewing) pickFiles();
    });
    zone.addEventListener("keydown", function (e) {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pickFiles(); }
    });
    ["dragenter", "dragover"].forEach(function (evt) {
      zone.addEventListener(evt, function (e) {
        e.preventDefault();
        if (e.dataTransfer) e.dataTransfer.dropEffect = "copy";
        zone.classList.add("is-over");
      });
    });
    ["dragleave", "dragend"].forEach(function (evt) {
      zone.addEventListener(evt, function () { zone.classList.remove("is-over"); });
    });
    zone.addEventListener("drop", function (e) {
      e.preventDefault();
      zone.classList.remove("is-over");
      if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
        uploadDropped(e.dataTransfer.files);
      }
    });
  }

  /* ------------------------------ 文件选择（多选） ------------------------------ */
  function pickFiles() {
    if (running || previewing) return;
    var btn = el.btnPickFiles;
    var old = btn.textContent;
    btn.disabled = true;
    btn.textContent = "打开中…";
    // 多选后输入框里是展示文案（「C:\a\x.pdf 等 3 个文件」），不能当 initial 传给后端；
    // 有已选路径时用第一条真实路径定位。
    var initial = sel.inputs.length ? sel.inputs[0] : el.inputPath.value.trim();
    // pick-files 要等用户操作原生对话框，第三参数传 0 = 绝不 abort。
    api("/api/pick-files", { initial: initial }, 0).then(function (r) {
      // 后端区分「取消」(error=null, paths=[]) 与「打不开」(error=原因)：
      // 后者必须显式告知，否则用户点按钮只觉得「没反应」。
      if (r && r.error) { showError(r.error); return; }
      var paths = (r && Array.isArray(r.paths)) ? r.paths : [];
      if (!paths.length) return;
      sel.inputs = paths;
      // 输入框只放**首个真实路径**，绝不拼「等 N 个文件」这种假路径——
      // 它在可编辑框里，用户敲一下就会把假串当成真输入去提取。
      // 件数与全量清单交给 inputMeta 与文件清单显示。
      el.inputPath.value = paths[0];
      el.inputPath.title = paths.join("\n");
      doPreview();
    }).catch(function (err) {
      showError("打开文件选择框失败：" + (err.message || err));
    }).finally(function () {
      btn.textContent = old;
      updateControls();
    });
  }

  /* ------------------------------ 运行 ------------------------------ */
  function resetRunUI() {
    since = 0;
    summary = null;
    lastTotal = 0;
    pollFails = 0;
    el.logBox.textContent = "";
    el.runStatus.textContent = "";
    setProgress(0);
    el.mSuccess.textContent = "—";
    el.mSuccessLabel.textContent = "成功产出";
    el.mFailed.textContent = "—";
    el.mDeferred.textContent = "—";
    el.mElapsed.textContent = "—";
    // v1.0.2：状态栏信息已取消
    el.overviewHint.textContent = "正在运行…";
    el.degradedBody.textContent = "";
    el.degradedTable.hidden = true;
    el.degradedEmpty.hidden = false;
    el.degradedEmpty.textContent = "本次运行没有降级项";
    el.degradedBadge.hidden = true;
    el.degradedBadge.textContent = "0";
    el.btnOpenMerged.disabled = true;
    lastDoneOutdir = null;
    updateFeatureButtons();
  }

  function startRunning() {
    running = true;
    setState("running");
    updateControls();
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    poll();
  }

  function doRun(opts) {
    var input = el.inputPath.value.trim();
    var outdir = el.outPath.value.trim();
    if (!input) { showError("请先填写输入路径"); return; }
    if (!outdir) { showError("请先填写输出目录"); return; }
    if (running) return;
    pipelineMode = !!(opts && opts.ingest);
    rememberPaths();
    clearBar();
    resetRunUI();
    var runBody = { outdir: outdir };
    if (currentInputs().length) runBody.inputs = currentInputs();
    else runBody.input = input;
    api("/api/run", runBody, 10000).then(function (r) {
      if (!r.ok) {
        showError(r.error || "无法启动任务");
        if (typeof r.error === "string" && r.error.indexOf("已有任务") >= 0) startRunning();
        return;
      }
      startRunning();
    }).catch(function (err) {
      showError("启动失败：" + (err.message || err));
      running = false;
      pipelineMode = false;
      setState("failed");
      updateControls();
    });
  }

  // v1.5.0（S9 §3.3）一键流水线入口：提取 → 提纯 → 入库一次点击串起来。
  function doRunAndIngest() {
    doRun({ ingest: true });
  }

  // 提取成功后由 finish() 调用：对本次产物做抽取式提纯并入库。
  function finishPipeline(outdir) {
    if (!outdir) return;
    api("/api/pipeline/finish", { outdir: outdir, refine: true, ingest: true }, 180000)
      .then(function (r) {
        if (!r || !r.ok) {
          showError("提纯入库失败：" + ((r && r.error) || "未知错误"));
          return;
        }
        var msg = "已提纯 " + (r.refined || 0) + " 份、入库 " + (r.ingested || 0) + " 条";
        if ((r.refine_failed || []).length) msg += "（" + r.refine_failed.length + " 份提纯失败已按原文入库）";
        if ((r.ingest_failed || []).length) msg += "（" + r.ingest_failed.length + " 条入库失败）";
        showNotice("一键流水线完成：" + msg + " · " + nowHMS());
        // 入库后知识库统计可能变化，若当前在知识库页则刷新
        if (el.kbStatus) loadKbStatus();
      }).catch(function (err) {
        showError("提纯入库失败：" + (err.message || err));
      });
  }

  function appendEvent(ev) {
    var text = (typeof ev.raw === "string" ? ev.raw : ev.text) || "";
    var nearBottom = el.logBox.scrollTop + el.logBox.clientHeight >= el.logBox.scrollHeight - 24;
    el.logBox.appendChild(document.createTextNode(text + "\n"));
    if (nearBottom) el.logBox.scrollTop = el.logBox.scrollHeight;
  }

  function applyProgress(r) {
    var events = r.events || [];
    events.forEach(function (ev) {
      if (typeof ev.i === "number" && ev.i > since) since = ev.i;
      appendEvent(ev);
      if (ev.type === "progress") {
        var ratio = typeof ev.progress === "number" ? ev.progress : null;
        if (ratio !== null) setProgress(ratio);
        var total = Number(ev.total || r.total || lastTotal || 0);
        if (total) lastTotal = total;
        var current = Number(ev.current || 0);
        if (!current && ratio !== null && lastTotal) current = Math.round(ratio * lastTotal);
        var text = "处理 " + (ev.text || "");
        if (current && lastTotal) text += " · " + current + " / " + lastTotal;
        el.runStatus.textContent = text;
      }
      if (ev.type === "log" && /\[ERROR\]/.test(ev.text || "")) {
        showError(ev.text);
      }
      // v2.1.8：OCR 页级进度只更新状态文案，不动阶段 1 的进度条
      // （阶段 1 已到 100%，OCR 阶段复用会导致进度条倒退）。
      if (ev.type === "ocr_progress") {
        el.runStatus.textContent = ev.text || "";
      }
    });
    if (typeof r.next === "number" && r.next > since) since = r.next;
    if (r.summary) summary = r.summary;
    if (r.total) lastTotal = r.total;
  }

  function poll() {
    pollTimer = null;
    api("/api/progress?since=" + since, undefined, 10000).then(function (r) {
      pollFails = 0;
      applyProgress(r);
      if (r.running) {
        pollTimer = setTimeout(poll, POLL_MS);
        return;
      }
      running = false;
      updateControls();
      finish(r);
    }).catch(function (err) {
      // 只覆盖请求 reject / then 链抛错；对「请求挂起」无效——
      // 挂起由 api() 的 AbortController 超时（M1）强制 reject 后才会走到这里。
      // pollFails 是硬上限：连续 3 次失败即复位 running、停止续轮询。
      pollFails += 1;
      if (pollFails >= 3) {
        running = false;
        updateControls();
        setState("failed");
        showError("与本地服务的连接中断：" + (err.message || err));
      } else {
        pollTimer = setTimeout(poll, 800);
      }
    });
  }

  /* ------------------------------ 收尾渲染 ------------------------------ */
  function chipClass(status) {
    if (status.indexOf("待人工授权") >= 0) return "chip chip-orange";
    if (status.indexOf("无效") >= 0 || status.indexOf("转换失败") >= 0) return "chip chip-red";
    return "chip chip-gray";
  }

  function shortStatus(status) {
    if (status.indexOf("待人工授权") >= 0) return "待人工授权";
    if (status.indexOf("无效") >= 0 || status.indexOf("转换失败") >= 0) return "无效容器";
    if (status.indexOf("阶段 3") >= 0 || status.indexOf("阶段3") >= 0) return "阶段 3 待支持";
    var i = status.indexOf("：");
    return i > 0 ? status.slice(0, i) : status;
  }

  var PREP_TIP = "需预处理 = 旧版二进制格式，请先另存为 .docx/.xlsx/.pptx；" +
    "不支持 = 扩展名不在支持清单";

  function renderPrep(s) {
    // v1.0.2：底部状态栏信息全部取消，此处不再写 DOM（保留签名供既有调用）
    return;
  }

  function renderSummary(s, state) {
    if (!s) {
      el.overviewHint.textContent = "未取得汇总信息（任务未正常结束）。";
      return;
    }
    var cancelled = state === "cancelled";
    var produced = s.produced != null ? s.produced : (s.success || 0);
    var cand = s.candidates != null ? s.candidates : 0;
    var failed = s.failed != null ? s.failed : 0;

    // 取消时只承诺「已产出多少」，绝不写成「成功 N」
    el.mSuccessLabel.textContent = cancelled ? "已产出（未完成）" : "成功产出";
    el.mSuccess.textContent = String(cancelled ? produced : (s.success != null ? s.success : 0));
    el.mFailed.textContent = cancelled ? "—" : String(failed);
    el.mDeferred.textContent = cancelled ? "—" : String(s.deferred != null ? s.deferred : 0);
    el.mElapsed.textContent = (s.elapsed != null ? Number(s.elapsed).toFixed(1) : "0.0");

    renderPrep(s);

    if (cancelled) {
      el.overviewHint.textContent = "任务已取消，已产出 " + produced + " 项，产物不完整；细节见「运行日志」。";
    } else {
      el.overviewHint.textContent = failed > 0
        ? "候选 " + cand + " 项 · 成功 " + (s.success || 0) + " / 未成功 " + failed +
          "，逐条处置见「降级明细」。"
        : "候选 " + cand + " 项全部成功" +
          (s.no_heading ? "；其中 " + s.no_heading + " 项无标题层级。" : "。");
    }


    var list = Array.isArray(s.degraded) ? s.degraded : [];
    el.degradedBody.textContent = "";
    if (!list.length) {
      el.degradedTable.hidden = true;
      el.degradedEmpty.hidden = false;
      el.degradedEmpty.textContent = cancelled ? "任务已取消，无降级明细。" : "本次运行没有降级项";
      el.degradedBadge.hidden = true;
      el.degradedBadge.textContent = "0";
      el.degradedBadge.classList.add("zero");
      return;
    }

    list.forEach(function (item) {
      var tr = document.createElement("tr");

      var tdFile = document.createElement("td");
      tdFile.className = "file";
      tdFile.textContent = item.name || "—";
      tdFile.title = item.name || "";
      tr.appendChild(tdFile);

      var tdStatus = document.createElement("td");
      var chip = document.createElement("span");
      chip.className = chipClass(item.status || "");
      chip.textContent = shortStatus(item.status || "—");
      chip.title = item.status || "";
      tdStatus.appendChild(chip);
      tr.appendChild(tdStatus);

      var tdNote = document.createElement("td");
      tdNote.textContent = item.note || "—";
      tr.appendChild(tdNote);

      el.degradedBody.appendChild(tr);
    });

    el.degradedTable.hidden = false;
    el.degradedEmpty.hidden = true;
    el.degradedBadge.hidden = false;
    el.degradedBadge.textContent = String(list.length);
    el.degradedBadge.classList.remove("zero");
  }

  /* v0.3.7：「打开合并文档」不再由前端拼路径后丢给通用 /api/open。
     改用专用端点 /api/open-merged：
     ① 后端 os.path.join 拼 MERGED.md 并校验存在，避免混合分隔符；
     ② .md 常无系统关联，os.startfile 抛错时后端回退记事本；
     ③ 结果必须回显给用户，绝不静默吞掉（旧版「点了没反应」的根因）。*/
  function openMerged(outdir) {
    var dir = outdir || lastDoneOutdir || el.outPath.value.trim();
    if (!dir) { showError("请先完成一次提取，再打开合并文档"); return; }
    clearBar();
    api("/api/open-merged", { outdir: dir }, 10000).then(function (r) {
      if (!r || !r.ok) throw new Error((r && r.error) || "打开合并文档失败");
      var via = r.via === "notepad" ? "（已用系统记事本打开）" : "";
      showNotice("已打开合并文档：" + (r.path || "MERGED.md") + via + " · " + nowHMS());
    }).catch(function (err) {
      showError("打开合并文档失败：" + (err.message || String(err)));
    });
  }

  // 启动时 / 改输出目录后探测 MERGED.md 是否已存在：软件重启后 summary 为空，
  // 旧实现会让「打开合并文档」一直灰着，看起来同样像按钮失效。
  function refreshMergedButton() {
    var dir = el.outPath.value.trim();
    if (!dir) {
      lastDoneOutdir = null;
      el.btnOpenMerged.disabled = true;
      return;
    }
    api("/api/merged-status?outdir=" + encodeURIComponent(dir), undefined, 10000)
      .then(function (r) {
        if (r && r.ok && r.exists) {
          lastDoneOutdir = r.outdir || dir;
          el.btnOpenMerged.disabled = false;
        } else {
          lastDoneOutdir = null;
          el.btnOpenMerged.disabled = true;
        }
        updateFeatureButtons();
      }).catch(function () { /* 探测失败保持现状，不误开入口 */ });
  }

  function finish(r) {
    var st = r.state || (summary ? "done" : "failed");
    el.btnCancel.textContent = "取消";
    if (st === "cancelled") {
      setState("cancelled");
      showNotice("任务已取消，产物不完整，已生成的产物保留在输出目录。");
      el.runStatus.textContent = "已取消";
    } else if (st === "failed") {
      setState("failed");
      showError(r.error || "提取失败，请查看运行日志。");
      el.runStatus.textContent = "";
    } else {
      setState("idle");
      setProgress(1);
      el.runStatus.textContent = lastTotal
        ? "处理完成 · " + lastTotal + " / " + lastTotal
        : "处理完成";
    }
    renderSummary(r.summary || summary, st);
    // v1.7.0：结果前置——成功即在按钮下方给出摘要（20 秒后自动收起，不遮挡后续操作）
    if (st === "done") showDoneSummary(r.summary || summary);
    // O5：仅正常完成且拿到产物目录时开放「打开合并文档」入口；
    // 该按钮绝不进 updateControls() 的 ids，产物查看不被 running/previewing 锁住。
    if (st === "done" && summary && summary.outdir) {
      el.btnOpenMerged.disabled = false;
      lastDoneOutdir = summary.outdir;
      updateFeatureButtons();
      // v1.0.8：提取完成即刷新「本次产物」清单，精读页可直接选
      loadArtifacts();
      // v1.5.0（T4）：同步刷新首页「产物中心」历史批次索引
      loadHistory();
      // v1.5.0（一键流水线）：提取成功后自动提纯 + 入库（仅「提取并入库」模式）
      if (pipelineMode) finishPipeline(summary.outdir);
    }
    pipelineMode = false;
    if (st === "done" && el.optOpenMerged.checked && summary && summary.outdir) {
      openMerged(summary.outdir);
    }
    // 最后一道兜底锁：无论 poll → finish 的链路如何走偏，收尾一定解锁。
    running = false;
    previewing = false;
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    updateControls();
  }

  function doCancel() {
    if (!running) return;
    el.btnCancel.disabled = true;
    el.btnCancel.textContent = "取消中…";
    api("/api/cancel", undefined, 10000).then(function () {
      el.btnCancel.textContent = "取消";
      updateControls();
      // 取消成功后若轮询已停，重启一次，避免「取消成功但前端还锁着」。
      if (!pollTimer) { poll(); }
    }).catch(function (err) {
      showError("取消失败：" + (err.message || err));
      el.btnCancel.textContent = "取消";
      el.btnCancel.disabled = false;
    });
  }

  /* ------------------------------ v1.7.0 命令面板 ------------------------------ */
  // Ctrl+K 全局命令面板：页面跳转 + 高频动作，键盘可达、中英双语。
  // 命令注册表只引用已有函数，不改变任何页面结构（v2.0.0 起 data-page 数量为 2：
  // 左栏仅首页/知识库；精读/修订/设置经页眉功能菜单进入；关于已并入设置页）。
  var cmdOpen = false;
  var cmdActive = 0;
  var cmdVisible = [];
  var CMD_ITEMS = [
    { id: "page.home",     group: "页面",  label: "nav.home",     hint: "跳转",  kw: "home shouye 首页",        run: function () { activatePage("home"); } },
    { id: "page.refine",   group: "页面",  label: "nav.refine",   hint: "跳转",  kw: "refine jingdu 精读 jiagong 加工", run: function () { activatePage("refine"); } },
    { id: "page.revise",   group: "页面",  label: "nav.revise",   hint: "跳转",  kw: "revise xiuding 修订",     run: function () { activatePage("revise"); } },
    { id: "page.kb",       group: "页面",  label: "nav.kb",       hint: "跳转",  kw: "kb knowledge zhishiku 知识库", run: function () { activatePage("kb"); } },
    { id: "page.settings", group: "页面",  label: "nav.settings", hint: "跳转",  kw: "settings shezhi 设置",    run: function () { activatePage("settings"); } },
    // v2.0.0：关于不再有独立页面，命令保留但落到设置页（关于卡片在那里）。
    { id: "page.about",    group: "页面",  label: "nav.about",    hint: "跳转",  kw: "about guanyu 关于",       run: function () { activatePage("about"); } },
    { id: "act.run",       group: "动作", label: "开始提取",    hint: "快捷键 Ctrl+Enter", kw: "run extract tiqu 开始提取 提取", run: function () { if (!running && !previewing) doRun(); else showNotice(tr("任务运行中，请稍后")); } },
    { id: "act.preview",   group: "动作", label: "仅预览分流", hint: "立即执行", kw: "preview yulan 预览分流", run: function () { if (!running && !previewing) doPreview(); } },
    { id: "act.ingest",    group: "动作", label: "提取并入库",  hint: "立即执行", kw: "ingest ruku 提取并入库", run: function () { if (!running && !previewing) doRunAndIngest(); } },
    { id: "act.kbquery",   group: "动作", label: "知识库检索", hint: "跳转", kw: "search jiansuo 知识库检索 检索", run: function () { activatePage("kb"); setTimeout(function () { if (el.kbQuery) el.kbQuery.focus(); }, 0); } },
    { id: "act.rebuild",   group: "动作", label: "重建索引", hint: "立即执行", kw: "rebuild chongjian 重建索引", run: function () { activatePage("kb"); setTimeout(doKbRebuild, 0); } },
    { id: "act.openmerged",group: "动作", label: "打开合并文档", hint: "立即执行", kw: "merged hebing 打开合并文档", run: function () { openMerged(); } },
    { id: "act.theme.light", group: "主题", label: "浅色主题", hint: "立即执行", kw: "light qianse 浅色 主题", run: function () { var p = readSettingsForm(); p.theme = "light"; saveSettings(p, tr("已保存")); } },
    { id: "act.theme.dark",  group: "主题", label: "深色主题",  hint: "立即执行", kw: "dark shense 深色 主题", run: function () { var p = readSettingsForm(); p.theme = "dark"; saveSettings(p, tr("已保存")); } }
  ];

  function cmdMatches(item, q) {
    if (!q) return true;
    var hay = (tr(item.label) + " " + tr(item.hint) + " " + item.kw + " " + item.id).toLowerCase();
    var parts = q.toLowerCase().split(/\s+/);
    for (var i = 0; i < parts.length; i += 1) {
      if (hay.indexOf(parts[i]) < 0) return false;
    }
    return true;
  }

  function renderCmdList() {
    if (!el.cmdList) return;
    var q = el.cmdInput ? el.cmdInput.value.trim() : "";
    cmdVisible = CMD_ITEMS.filter(function (item) { return cmdMatches(item, q); });
    if (cmdActive >= cmdVisible.length) cmdActive = 0;
    if (cmdActive < 0) cmdActive = cmdVisible.length - 1;
    el.cmdList.textContent = "";
    if (!cmdVisible.length) {
      var none = document.createElement("div");
      none.className = "cmd-empty";
      none.textContent = tr("没有匹配的命令");
      el.cmdList.appendChild(none);
      return;
    }
    var lastGroup = "";
    cmdVisible.forEach(function (item, idx) {
      var g = tr(item.group);
      if (g !== lastGroup) {
        var head = document.createElement("div");
        head.className = "cmd-group-title";
        head.textContent = g;
        el.cmdList.appendChild(head);
        lastGroup = g;
      }
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cmd-item" + (idx === cmdActive ? " is-active" : "");
      btn.setAttribute("role", "option");
      btn.setAttribute("aria-selected", idx === cmdActive ? "true" : "false");
      var icon = document.createElement("span");
      icon.className = "cmd-icon";
      icon.textContent = (item.group === "页面") ? "›" : "·";
      var label = document.createElement("span");
      label.className = "cmd-label";
      label.textContent = tr(item.label);
      var hint = document.createElement("span");
      hint.className = "cmd-hint";
      hint.textContent = tr(item.hint);
      btn.appendChild(icon);
      btn.appendChild(label);
      btn.appendChild(hint);
      btn.addEventListener("mouseenter", function () { cmdActive = idx; refreshCmdActive(); });
      btn.addEventListener("click", function () { cmdActive = idx; cmdExecuteActive(); });
      el.cmdList.appendChild(btn);
    });
  }

  function refreshCmdActive() {
    if (!el.cmdList) return;
    var nodes = el.cmdList.querySelectorAll(".cmd-item");
    for (var i = 0; i < nodes.length; i += 1) {
      var on = i === cmdActive;
      nodes[i].classList.toggle("is-active", on);
      nodes[i].setAttribute("aria-selected", on ? "true" : "false");
    }
  }

  function cmdMove(delta) {
    if (!cmdVisible.length) return;
    cmdActive = (cmdActive + delta + cmdVisible.length) % cmdVisible.length;
    refreshCmdActive();
    var activeNode = el.cmdList.querySelectorAll(".cmd-item")[cmdActive];
    if (activeNode && activeNode.scrollIntoView) activeNode.scrollIntoView({ block: "nearest" });
  }

  function cmdExecuteActive() {
    var item = cmdVisible[cmdActive];
    if (!item) return;
    closeCmdPalette();
    item.run();
  }

  function openCmdPalette() {
    if (!el.cmdOverlay) return;
    cmdOpen = true;
    el.cmdOverlay.hidden = false;
    if (el.cmdInput) { el.cmdInput.value = ""; el.cmdInput.focus(); }
    cmdActive = 0;
    renderCmdList();
  }

  function closeCmdPalette() {
    if (!el.cmdOverlay) return;
    cmdOpen = false;
    el.cmdOverlay.hidden = true;
  }

  function toggleCmdPalette() {
    if (cmdOpen) closeCmdPalette(); else openCmdPalette();
  }

  /* -------------------- v1.7.3：首次启动组件向导 -------------------- */
  // 设计：把用户原本要点 N 次的「启用」合并成一次勾选。
  // 只弹一次（component_setup_done 标记），只装用户勾选的组件——
  // 每个 id 仍走 /api/components/setup-batch → install() → 手动令牌 → 白名单，
  // 绝不自动下载未勾选组件，包体积不变，红线不破。
  var SETUP_LIGHT_IDS = ["ffmpeg", "ocr", "yt-dlp"];  // 默认勾选的轻量组件
  var SETUP_HEAVY_IDS = ["whisper"];                  // 默认不勾（体积大）

  function setupMarkDone() {
    // 点「安装选中」或「跳过」都落标记：下次启动不再弹。
    // 用 persistUiPref 同款的单字段 POST，绝不整体覆盖其他设置。
    return api("/api/settings", { settings: { component_setup_done: true } }, 10000);
  }

  function closeSetupWizard(markDone) {
    if (el.setupOverlay) el.setupOverlay.hidden = true;
    if (markDone) {
      setupMarkDone().catch(function () { /* 落标记失败不影响本会话继续 */ });
    }
  }

  function renderSetupList(components) {
    if (!el.setupList) return;
    el.setupList.textContent = "";
    var byId = {};
    (components || []).forEach(function (c) { byId[c.id] = c; });
    // 展示顺序：轻量在前、whisper 殿后，与「默认勾选」直觉一致
    // v1.8.0：系统级依赖（kind=system，如 VC++ 运行库）不进向导勾选列表——
    // 它需要管理员权限手动安装，不能伪装成「点一下就装好」的组件。
    var order = SETUP_LIGHT_IDS.concat(SETUP_HEAVY_IDS);
    order.forEach(function (id) {
      var c = byId[id];
      if (!c || c.kind === "system") return;
      if (c.installed) return;  // 已装的不列入向导
      var heavy = SETUP_HEAVY_IDS.indexOf(id) >= 0;
      var checked = !heavy;     // 轻量默认勾选，whisper 默认不勾
      var label = makeEl("label", "setup-item");
      var cb = makeEl("input");
      cb.type = "checkbox";
      cb.value = id;
      cb.checked = checked;
      cb.setAttribute("data-role", "setup-cb");
      cb.setAttribute("data-cid", id);
      if (heavy) cb.setAttribute("data-heavy", "true");
      var info = makeEl("span", "setup-item-info");
      info.appendChild(makeEl("span", "setup-item-name", c.name || id));
      info.appendChild(makeEl("span", "setup-item-desc", c.desc || ""));
      var sizeTip = heavy ? "约 810 MB + 模型，占用大，建议按需再装"
                          : "轻量组件，推荐默认安装";
      var size = makeEl("span", "setup-item-size" + (heavy ? " is-heavy" : ""), sizeTip);
      size.setAttribute("data-i18n", heavy ? "约 810 MB + 模型，占用大，建议按需再装"
                                            : "轻量组件，推荐默认安装");
      info.appendChild(size);
      label.appendChild(cb);
      label.appendChild(info);
      el.setupList.appendChild(label);
    });
  }

  function openSetupWizard(components) {
    if (!el.setupOverlay) return;
    renderSetupList(components);
    if (el.setupStatus) { el.setupStatus.textContent = ""; el.setupStatus.classList.remove("is-error"); }
    el.setupOverlay.hidden = false;
  }

  // 首次启动判定：settings.component_setup_done=false 时，拉一次组件状态，
  // 若有缺失组件则弹向导；组件齐全则直接落标记（不打扰）。
  function maybeShowSetupWizard() {
    if (!el.setupOverlay) return;
    if (settings.component_setup_done !== false) {
      el.setupOverlay.hidden = true;
      return;
    }
    api("/api/components?refresh=1", undefined, 15000).then(function (r) {
      var all = (r && r.ok) ? (r.components || []) : [];
      var missing = all.filter(function (c) { return !c.installed; });
      if (!missing.length) { closeSetupWizard(true); return; }
      openSetupWizard(all);
    }).catch(function () {
      // 组件状态读取失败就别弹，避免空向导打扰；标记不落，下次可重试
      el.setupOverlay.hidden = true;
    });
  }

  function bindSetupWizard() {
    if (el.setupInstall) el.setupInstall.addEventListener("click", function () {
      if (!el.setupList) return;
      var boxes = el.setupList.querySelectorAll('input[data-role="setup-cb"]:checked');
      var ids = [];
      for (var i = 0; i < boxes.length; i += 1) ids.push(boxes[i].value);
      if (!ids.length) {
        if (el.setupStatus) {
          el.setupStatus.textContent = "未勾选任何组件，可直接跳过";
          el.setupStatus.setAttribute("data-i18n", "未勾选任何组件，可直接跳过");
          el.setupStatus.classList.remove("is-error");
        }
        return;
      }
      if (el.setupInstall) { el.setupInstall.disabled = true; el.setupInstall.textContent = "安装中…"; }
      if (el.setupStatus) { el.setupStatus.textContent = "正在启动安装…"; el.setupStatus.classList.remove("is-error"); }
      api("/api/components/setup-batch", { ids: ids }, 20000).then(function (r) {
        // 无论成功失败都落标记：用户已明确操作过一次，不再反复弹。
        closeSetupWizard(true);
        var started = (r && r.started) || [];
        var already = (r && r.already) || [];
        var msg = "已开始安装 " + started.length + " 个组件"
                + (already.length ? "（" + already.length + " 个已装）" : "");
        if (r && r.skipped && r.skipped.length) msg += "，失败 " + r.skipped.length + " 个";
        showNotice(msg);
      }).catch(function (err) {
        closeSetupWizard(true);
        showNotice("组件安装请求失败：" + (err.message || err));
      });
    });
    if (el.setupSkip) el.setupSkip.addEventListener("click", function () { closeSetupWizard(true); });
    if (el.setupSkipX) el.setupSkipX.addEventListener("click", function () { closeSetupWizard(true); });
  }

  /* ------------------------------ 阶段 2 / 3 后处理 ------------------------------ */
  // S1：工具健康探测结果。缺工具 / 能力未接入时，按钮必须诚实显示「未启用」。
  var toolState = null;

  // v1.3.10：能力状态一律读 /api/tools/probe 的**顶层增量字段**。
  // 旧实现读 toolState.capabilities.media_transcribe，那是 S1 时代的
  // **占位清单**（被 test_33 锁死恒 enabled=false），与真实能力无关。
  // 后果：状态条同一行出现「音视频转写：未启用（S3 阶段的历史占位文案）」
  // 紧接「音频转写：已启用」——自相矛盾，且那句占位文案是**过时假信息**
  // （S3/S4 早已落地）。此处只改**读取路径**，绝不回改 media_tools.capabilities()。
  function renderToolStatus() {
    if (!el.toolStatus) return;
    var tools = (toolState && toolState.tools) || {};
    var at = (toolState && toolState.audio_transcribe) || {};
    var vt = (toolState && toolState.video_transcribe) || {};
    var wi = (toolState && toolState.word_input) || {};
    var lr = (toolState && toolState.link_resolve) || {};
    var we = (toolState && toolState.word_export) || {};
    var legacy = wi.legacy_doc || {};

    // 链接提取状态单独一行保留（它有自己的引导入口，不并入组件卡片）。
    if (el.linkCap) {
      el.linkCap.textContent = "链接提取：" +
        (lr.enabled ? "已启用（本机 yt-dlp）" : "未启用（需 yt-dlp，见下方）");
      el.linkCap.hidden = false;
    }

    // v1.5.0（用户裁决）：删除常驻的全部能力长文字。
    // 只收集**未就绪**项；全部就绪则整条隐藏，零噪音。
    // 每项给出「去启用」——跳到设置页组件卡片并高亮，引导一键安装。
    var missing = [];
    ["ffmpeg", "whisper", "yt-dlp"].forEach(function (n) {
      var t = tools[n] || {};
      if (!t.available) missing.push({ label: n, why: t.reason || "未安装" });
    });
    // 音视频真实就绪状态只读顶层增量字段（at/vt），绝不读 S1 占位清单。
    if (!at.enabled) missing.push({ label: "音频转写：", why: at.reason || "需 whisper + ffmpeg" });
    if (!vt.enabled) missing.push({ label: "视频提取：", why: vt.reason || "需 whisper + ffmpeg" });
    if (!wi.enabled && !legacy.enabled) {
      missing.push({ label: ".doc 输入增强", why: "可选：需本机 LibreOffice" });
    }
    if (!we.enabled) missing.push({ label: "Word 导出", why: "未启用" });

    if (!missing.length) {
      el.toolStatus.hidden = true;
      el.toolStatus.textContent = "";
      return;
    }

    el.toolStatus.textContent = "";
    var title = makeEl("span", "tool-status-title",
                       "以下能力未就绪（点「去启用」安装组件）：");
    el.toolStatus.appendChild(title);
    missing.forEach(function (m) {
      var line = makeEl("div", "tool-status-item");
      line.appendChild(makeEl("span", "tool-status-name", m.label));
      line.appendChild(makeEl("span", "tool-status-why", m.why));
      var go = makeEl("button", "btn btn-ghost tool-status-go", "去启用");
      go.type = "button";
      go.addEventListener("click", function () {
        // 跳到设置页并滚动到组件卡片，引导用户点对应组件的「启用」。
        activatePage("settings");
        if (el.componentsCard) {
          el.componentsCard.scrollIntoView({ behavior: "smooth", block: "center" });
          el.componentsCard.classList.add("flash-highlight");
          setTimeout(function () {
            el.componentsCard.classList.remove("flash-highlight");
          }, 1600);
        }
      });
      line.appendChild(go);
      el.toolStatus.appendChild(line);
    });
    el.toolStatus.hidden = false;
  }

  function loadTools() {
    api("/api/tools/probe", undefined, 15000).then(function (r) {
      toolState = (r && r.ok) ? r : null;
      renderToolStatus();
      updateFeatureButtons();
      refreshRefineCap();
    }).catch(function () {
      // 探测失败也必须诚实：不能默认当成「可用」而点亮按钮。
      toolState = null;
      renderToolStatus();
      updateFeatureButtons();
      refreshRefineCap();
    });
  }

  // ---------------- S10：设置页「相关组件」（v0.10 支持真并发）----------------
  var componentState = null;
  var componentPoll = null;
  var componentJobs = {};   // cid -> {next, state, percent, message}

  function loadComponents() {
    if (!el.componentList) return;
    // v1.5.0：OCR 已纳入统一组件清单（id=ocr），不再单独探测 ocrState，
    // 全部组件的真实状态统一从 /api/components 读取。
    apiWithRetry("/api/components?refresh=1", undefined, 15000, 3,
      function (done, total, err) {
        el.componentList.textContent = tr("组件状态读取失败，正在重试") +
          "（" + done + "/" + total + "）：" + (err.message || err);
      }).then(function (r) {
      componentState = (r && r.ok) ? r : null;
      renderComponents();
      if ((componentState && componentState.job && componentState.job.running) ||
          anyComponentRunning()) startComponentPolling();
    }).catch(function (err) {
      // v1.7.6：失败时保留可点的「重试」按钮，不再让用户干等或重开软件。
      el.componentList.textContent = "";
      var box = makeEl("div", "component-error");
      box.appendChild(makeEl("div", "component-msg",
                             tr("组件状态读取失败：") + (err.message || err)));
      var retry = makeEl("button", "btn btn-ghost component-retry", tr("重试"));
      retry.type = "button";
      retry.addEventListener("click", loadComponents);
      box.appendChild(retry);
      el.componentList.appendChild(box);
    });
    // v1.6.1：只读清单对齐比对。失败时静默隐藏状态条，不影响组件列表本身。
    // 绝不因此触发任何下载/安装——补缺仍由用户点各组件的「启用」按钮。
    loadComponentManifest();
  }

  function loadComponentManifest() {
    var box = el.componentManifestStatus;
    if (!box) return;
    api("/api/components/manifest", undefined, 15000).then(function (r) {
      if (!r || !r.ok) { box.hidden = true; box.textContent = ""; return; }
      var s = r.summary || {};
      var items = r.items || [];
      var parts = [];
      // 对齐状态按组件逐条列，版本差异与缺口分开表述，绝不夸大。
      items.forEach(function (it) {
        if (it.status === "missing") {
          parts.push(it.name + "：缺失，点下方「启用」安装");
        } else if (it.status === "unusable") {
          parts.push(it.name + "：已装但不可用（" + (it.reason || "依赖异常") +
                     "），建议检查运行库后重装");
        } else if (it.status === "different") {
          parts.push(it.name + "：本机 " + (it.local_version || "?") +
                     "，清单基线 " + (it.expected_version || "?") + "（不影响使用）");
        } else if (it.status === "not-in-manifest") {
          parts.push(it.name + "：本机有、清单未列（清单可能滞后）");
        }
      });
      box.hidden = false;
      box.textContent = parts.length
        ? "清单对齐（基线 v" + (r.app_version || "?") + "）：" + parts.join("；") +
          "。清单只读，不会自动下载安装。"
        : "清单对齐：本机组件与基线一致或无需版本对齐（基线 v" +
          (r.app_version || "?") + "，只读）。";
      box.classList.toggle("has-gap", (s.missing || 0) > 0 ||
                            (s.different || 0) > 0 || (s.unusable || 0) > 0);
    }).catch(function () {
      box.hidden = true;
      box.textContent = "";
    });
  }

  function anyComponentRunning() {
    for (var cid in componentJobs) {
      if (componentJobs[cid] && componentJobs[cid].running) return true;
    }
    return false;
  }

  function makeEl(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function renderComponents() {
    if (!el.componentList || !componentState) return;
    var list = componentState.components || [];
    el.componentList.textContent = "";
    list.forEach(function (c) {
      // v1.8.0：系统级依赖（VC++ 运行库）与普通组件分流——
      // 它不进 install 令牌链路，按钮是「下载安装」打开官方页面。
      var isSystem = c.kind === "system";
      var j = componentJobs[c.id] || {};
      var installing = !!j.running;
      // v1.7.6：安装失败后按钮变「重试」（不自动重下，避免无谓流量；
      // 用户点一次才走全新的 install() 令牌链路）。
      var failed = j.state === "failed" && !installing;
      var row = makeEl("div", "component-row" + (c.installed ? "" : " is-missing"));
      row.setAttribute("data-cid", c.id);

      var info = makeEl("div", "component-info");
      info.appendChild(makeEl("span", "component-name", c.name));
      info.appendChild(makeEl("span", "component-desc", c.desc));
      var msg = makeEl("div", "component-msg");
      msg.setAttribute("data-role", "msg");
      if (installing && j.message) msg.textContent = j.message;
      info.appendChild(msg);

      // v1.4.0 收口迁移提示：检测到系统 Python 里已有该组件时如实说明，
      // 让用户自己决定是否装到精核目录（不强制重装，不影响继续使用）。
      if (!installing && c.migration_hint) {
        var hint = makeEl("div", "component-hint");
        hint.setAttribute("data-role", "hint");
        hint.textContent = c.migration_hint;
        info.appendChild(hint);
      }

      // 绿色进度条：每个组件独立，正在装时显示
      var prog = makeEl("div", "component-progress" + (installing ? " is-active" : ""));
      prog.setAttribute("data-role", "progress");
      var track = makeEl("div", "component-progress-track");
      var bar = makeEl("div", "component-progress-bar");
      bar.setAttribute("data-role", "bar");
      bar.style.width = (installing ? (j.percent || 0) : 0).toFixed(1) + "%";
      track.appendChild(bar);
      var pct = makeEl("span", "component-progress-text",
                       installing ? ((j.percent || 0).toFixed(0) + "%") : "0%");
      pct.setAttribute("data-role", "pct");
      prog.appendChild(track);
      prog.appendChild(pct);
      info.appendChild(prog);

      var compState = c.state || (c.installed ? "ok" : "missing");
      var badgeText = c.installed ? "已安装"
                     : (compState === "timeout" ? "探测超时"
                        : (compState === "error" ? tr("探测异常") : "未安装"));
      var badge = makeEl("span", "component-badge" + (c.installed ? "" : " is-off"),
                         installing ? "安装中" : badgeText);
      badge.setAttribute("data-role", "badge");
      if (!c.installed && c.reason) badge.title = c.reason;

      // v1.8.0：系统依赖项用独立按钮角色，点击打开官方下载页，绝不触发安装。
      // 已装时禁用（无需再下），未装时按钮始终可点。
      var btn = makeEl("button", "btn component-toggle",
                       isSystem ? (c.installed ? tr("已安装") : tr("下载安装"))
                       : (installing ? "安装中…" : (failed ? tr("重试")
                          : (c.installed ? "已启用" : "启用"))));
      btn.type = "button";
      btn.setAttribute("data-role", isSystem ? "download" : "toggle");
      btn.setAttribute("data-cid", c.id);
      if (isSystem) {
        btn.setAttribute("data-url", c.url || "");
        btn.setAttribute("data-system", "true");
      }
      if (c.installed || installing) btn.disabled = true;

      row.appendChild(info);
      row.appendChild(badge);
      row.appendChild(btn);
      // v1.8.5：官方源不可达时的国内稳定通道。保留原「下载安装」按钮与
      // download 分支（system 项仍不进 install 令牌链路），仅额外提供
      // 一个独立 API 的镜像补齐入口；不写 System32、不需管理员权限。
      if (isSystem && !c.installed) {
        var mirrorBtn = makeEl("button", "btn component-toggle btn-vc-mirror",
                               tr("镜像补齐"));
        mirrorBtn.type = "button";
        mirrorBtn.setAttribute("data-role", "vc-mirror");
        mirrorBtn.setAttribute("data-cid", c.id);
        mirrorBtn.setAttribute("data-system", "true");
        mirrorBtn.title = "阿里云国内镜像 · 微软官方重分发 DLL · 固定 SHA256 校验";
        row.appendChild(mirrorBtn);
      }
      el.componentList.appendChild(row);
    });

    // v1.5.0：扫描件 OCR 已从外部工具链改为 pip 组件（id=ocr），
    // 与其他组件同走 /api/components/install 统一「启用」流程，
    // 故删除此前的 ocrState 假组件行——它由上面的 list.forEach 统一渲染。
  }

  function rowFor(cid) {
    if (!el.componentList) return null;
    return el.componentList.querySelector('.component-row[data-cid="' + cid + '"]');
  }

  function applyComponentJob(cid, st) {
    var row = rowFor(cid);
    if (!row) return;
    var p = row.querySelector('[data-role="progress"]');
    var bar = row.querySelector('[data-role="bar"]');
    var pct = row.querySelector('[data-role="pct"]');
    var msg = row.querySelector('[data-role="msg"]');
    var badge = row.querySelector('[data-role="badge"]');
    var btn = row.querySelector('[data-role="toggle"]');
    if (p) p.classList.toggle("is-active", !!st.running || st.state === "running");
    if (bar) bar.style.width = Math.max(0, Math.min(100, st.percent || 0)).toFixed(1) + "%";
    if (pct) pct.textContent = (st.percent || 0).toFixed(0) + "%";
    if (msg) msg.textContent = st.message || "";
    if (badge && (st.running || st.state === "running")) badge.textContent = "安装中";
    if (btn && (st.running || st.state === "running")) {
      btn.disabled = true;
      btn.textContent = "安装中…";
    } else if (btn && !st.running && st.state === "failed") {
      btn.disabled = false;
      btn.textContent = tr("重试");
    }
  }

  function startComponentPolling() {
    if (componentPoll) return;
    componentPoll = setInterval(function () {
      api("/api/components/status?cid=*", undefined, 10000)
        .then(function (r) {
          if (!r || !r.ok) return;
          var jobs = r.jobs || {};
          var finished = [];
          Object.keys(jobs).forEach(function (cid) {
            var st = jobs[cid];
            componentJobs[cid] = st;
            applyComponentJob(cid, st);
            // 记录完成的任务（由 running -> 非 running），提示一次
            if (!st.running && st.state && st.state !== "idle") {
              if (!componentJobs[cid]._notified) {
                componentJobs[cid]._notified = true;
                finished.push(st);
              }
            } else if (st.running) {
              componentJobs[cid]._notified = false;
            }
          });
          if (finished.length) {
            finished.forEach(function (st) {
              if (st.state === "done") showNotice("组件安装成功：" + (st.id || ""));
              else if (st.state === "failed") showError("组件安装失败：" + (st.error || "未知原因"));
              else if (st.state === "cancelled") showNotice("已取消组件安装：" + (st.id || ""));
            });
            loadTools();
          }
          if (!r.running) {
            stopComponentPolling();
            loadComponents();
          }
        })
        .catch(function () { /* 轮询偶发失败下一次重试，不打断安装 */ });
    }, 500);
  }

  function stopComponentPolling() {
    if (componentPoll) { clearInterval(componentPoll); componentPoll = null; }
  }

  function enableComponent(cid) {
    api("/api/components/install", { id: cid }, 15000).then(function (r) {
      if (!r || !r.ok) { showError("启动安装失败：" + ((r && r.error) || "未知")); return; }
      if (r.already_installed) { showNotice("该组件已安装。"); loadComponents(); return; }
      componentJobs[cid] = { running: true, state: "running", percent: 0, _notified: false };
      renderComponents();
      startComponentPolling();
    }).catch(function (err) { showError("启动安装失败：" + (err.message || err)); });
  }

  function loadEnvironmentReport() {
    var box = el.componentEnvReport;
    if (!box) return;
    box.hidden = false;
    box.textContent = tr("正在检测环境…");
    api("/api/components/environment", undefined, 15000).then(function (r) {
      if (!r || !r.ok) { box.textContent = tr("环境检测失败"); return; }
      var v = r.venv || {}, vc = r.vc_runtime || {}, rt = r.retries || {};
      var lines = [
        tr("系统") + ": " + (r.os || "-") + " · Python " + (r.python_version || "-"),
        tr("组件目录") + ": " + (r.component_dir || "-") +
          "（" + (r.dir_writable ? tr("可写") : tr("不可写")) + "）",
        tr("Python 解释器") + ": " + (r.python_exe || tr("未找到")),
        tr("组件环境") + ": " + (v.healthy ? tr("正常")
          : tr("异常") + " — " + (v.reason || "")),
        "VC++ " + tr("运行库") + ": " + (vc.available ? tr("正常")
          : tr("缺失") + " — " + (vc.reason || "")),
        tr("自动重试") + ": " + tr("下载") + " " + (rt.download || 0) +
          " / pip " + (rt.pip || 0)
      ];
      box.textContent = lines.join("\n");
    }).catch(function (err) {
      box.textContent = tr("环境检测失败") + "：" + (err.message || err);
    });
  }

  function bindComponentEvents() {
    if (el.btnComponentEnv) {
      el.btnComponentEnv.addEventListener("click", loadEnvironmentReport);
    }
    if (!el.componentList) return;
    el.componentList.addEventListener("click", function (e) {
      var btn = e.target && e.target.closest
        ? e.target.closest('[data-role="toggle"], [data-role="download"]') : null;
      if (!btn || btn.disabled) return;
      // v1.8.0：系统依赖（VC++）只打开官方下载页，弹给系统浏览器，
      // 不进入 install 令牌链路、不下载、不弹 UAC。
      if (btn.getAttribute("data-role") === "download") {
        var url = btn.getAttribute("data-url") || "";
        if (/^https?:\/\//.test(url)) window.open(url, "_blank");
        return;
      }
      // v1.8.5：国内镜像补齐走独立端点，仍由用户点击触发（手动令牌），
      // 与 install() 的「绝不主动下载」红线保持一致。
      if (btn.getAttribute("data-role") === "vc-mirror") {
        var label = btn.textContent;
        btn.disabled = true;
        btn.textContent = "补齐中…";
        api("/api/components/vc-mirror", {}, 120000).then(function (r) {
          btn.disabled = false;
          btn.textContent = label;
          if (r && r.ok) {
            showToast(r.already_installed ? "VC++ 运行库已齐全"
                                          : "VC++ 运行库已补齐，重启软件后生效");
            loadComponents();
          } else {
            showToast("镜像补齐失败：" + ((r && r.error) || "未知错误"), true);
          }
        }).catch(function (err) {
          btn.disabled = false;
          btn.textContent = label;
          showToast("镜像补齐失败：" + (err && err.message ? err.message : err), true);
        });
        return;
      }
      enableComponent(btn.getAttribute("data-cid"));
    });
  }

  // ---------------- S7d：精读 / 修订 ----------------
  var refinePolling = null;
  var refineSince = 0;

  function setBar(node, text, ok) {
    if (!node) return;
    node.textContent = text;
    node.classList.toggle("bar-ok", !!ok);
    node.classList.toggle("bar-warn", !ok);
    node.hidden = false;
  }

  function refineCapability() {
    return ((toolState || {}).refine) || null;
  }

  function refreshRefineCap() {
    var cap = refineCapability();
    var enabled = !!(cap && cap.enabled);
    var reason = (cap && cap.reason) || "尚未探测到精读后端";
    setBar(el.refineCap, enabled ? "精读后端：已启用" : "精读后端：未启用（" + reason + "）", enabled);
    setBar(el.reviseCap, enabled ? "精读后端：已启用" : "精读后端：未启用（" + reason + "）", enabled);
    if (el.btnStartRefine) el.btnStartRefine.disabled = !enabled;
    if (el.btnStartRevise) el.btnStartRevise.disabled = !enabled;
    if (enabled) loadRefineModels();
  }

  function loadRefineModels() {
    api("/api/refine/models", undefined, 15000).then(function (r) {
      if (!el.refineModel) return;
      el.refineModel.innerHTML = "";
      var models = (r && Array.isArray(r.models)) ? r.models : [];
      if (!models.length) {
        var o = document.createElement("option");
        o.value = "";
        o.textContent = (r && r.note) ? r.note : "（用后端默认模型）";
        el.refineModel.appendChild(o);
        return;
      }
      models.forEach(function (m) {
        var opt = document.createElement("option");
        opt.value = m; opt.textContent = m;
        el.refineModel.appendChild(opt);
      });
    }).catch(function () {
      if (el.refineModel) {
        el.refineModel.innerHTML = "";
        var o = document.createElement("option");
        o.value = ""; o.textContent = "（无法读取模型列表）";
        el.refineModel.appendChild(o);
      }
    });
  }

  function loadBackendForm() {
    api("/api/refine/backend", undefined, 10000).then(function (r) {
      var cfg = (r && r.config) || {};
      if (el.beMode) el.beMode.value = cfg.mode || "extract";
      if (el.beKind) el.beKind.value = cfg.kind || "none";
      if (el.beEndpoint) el.beEndpoint.value = cfg.endpoint || "";
      if (el.beApiKey) el.beApiKey.value = cfg.api_key || "";  // 掩码，真 key 不回显
      if (el.beModel) el.beModel.value = cfg.model || "";
      if (el.beRounds) el.beRounds.value = String(cfg.refine_rounds || 1);
      if (el.beAllowSupplement) el.beAllowSupplement.checked = !!cfg.allow_suppplement;
      applyBackendMode();
    }).catch(function () {
      if (el.backendStatus) el.backendStatus.textContent = "读取后端配置失败";
    });
  }

  // S8：抽取式模式无需端点/密钥/模型；把这些字段置灰并给出说明，避免误填
  function applyBackendMode() {
    var mode = (el.beMode && el.beMode.value) || "extract";
    var llm = (mode === "llm");
    var fields = [el.beKind, el.beEndpoint, el.beApiKey, el.beModel];
    for (var i = 0; i < fields.length; i += 1) {
      if (fields[i]) fields[i].disabled = !llm;
    }
    // S11：迭代轮数只对「可信提纯」生效，LLM 模式置灰并给出说明
    if (el.beRounds) el.beRounds.disabled = llm;
    var roundsRow = document.getElementById("beRoundsRow");
    if (roundsRow) roundsRow.hidden = llm;
    var tip = document.getElementById("beLlmHint");
    if (tip) tip.hidden = llm;
    // 精读 / 修订页按模式联动：
    // extract 模式无模型概念、无补写（补写只在 llm 模式且开关开启时才有）
    if (el.refineModel) el.refineModel.disabled = !llm;
    if (el.reviseInstruction) el.reviseInstruction.disabled = !llm;
    var rsub = document.getElementById("refineSub");
    if (rsub) {
      rsub.innerHTML = llm
        ? "对已转换为 md 的文件做语义级提纯（由大模型完成，输出可能偏离原文，请核对）。"
        : "对已转换为 md 的文件提纯核心知识点。默认「可信提纯」用内置抽取式引擎，"
          + "核心为<strong>原文原句、可逐字回溯</strong>，零依赖离线运行。";
    }
    var vsub = document.getElementById("reviseSub");
    if (vsub) {
      vsub.innerHTML = llm
        ? "对已提炼的核心做加工。补写（原文没有的内容）需在设置里开启「允许补写」；"
          + "新增与修改内容均以颜色/标记区分，请对照原文核对。"
        : "对已提炼的核心做加工。默认「可信提纯」模式下只做<strong>原文内改写</strong>"
          + "（术语归一 / 合并去重 / 结构重排），不动事实。";
    }
  }

  function saveBackendCfg(thenProbe) {
    // 密钥回填的是掩码（如 ****3456），不是真 key。若原样提交，
    // 后端会把掩码当成新 key 写入、真 key 被永久覆盖（云端后端从此全 401）。
    // 这里主动把「看起来是掩码」的值转成空串，交由后端「空值=不改」语义处理；
    // 后端另有「掩码值=未修改」的兜底，两道防线互不依赖。
    var keyVal = (el.beApiKey && el.beApiKey.value || "").trim();
    if (/^\*{4}/.test(keyVal)) keyVal = "";
    var payload = {
      kind: (el.beKind && el.beKind.value) || "none",
      mode: (el.beMode && el.beMode.value) || "extract",
      endpoint: (el.beEndpoint && el.beEndpoint.value || "").trim(),
      api_key: keyVal,
      model: (el.beModel && el.beModel.value || "").trim(),
      allow_suppplement: !!(el.beAllowSupplement && el.beAllowSupplement.checked),
      refine_rounds: (el.beRounds && el.beRounds.value) || "1"
    };
    if (el.backendStatus) el.backendStatus.textContent = "保存中…";
    api("/api/refine/backend", payload, 10000).then(function (r) {
      if (!r || !r.ok) {
        if (el.backendStatus) el.backendStatus.textContent = "保存失败：" + ((r && r.error) || "未知");
        return;
      }
      // 回显是掩码；把输入框也刷成掩码，避免用户以为真 key 被清空
      if (el.beApiKey && r.config) el.beApiKey.value = r.config.api_key || "";
      if (el.beAllowSupplement && r.config) {
        el.beAllowSupplement.checked = !!r.config.allow_suppplement;
      }
      if (el.beRounds && r.config) {
        el.beRounds.value = String(r.config.refine_rounds || 1);
      }
      if (el.backendStatus) el.backendStatus.textContent = "已保存";
      if (thenProbe) {
        api("/api/tools/probe", { refresh: true }, 15000).then(function (p) {
          toolState = (p && p.ok) ? p : null;
          refreshRefineCap();
          var cap = refineCapability();
          setBar(el.backendStatus, cap && cap.enabled ? "连接成功：后端可用" : ("连接失败：" + (cap && cap.reason || "不可用")), !!(cap && cap.enabled));
        }).catch(function () {
          if (el.backendStatus) el.backendStatus.textContent = "连接探测失败";
        });
      }
    }).catch(function (err) {
      if (el.backendStatus) el.backendStatus.textContent = "保存失败：" + (err.message || err);
    });
  }

  function renderRefineEvents(events) {
    events.forEach(function (ev) {
      if (el.refineProgress) el.refineProgress.textContent = ev.text || "";
    });
  }

  function stopRefinePolling() {
    if (refinePolling) { clearInterval(refinePolling); refinePolling = null; }
    if (el.btnCancelRefine) el.btnCancelRefine.disabled = true;
    if (el.btnStartRefine) el.btnStartRefine.disabled = false;
    if (el.btnStartRevise) el.btnStartRevise.disabled = false;
  }

  function startRefinePolling(isRevise) {
    refineSince = 0;
    if (refinePolling) clearInterval(refinePolling);
    if (el.btnCancelRefine) el.btnCancelRefine.disabled = false;
    refinePolling = setInterval(function () {
      api("/api/refine/status?since=" + refineSince, undefined, 8000).then(function (st) {
        if (!st) return;
        renderRefineEvents(st.events || []);
        if (typeof st.next === "number") refineSince = st.next;
        if (!st.running) {
          stopRefinePolling();
          if (st.state === "done") {
            loadRefineResult(isRevise, st.output || "");
          } else if (st.error) {
            showError("任务失败：" + st.error);
          }
        }
      }).catch(function () { /* 轮询偶发失败不打断，下轮重试 */ });
    }, 500);
  }

  function loadRefineResult(isRevise, output) {
    if (isRevise) {
      // 修订：彩色 html 内嵌预览（经只读端点取文本 + srcdoc，sandbox 隔离）+ 符号标记 md
      if (el.reviseResult && output) {
        var htmlPath = output.replace(/\.revise\.md$/, ".revise.html");
        el.reviseResult.dataset.html = htmlPath;
        api("/api/refine/artifact?path=" + encodeURIComponent(htmlPath), undefined, 8000)
          .then(function (r) {
            if (el.revisePreviewHtml && r && r.ok) {
              // v1.0.2：注入滚动上报脚本——sandbox 只给 allow-scripts，
              // 用 postMessage 把滚动比例传出，不触碰父页面 DOM（仍隔离）
              var scrollProbe = '<script>(function(){' +
                'var d=document.documentElement,b=document.body;' +
                'function ratio(){var max=(d.scrollHeight||b.scrollHeight)-(window.innerHeight||0);' +
                'return max>0?Math.min(1,Math.max(0,window.scrollY/max)):0;}' +
                'window.addEventListener("scroll",function(){' +
                'parent.postMessage({type:"jinghe-scroll",ratio:ratio()},"*");},{passive:true});' +
                'window.addEventListener("message",function(e){' +
                'var d2=e.data;if(!d2||d2.type!=="jinghe-scroll-to")return;' +
                'var max=(d.scrollHeight||b.scrollHeight)-(window.innerHeight||0);' +
                'window.scrollTo(0,max*d2.ratio);});' +
                '})();<\/script>';
              el.revisePreviewHtml.srcdoc = r.text + scrollProbe;
            }
          }).catch(function () { /* 预览失败不影响产物本身 */ });
      }
      if (output && el.revisePreviewMd) {
        api("/api/refine/artifact?path=" + encodeURIComponent(output), undefined, 8000)
          .then(function (r) {
            el.revisePreviewMd.textContent = (r && r.ok) ? r.text : "（无法读取 md 预览，请打开产物查看）";
            // v2.1.11：修订页提纯目录（点击跳到符号标记版 md 的对应行）
            renderRefineToc(r && r.toc, el.reviseToc, el.revisePreviewMd);
          }).catch(function () { el.revisePreviewMd.textContent = "（无法读取 md 预览）"; });
      }
      if (el.reviseResult) el.reviseResult.hidden = false;
    } else {
      if (el.refineResultPath) el.refineResultPath.textContent = output || "";
      if (el.refineResult && output) {
        api("/api/refine/artifact?path=" + encodeURIComponent(output), undefined, 8000)
          .then(function (r) {
            if (el.refinePreview) el.refinePreview.textContent = (r && r.ok) ? r.text : "（无法读取预览，请打开产物查看）";
            renderRefineToc(r && r.toc);
          }).catch(function () { if (el.refinePreview) el.refinePreview.textContent = "（无法读取预览）"; });
        el.refineResult.dataset.path = output;
        el.refineResult.hidden = false;
      }
    }
  }

  // v2.1.2：提纯目录渲染——核心知识点导航（按关键词聚类），点击定位到预览对应行。
  // 数据随 /api/refine/artifact 顺带返回（r.toc），前端零额外请求。
  function renderRefineToc(data, target, jumpTarget) {
    // v2.1.11：target 用于修订页（精读页传 el.refineToc）
    //   jumpTarget = 点击后滚动到哪个预览框（修订页跳符号标记版 md）
    var box = target || el.refineToc;
    if (!box) return;
    box.textContent = "";
    if (!data || data.mode !== "toc" || !data.count) {
      box.hidden = true;
      return;
    }
    var head = document.createElement("div");
    head.className = "refine-toc-head";
    head.textContent = tr("提纯目录") + " · " + data.count + " " + tr("条");
    box.appendChild(head);
    (data.groups || []).forEach(function (g) {
      var gEl = document.createElement("div");
      gEl.className = "refine-toc-group";
      var gName = document.createElement("div");
      gName.className = "refine-toc-key";
      gName.textContent = g.keyword + " (" + g.count + ")";
      gEl.appendChild(gName);
      (g.items || []).forEach(function (it) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "refine-toc-item";
        var label = it.text || "";
        if (label.length > 48) label = label.slice(0, 48) + "…";
        btn.textContent = (it.score != null ? "[" + it.score.toFixed(2) + "] " : "") + label;
        btn.title = it.text || "";
        btn.addEventListener("click", function () { jumpRefinePreview(it.line, jumpTarget); });
        gEl.appendChild(btn);
      });
      box.appendChild(gEl);
    });
    box.hidden = false;
  }

  // 在预览框里滚动到指定行（1 基）。
  function jumpRefinePreview(line, targetPre) {
    // v2.1.11：修订页跳到符号标记版 md（targetPre）
    var pre = targetPre || el.refinePreview;
    if (!pre || !line || line < 1) return;
    // 修订页的 md 预览藏在 <details> 里（默认折叠）——先展开再定位，
    // 否则 scrollTop 写进去也不会显示（折叠时元素高度为 0）。
    if (pre.closest) {
      var det = pre.closest("details");
      if (det) det.open = true;
    }
    var text = pre.textContent || "";
    var lines = text.split("\n");
    var target = Math.min(line, lines.length) - 1;
    var head = lines.slice(0, target).join("\n").length;
    var ratio = text.length ? head / text.length : 0;
    pre.scrollTop = Math.max(0, pre.scrollHeight * ratio - pre.clientHeight / 3);
    // 选中所处行，便于阅读定位
    try {
      var range = document.createRange();
      var node = pre.firstChild;
      if (node && node.nodeType === 3) {
        var upto = lines.slice(0, target).join("\n").length + 1;
        range.setStart(node, Math.min(upto, node.length));
        range.setEnd(node, Math.min(upto + (lines[target] || "").length, node.length));
      }
      var sel = window.getSelection();
      if (sel) { sel.removeAllRanges(); sel.addRange(range); }
    } catch (e) { /* 选区失败不影响滚动定位 */ }
  }

  function pickRefineSource(isRevise) {
    api("/api/pick-files", { initial: "" }, 0).then(function (r) {
      if (r && r.error) { showError(r.error); return; }
      var paths = (r && Array.isArray(r.paths)) ? r.paths : [];
      if (!paths.length) return;
      var node = isRevise ? el.reviseSource : el.refineSource;
      if (node) node.value = paths[0];
    }).catch(function (err) { showError(err.message || err); });
  }

  // S2a：只要选择了 Word 文件就能用；没跑提取也可以（产物落独立 derived 区）。
  function hasWordInput() {
    var list = currentInputs();
    if (!list.length) {
      var v = (el.inputPath && el.inputPath.value || "").trim();
      if (v) list = [v];
    }
    for (var i = 0; i < list.length; i += 1) {
      if (/\.(docx|doc)$/i.test(list[i])) return true;
    }
    return false;
  }

  // S3：只认注册表里的音频后缀；扩展名列表与后端 MEDIA_AUDIO 保持一致。
  var AUDIO_EXT_RE = /\.(mp3|wav|m4a|aac|flac|ogg|wma|amr)$/i;
  function hasAudioInput() {
    var list = currentInputs();
    if (!list.length) {
      var v = (el.inputPath && el.inputPath.value || "").trim();
      if (v) list = [v];
    }
    for (var i = 0; i < list.length; i += 1) {
      if (AUDIO_EXT_RE.test(list[i])) return true;
    }
    return false;
  }

  // S4：只认注册表里的视频后缀；扩展名列表与后端 MEDIA_VIDEO 保持一致。
  var VIDEO_EXT_RE = /\.(mp4|mov|avi|mkv|flv|webm|m4v|wmv)$/i;
  function hasVideoInput() {
    var list = currentInputs();
    if (!list.length) {
      var v = (el.inputPath && el.inputPath.value || "").trim();
      if (v) list = [v];
    }
    for (var i = 0; i < list.length; i += 1) {
      if (VIDEO_EXT_RE.test(list[i])) return true;
    }
    return false;
  }

  // 仅在「本次运行成功且有产物目录」时点亮后处理按钮；运行/预览中不点亮。
  function updateFeatureButtons() {
    var on = !!lastDoneOutdir && !running && !previewing;
    // v1.3.10：删除死变量 mediaOn——它读的是 S1 占位清单（恒 false），
    // 且赋值后全文再无引用；音频/视频按钮的真实判据是下面的顶层增量字段。
    el.btnSummarize.disabled = !on;
    // S2b：纯标准库导出恒可用；只需有输出目录（后端会自动只读收集 MERGED.md）。
    var we = ((toolState || {}).word_export) || {};
    var exportOn = !!we.enabled;
    var outReady = !!(lastDoneOutdir || (el.outPath && el.outPath.value || "").trim());
    el.btnExportDocx.disabled = !(exportOn && outReady && !running && !previewing);
    el.btnExportDocx.textContent = exportOn ? "导出 Word" : "导出 Word（未启用）";
    var wi = (toolState && toolState.word_input) || {};
    var wordOn = !!wi.enabled;
    el.btnWordEnhance.disabled = !(!running && !previewing && wordOn &&
                                   (hasWordInput() || on));
    el.btnWordEnhance.textContent = wordOn ? "Word 输入增强" : "Word 输入增强（未启用）";
    // S3：真实能力走 /api/tools/probe 顶层 audio_transcribe；缺工具恒禁用并显示「未启用」。
    var at = ((toolState || {}).audio_transcribe) || {};
    var audioOn = !!at.enabled;
    var audioOut = !!(lastDoneOutdir || (el.outPath && el.outPath.value || "").trim());
    el.btnAudioTranscribe.disabled = !(!running && !previewing && audioOn &&
                                       hasAudioInput() && audioOut);
    el.btnAudioTranscribe.textContent = audioOn ? "音频转写 → .md" : "音频转写（未启用）";
    // S4：真实能力走顶层 video_transcribe；与音频按钮各走一条独立端点。
    var vt = ((toolState || {}).video_transcribe) || {};
    var videoOn = !!vt.enabled;
    el.btnVideoTranscribe.disabled = !(!running && !previewing && videoOn &&
                                       hasVideoInput() && audioOut);
    el.btnVideoTranscribe.textContent = videoOn ? "视频提取 → .md" : "视频提取（未启用）";
    // S5：链接提取——能力走顶层 link_resolve；需有链接与输出目录。
    var lr = ((toolState || {}).link_resolve) || {};
    var linkOn = !!lr.enabled;
    var hasLinks = !!(el.linkUrls && el.linkUrls.value.trim());
    if (el.btnLinkRun) {
      el.btnLinkRun.disabled = !(!running && !previewing && linkOn && hasLinks && audioOut);
      el.btnLinkRun.textContent = linkOn ? "链接提取 → .md" : "链接提取（未启用）";
    }
    if (el.btnLinkInspect) el.btnLinkInspect.disabled = !(linkOn && hasLinks);
  }

  // 统一的后端动作：调用 /api/*，成功给带时间戳的常驻文案，失败显式报错。
  // 复用 api() 的 AbortController 超时与 .finally 复位机制（与预览同构）。
  function callFeature(path, body, btn, doingLabel) {
    if (running || previewing) { showNotice("正在处理，请稍候…"); return; }
    var old = btn.textContent;
    btn.disabled = true;
    btn.textContent = doingLabel;
    clearBar();
    api(path, body, 30000).then(function (r) {
      if (!r.ok) throw new Error(r.error || (path + " 失败"));
      var msg = r.path ? "已生成：" + r.path : "完成";
      if (r.chars) msg += "（" + r.chars + " 字）";
      if (r.bytes) msg += "（" + Math.round((r.bytes || 0) / 1024) + " KB）";
      showNotice(msg + " · " + nowHMS());
    }).catch(function (err) {
      showError(err.message || String(err));
    }).finally(function () {
      btn.textContent = old;
      updateFeatureButtons();
    });
  }

  function doSummarize() {
    var outdir = (summary && summary.outdir) || el.outPath.value.trim();
    if (!outdir) { showError("请先完成提取以生成输出目录"); return; }
    callFeature("/api/summarize", { outdir: outdir }, el.btnSummarize, "提炼中…");
  }

  // ------------------------------------------------------------------ //
  // v1.0.2 修订预览同步滚动：勾选后彩色版 iframe 与符号标记版 pre 同比例滚动。
  // iframe 是 sandbox=allow-scripts（不放行 same-origin），靠 postMessage 通信。
  // ------------------------------------------------------------------ //
  var reviseSyncOn = false;
  var reviseSyncBusy = false;

  function reviseScrollPre() {
    var pre = el.revisePreviewMdEl;
    if (!reviseSyncOn || reviseSyncBusy || !pre) return;
    var max = pre.scrollHeight - pre.clientHeight;
    if (max <= 0) return;
    reviseSyncBusy = true;
    var ratio = Math.min(1, Math.max(0, pre.scrollTop / max));
    if (el.revisePreviewHtml && el.revisePreviewHtml.contentWindow) {
      el.revisePreviewHtml.contentWindow.postMessage(
        { type: "jinghe-scroll-to", ratio: ratio }, "*");
    }
    setTimeout(function () { reviseSyncBusy = false; }, 80);
  }

  window.addEventListener("message", function (e) {
    var d = e.data;
    if (!reviseSyncOn || reviseSyncBusy || !d || d.type !== "jinghe-scroll") return;
    var pre = el.revisePreviewMdEl;
    if (!pre) return;
    var max = pre.scrollHeight - pre.clientHeight;
    if (max <= 0) return;
    reviseSyncBusy = true;
    pre.scrollTop = max * Math.min(1, Math.max(0, d.ratio || 0));
    setTimeout(function () { reviseSyncBusy = false; }, 80);
  });

  // ------------------------------------------------------------------ //
  // v1.0.8（T3 接线）：本次产物清单——精读/修订不必手填路径。
  // 阶段 1 产物名是 NNN-<stem>.md 序号名，序号会随批次漂移，
  // 手填既费事又可能指向别的文件，故由后端给出当前批次的真实清单。
  // ------------------------------------------------------------------ //
  function currentOutdir() {
    return (lastDoneOutdir || (el.outPath && el.outPath.value) || "").trim();
  }

  function loadArtifacts() {
    if (!el.refineArtifactSel) return;
    var sel = el.refineArtifactSel;
    var dir = currentOutdir();
    if (!dir) {
      sel.innerHTML = '<option value="">（先在首页完成一次提取）</option>';
      return;
    }
    api("/api/artifacts?outdir=" + encodeURIComponent(dir), undefined, 15000)
      .then(function (r) {
        sel.innerHTML = "";
        if (!r || !r.ok) {
          var o = document.createElement("option");
          o.value = ""; o.textContent = "（读取失败：" + ((r && r.error) || "未知") + "）";
          sel.appendChild(o);
          return;
        }
        var md = r.md || [], dv = r.derived || [];
        if (!md.length && !dv.length) {
          var o2 = document.createElement("option");
          o2.value = ""; o2.textContent = "（本次尚无产物）";
          sel.appendChild(o2);
          return;
        }
        if (md.length) {
          var g1 = document.createElement("optgroup");
          g1.label = "阶段 1 提取产物（md）";
          md.forEach(function (f) {
            var op = document.createElement("option");
            op.value = f.path; op.textContent = f.name;
            g1.appendChild(op);
          });
          sel.appendChild(g1);
        }
        if (dv.length) {
          var g2 = document.createElement("optgroup");
          g2.label = "后处理产物（derived）";
          dv.forEach(function (f) {
            var op = document.createElement("option");
            op.value = f.path; op.textContent = f.name;
            g2.appendChild(op);
          });
          sel.appendChild(g2);
        }
        // 与输入框当前值保持一致
        if (el.refineSource && el.refineSource.value) {
          sel.value = el.refineSource.value;
        }
      }).catch(function () {
        sel.innerHTML = '<option value="">（读取失败）</option>';
      });
  }

  // v1.3.10：打开「本次产物」下拉里选中的文件。
  // 后端 /api/artifacts/open 只放行**产物目录内的 .md**——
  // 不放宽 /api/open 的白名单（那条是 v0.4.0 刻意堵死「启动任意程序」的收敛成果）。
  function openSelectedArtifact() {
    var sel = el.refineArtifactSel;
    var path = ((sel && sel.value) || "").trim();
    if (!path) {
      showNotice("请先在「本次产物」里选择一个文件");
      return;
    }
    api("/api/artifacts/open", { path: path }, 15000).then(function (r) {
      if (!r || !r.ok) {
        showError("打开失败：" + ((r && r.error) || "未知错误"));
        return;
      }
      showNotice("已打开：" + (r.path || path));
    }).catch(function (err) { showError("打开失败：" + (err.message || err)); });
  }

  // v1.0.8（T3 接线）：精读完成 → 一键送往修订（自动填路径并切页）
  function sendRefineToRevise() {
    var path = (el.refineResult && el.refineResult.dataset.path) || "";
    if (!path) { showError("还没有精读产物可发送。"); return; }
    if (el.reviseSource) el.reviseSource.value = path;
    var btn = el.btnSendToRevise;
    if (btn) btn.disabled = true;
    try {
      activatePage("revise");
      showNotice("已把精读产物带到修订页，可直接点「开始修订」。");
    } finally {
      if (btn) btn.disabled = false;
    }
  }

  function bindArtifacts() {
    if (el.refineArtifactSel) {
      el.refineArtifactSel.addEventListener("change", function () {
        if (el.refineArtifactSel.value && el.refineSource) {
          el.refineSource.value = el.refineArtifactSel.value;
        }
      });
    }
    if (el.btnReloadArtifacts) {
      el.btnReloadArtifacts.addEventListener("click", loadArtifacts);
    }
    // v1.3.10：打开本次选中的产物（阶段 1 md / 后处理 derived）
    if (el.btnOpenArtifact) {
      el.btnOpenArtifact.addEventListener("click", openSelectedArtifact);
    }
    if (el.btnSendToRevise) {
      el.btnSendToRevise.addEventListener("click", sendRefineToRevise);
    }
  }

  // ------------------------------------------------------------------ //
  // v1.5.0（T4 产物中心）：跨批次统一索引 + 历史列表 + 软件内打开。
  // 不新增导航入口（7 入口测试锁死），归属首页卡片；复用 /api/artifacts/history
  // 只读索引与 /api/artifacts/open（产物目录 .md 白名单）打开，绝不放宽路径。
  // ------------------------------------------------------------------ //
  function formatSize(bytes) {
    var n = Number(bytes) || 0;
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
    return (n / 1024 / 1024).toFixed(1) + " MB";
  }

  function loadHistory() {
    if (!el.historyList) return;
    api("/api/artifacts/history", undefined, 15000).then(function (r) {
      if (!r || !r.ok) {
        showError("读取历史产物失败：" + ((r && r.error) || "未知错误"));
        return;
      }
      renderHistory(r.batches || []);
    }).catch(function (e) {
      showError("读取历史产物失败：" + (e && e.message ? e.message : e));
    });
  }

  function renderHistory(batches) {
    el.historyList.innerHTML = "";
    var has = batches.length > 0;
    if (el.historyEmpty) el.historyEmpty.hidden = has;
    batches.forEach(function (b) {
      var li = document.createElement("li");
      li.className = "history-item";

      var head = document.createElement("div");
      head.className = "history-head";
      var name = document.createElement("span");
      name.className = "history-name";
      name.textContent = b.name || "产物批次";
      var meta = document.createElement("span");
      meta.className = "history-meta";
      var when = b.mtime ? new Date(b.mtime * 1000).toLocaleString("zh-CN") : "—";
      meta.textContent = when + " · md " + (b.md_count || 0)
        + " · 后处理 " + (b.derived_count || 0) + " · " + formatSize(b.size);
      head.appendChild(name);
      head.appendChild(meta);
      li.appendChild(head);

      var actions = document.createElement("div");
      actions.className = "history-actions";
      // 打开合并文档（仅有 MERGED.md 的批次）
      if (b.has_merged) {
        var btnMerged = document.createElement("button");
        btnMerged.className = "btn btn-ghost";
        btnMerged.type = "button";
        btnMerged.textContent = "打开合并文档";
        btnMerged.addEventListener("click", function () {
          api("/api/artifacts/open", { path: b.path + "/MERGED.md" }, 15000)
            .then(function (r) {
              if (!r || !r.ok) showError("打开失败：" + ((r && r.error) || "未知错误"));
            }).catch(function (e) {
              showError("打开失败：" + (e && e.message ? e.message : e));
            });
        });
        actions.appendChild(btnMerged);
      }
      // 打开产物目录（在当前批次输出目录上复用既有 browseOutput 逻辑的思想：
      // 直接调 /api/open-folder，该端点同样受产物目录白名单约束）
      var btnFolder = document.createElement("button");
      btnFolder.className = "btn btn-ghost";
      btnFolder.type = "button";
      btnFolder.textContent = "打开目录";
      btnFolder.addEventListener("click", function () {
        api("/api/open-folder", { path: b.path }, 15000).then(function (r) {
          if (!r || !r.ok) showError("打开目录失败：" + ((r && r.error) || "未知错误"));
        }).catch(function (e) {
          showError("打开目录失败：" + (e && e.message ? e.message : e));
        });
      });
      actions.appendChild(btnFolder);
      li.appendChild(actions);
      el.historyList.appendChild(li);
    });
  }

  function bindHistory() {
    if (el.btnRefreshHistory) {
      el.btnRefreshHistory.addEventListener("click", loadHistory);
    }
    // 提取完成后自动刷新历史索引（finish() 里也会触发**，见下方 hook）
  }

  function bindReviseSync() {
    if (el.reviseSyncCheck) {
      el.reviseSyncCheck.addEventListener("change", function () {
        reviseSyncOn = !!el.reviseSyncCheck.checked;
      });
    }
    if (el.revisePreviewMdEl) {
      el.revisePreviewMdEl.addEventListener("scroll", reviseScrollPre, { passive: true });
    }
  }

  // ------------------------------------------------------------------ //
  // v1.1.0 知识库：S9 后端 /api/kb/status|ingest|query|open-source 早已实现，
  // 此前首页按钮只弹「规划中」。这里接上真实端点（GET 务必传 undefined）。
  // ------------------------------------------------------------------ //
  function loadKbStatus() {
    if (!el.kbStats) return;
    api("/api/kb/status", undefined, 10000).then(function (r) {
      if (!r || !r.ok) { el.kbStats.textContent = "知识库状态读取失败"; return; }
      if (!r.initialized) {
        el.kbStats.textContent = "尚未初始化：入库一次产物后即可检索";
      } else {
        el.kbStats.textContent = "已入库 " + r.entries + " 条 · " +
          (r.fts ? "全文检索已启用" : "基础检索") +
          (r.created_at ? " · 建于 " + new Date(r.created_at * 1000).toLocaleString() : "");
      }
      if (el.btnKbQuery) el.btnKbQuery.disabled = !r.initialized;
    }).catch(function () { el.kbStats.textContent = "知识库状态读取失败"; });
  }

  // ------------------------------------------------------------------ //
  // S12a：订阅博主 / 频道
  // ------------------------------------------------------------------ //
  function escHtml(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function loadSubSchedStatus() {
    api("/api/sub/scheduler", undefined, 10000).then(function (r) {
      if (!el.subSchedHint) return;
      var s = (r && r.scheduler) || {};
      if (s.running) {
        el.subSchedHint.textContent = "后台同步已开启：每 " +
          Math.round((s.tick || 60)) + " 秒检查一次，已自动触发 " +
          (s.triggers || 0) + " 次" +
          (s.last_error ? "（最近错误：" + s.last_error.slice(0, 50) + "）" : "");
        el.subSchedHint.className = "bar bar-ok";
      } else {
        el.subSchedHint.textContent = "后台同步未运行";
        el.subSchedHint.className = "bar bar-warn";
      }
    }).catch(function () {
      if (el.subSchedHint) el.subSchedHint.textContent = "后台调度状态读取失败";
    });
  }

  function loadSubList() {
    loadSubSchedStatus();
    api("/api/sub/list", undefined, 10000).then(function (r) {
      if (!r || !r.ok) {
        if (el.subList) el.subList.textContent = "订阅列表读取失败";
        return;
      }
      var cap = r.capability || {};
      if (el.subCapHint) {
        el.subCapHint.hidden = !!cap.enabled;
        el.subCapHint.textContent = cap.enabled ? "" : (cap.reason || "订阅依赖 yt-dlp");
        el.subCapHint.className = "bar bar-warn";
      }
      var subs = r.subscriptions || [];
      if (!el.subList) return;
      if (!subs.length) {
        el.subList.textContent = "尚未添加订阅。粘贴博主主页或频道链接即可开始。";
        return;
      }
      var html = "";
      for (var i = 0; i < subs.length; i += 1) {
        var s = subs[i];
        var badges = [];
        badges.push(s.enabled ? "已启用" : "已停用");
        if (s.due) badges.push("待同步");
        if (s.last_status === "failed") badges.push("上次失败");
        if (s.last_status === "ok") badges.push("正常");
        var detail = "已处理 " + (s.seen_ids ? s.seen_ids.length : 0) + " 个视频" +
          (s.last_new ? " · 上次新增 " + s.last_new : "") +
          (s.last_error ? " · " + s.last_error.slice(0, 60) : "");
        html += '<div class="kb-hit">' +
          '<div><strong>' + escHtml(s.name || s.url) + '</strong> ' +
          '<span class="badge">' + escHtml(badges.join(" / ")) + '</span></div>' +
          '<div class="hint">' + escHtml(detail) + '</div>' +
          '<div class="row">' +
          '<button class="btn btn-ghost" type="button" data-sub-sync="' + escHtml(s.id) + '">立即同步</button>' +
          '<button class="btn btn-ghost" type="button" data-sub-toggle="' + escHtml(s.id) + '" data-on="' + (s.enabled ? "0" : "1") + '">' + (s.enabled ? "停用" : "启用") + '</button>' +
          '<button class="btn btn-ghost" type="button" data-sub-del="' + escHtml(s.id) + '">删除</button>' +
          '</div></div>';
      }
      el.subList.innerHTML = html;
    }).catch(function () {
      if (el.subList) el.subList.textContent = "订阅列表读取失败";
    });
  }

  function doSubAdd() {
    var url = (el.subUrl && el.subUrl.value || "").trim();
    if (!url) { showError("请先粘贴频道 / 博主主页链接"); return; }
    var payload = {
      url: url,
      name: (el.subName && el.subName.value || "").trim(),
      cookie_file: (el.subCookie && el.subCookie.value || "").trim(),
      interval_hours: (el.subInterval && el.subInterval.value) || "24"
    };
    // v1.5.0（S12c）：实时直播诚实拒绝；直播回放/普通链接给出对应提示。
    var low = url.toLowerCase();
    var liveMarkers = ["/live/", "/live?", "/liveroom", "/room/",
                       "live.bilibili.com", "live.douyin.com"];
    if (liveMarkers.some(function (m) { return low.indexOf(m) >= 0; })) {
      showError("实时直播暂不支持（依赖云端录制与推流授权）；请订阅直播结束后的回放链接");
      return;
    }
    var replayMarkers = ["/video/", "watch?v=", "/v/", "youtu.be/", "/bv"];
    var isReplay = replayMarkers.some(function (m) { return low.indexOf(m) >= 0; });
    api("/api/sub/add", payload, 10000).then(function (r) {
      if (!r || !r.ok) { showError("添加订阅失败：" + ((r && r.error) || "未知")); return; }
      showNotice(isReplay
        ? "回放链接已添加（回放是普通视频，会自动转成 md 入库），可点「立即同步」"
        : "订阅已添加，可点「立即同步」拉取首批内容");
      if (el.subUrl) el.subUrl.value = "";
      if (el.subName) el.subName.value = "";
      loadSubList();
    }).catch(function (err) { showError("添加订阅失败：" + err.message); });
  }

  function doSubSync(ids) {
    var list = ids || [];
    api("/api/sub/run-now", { ids: list }, 15000).then(function (r) {
      if (!r || !r.ok) { showError("启动同步失败：" + ((r && r.error) || "未知")); return; }
      if (el.subStatus) el.subStatus.textContent = "同步中…";
      pollSubStatus();
    }).catch(function (err) { showError("启动同步失败：" + err.message); });
  }

  var subPolling = false;
  function pollSubStatus() {
    if (subPolling) return;
    subPolling = true;
    api("/api/sub/status", undefined, 10000).then(function (r) {
      var running = !!(r && r.running);
      if (el.subStatus) el.subStatus.textContent = running ? "同步中…" : "";
      if (r && r.events && r.events.length && el.subEvents) {
        el.subEvents.hidden = false;
        el.subEvents.textContent = r.events.map(function (e) { return e.text; }).join(" ｜ ");
      }
      if (r && !running && r.state && r.state !== "idle") {
        showNotice("订阅同步结束：" + r.state + (r.error ? "（" + r.error + "）" : ""));
        loadSubList();
      }
      if (running) { setTimeout(pollSubStatus, 1000); }
      else { subPolling = false; }
    }).catch(function () { subPolling = false; });
  }

  function doKbIngest() {
    var dir = (lastDoneOutdir || (el.outPath && el.outPath.value) || "").trim();
    if (!dir) { showError("请先完成一次提取，或填写输出目录"); return; }
    var btn = el.btnKbIngest;
    if (btn) { btn.disabled = true; btn.textContent = "入库中…"; }
    if (el.kbStatus) el.kbStatus.textContent = "正在入库…";
    api("/api/kb/ingest", { dir: dir }, 120000).then(function (r) {
      if (el.kbStatus) el.kbStatus.textContent = "";
      if (!r || !r.ok) { showError("入库失败：" + ((r && r.error) || "未知错误")); return; }
      showNotice("入库完成：扫描 " + r.files + " 个 md，新增 " + r.added +
                 " 条，重复 " + (r.duplicate || 0) + " 条" +
                 (r.skipped_ai ? "，跳过 AI 补写 " + r.skipped_ai + " 条" : ""));
      loadKbStatus();
    }).catch(function (err) {
      if (el.kbStatus) el.kbStatus.textContent = "";
      showError("入库失败：" + (err.message || err));
    }).finally(function () {
      if (btn) { btn.textContent = "入库当前产物"; btn.disabled = false; }
    });
  }

  // v1.6.3：思源式块视图状态
  var kbView = { items: [], docs: [], activeDoc: "", activeId: "", mode: "browse" };

  function kbTextOf(item) {
    return String(item.body || item.snippet || "");
  }

  // v2.1.4：命中高亮。
  //   highlights 存在 → 按后端给的精确坐标渲染（检索模式）；
  //   否则 → 按 keyword 整串匹配（浏览模式，保持旧行为）。
  // 全部用 DOM API 构造（textContent / createElement），不使用 innerHTML，
  // 因此不存在 XSS 风险。
  function kbHighlight(container, text, keyword, highlights) {
    text = String(text || "");
    if (highlights && highlights.length) {
      var cursor = 0;
      highlights.forEach(function (h) {
        var s = Math.max(cursor, h.start || 0);
        var e = Math.min(text.length, h.end || 0);
        if (e <= s) return;
        if (s > cursor) container.appendChild(document.createTextNode(text.slice(cursor, s)));
        var m = document.createElement("mark");
        m.className = "kb-mark";
        m.textContent = text.slice(s, e);
        container.appendChild(m);
        cursor = e;
      });
      if (cursor < text.length) container.appendChild(document.createTextNode(text.slice(cursor)));
      return;
    }
    // 旧路径：整串匹配
    if (!keyword || text.indexOf(keyword) < 0) {
      container.appendChild(document.createTextNode(text.length > 500 ? text.slice(0, 500) + "…" : text));
      return;
    }
    var rest = text, idx;
    while ((idx = rest.indexOf(keyword)) >= 0) {
      if (idx > 0) container.appendChild(document.createTextNode(rest.slice(0, idx)));
      var mark = document.createElement("mark");
      mark.className = "kb-mark";
      mark.textContent = keyword;
      container.appendChild(mark);
      rest = rest.slice(idx + keyword.length);
    }
    if (rest) container.appendChild(document.createTextNode(rest.length > 500 ? rest.slice(0, 500) + "…" : rest));
  }

  function renderKbTree() {
    if (!el.kbDocTree) return;
    el.kbDocTree.textContent = "";
    var head = document.createElement("div");
    head.className = "kb-tree-head";
    head.textContent = "文档 · " + kbView.docs.length;
    el.kbDocTree.appendChild(head);
    kbView.docs.forEach(function (doc) {
      var node = document.createElement("button");
      node.type = "button";
      node.className = "kb-doc-node" + (kbView.activeDoc === doc.doc_id ? " active" : "");
      node.textContent = (doc.source_file || doc.doc_id).split(/[\\/]/).pop() +
                         " · " + doc.blocks + " 块";
      node.title = doc.source_file || doc.doc_id;
      node.addEventListener("click", function () {
        kbView.activeDoc = doc.doc_id;
        renderKbTree();
        renderKbBlocks();
      });
      el.kbDocTree.appendChild(node);
    });
    // v1.8.4：侧栏文档目录与知识库页文档树共享选中态，点哪边都同步高亮。
    var sideNodes = document.querySelectorAll(".side-kb-item");
    for (var si = 0; si < sideNodes.length; si += 1) {
      sideNodes[si].classList.toggle("active", sideNodes[si].getAttribute("data-doc-id") === kbView.activeDoc);
    }
    if (!kbView.docs.length) {
      var empty = document.createElement("div");
      empty.className = "hint";
      empty.textContent = "知识库为空。先在上方「入库当前产物」添加内容。";
      el.kbDocTree.appendChild(empty);
    }
  }

  function renderKbBlocks() {
    if (!el.kbBlocks) return;
    el.kbBlocks.textContent = "";
    var kw = (el.kbQuery && el.kbQuery.value || "").trim();
    var shown = kbView.items.filter(function (it) {
      return !kbView.activeDoc || it.doc_id === kbView.activeDoc;
    });
    var head = document.createElement("div");
    head.className = "kb-tree-head";
    head.textContent = "块 · " + shown.length + (kbView.mode === "query" ? "（检索命中）" : "");
    el.kbBlocks.appendChild(head);
    shown.forEach(function (item) {
      var card = document.createElement("div");
      card.className = "kb-block-card" + (kbView.activeId === item.id ? " active" : "");
      var meta = document.createElement("div");
      meta.className = "kb-block-meta";
      meta.textContent = "((" + item.id + "))  ·  " + (item.locator || "块 " + item.block);
      card.appendChild(meta);
      // v2.1.4：检索结果附「为什么命中」——命中词 / 相关度 / 匹配方式。
      if (item.match_mode) {
        var why = document.createElement("div");
        why.className = "kb-why";
        var terms = (item.matched_terms || []).join("、");
        var modeTxt = item.match_mode === "trigram"
          ? tr("全文索引") : tr("模糊匹配");
        why.textContent = tr("命中") + " " + terms
          + " · " + tr("相关度") + " " + (item.score != null ? item.score.toFixed(2) : "—")
          + " · " + modeTxt;
        card.appendChild(why);
      }
      var body = document.createElement("div");
      body.className = "kb-block-body";
      kbHighlight(body, kbTextOf(item), kw, item.highlights);
      card.appendChild(body);
      card.addEventListener("click", function () {
        kbView.activeId = item.id;
        renderKbBlocks();
        renderKbSource();
      });
      el.kbBlocks.appendChild(card);
    });
    if (!shown.length) {
      var empty = document.createElement("div");
      empty.className = "hint";
      empty.textContent = "没有可显示的块。";
      el.kbBlocks.appendChild(empty);
    }
  }

  function renderKbSource() {
    if (!el.kbSource) return;
    el.kbSource.textContent = "";
    var item = null;
    for (var i = 0; i < kbView.items.length; i += 1) {
      if (kbView.items[i].id === kbView.activeId) { item = kbView.items[i]; break; }
    }
    if (!item) {
      var hint = document.createElement("div");
      hint.className = "hint";
      hint.textContent = "选中块后显示来源信息";
      el.kbSource.appendChild(hint);
      return;
    }
    var head = document.createElement("div");
    head.className = "kb-tree-head";
    head.textContent = "来源溯源";
    el.kbSource.appendChild(head);
    [["块锚点", item.id], ["定位", item.locator], ["文档", item.doc_id],
     ["来源文件", item.source_file], ["sha256", item.sha256]
    ].forEach(function (pair) {
      var row = document.createElement("div");
      row.className = "kb-source-row";
      var k = document.createElement("span");
      k.className = "kb-source-key";
      k.textContent = pair[0];
      var v = document.createElement("span");
      v.className = "kb-source-val";
      v.textContent = pair[1] || "—";
      v.title = pair[1] || "";
      row.appendChild(k); row.appendChild(v);
      el.kbSource.appendChild(row);
    });
    // S9：回跳原文位置；v1.3.10：传 open=true 让后端直接打开原文文件。
    var jump = document.createElement("button");
    jump.className = "link-btn";
    jump.type = "button";
    jump.textContent = "回跳原文";
    jump.addEventListener("click", function () {
      api("/api/kb/open-source", { id: item.id, open: true }, 10000).then(function (j) {
        if (!j || !j.ok) { showError("回跳失败：" + ((j && j.error) || "未知错误")); return; }
        showNotice(j.opened
          ? "已打开原文：" + (j.source_file || j.locator || "")
          : "原文位置：" + (j.source_file || j.locator || "已定位"));
      }).catch(function (err) { showError("回跳失败：" + (err.message || err)); });
    });
    el.kbSource.appendChild(jump);

    // v1.7.0（借鉴思源反向引用）：列出「同源块」——与当前块同属一个 doc_id 的其他块，
    // 点选即在块视图聚焦，形成块 ↔ 来源 ↔ 同文档其他块 的闭环。纯前端，零后端改动。
    var siblings = kbView.items.filter(function (it) {
      return it.id !== item.id && it.doc_id === item.doc_id;
    });
    var relHead = document.createElement("div");
    relHead.className = "kb-rel-head";
    relHead.textContent = tr("同源块") + " · " + siblings.length;
    el.kbSource.appendChild(relHead);
    if (!siblings.length) {
      var none = document.createElement("div");
      none.className = "hint";
      none.textContent = tr("本文暂无其他块");
      el.kbSource.appendChild(none);
    } else {
      var shown = siblings.slice(0, 20);
      shown.forEach(function (sib) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "kb-rel-item";
        var sibText = kbTextOf(sib).replace(/\s+/g, " ").slice(0, 40);
        btn.textContent = "((" + sib.id + ")) " + (sibText || sib.locator || "块");
        btn.title = (sib.locator || "") + "\n" + kbTextOf(sib).slice(0, 200);
        btn.addEventListener("click", function () {
          kbView.activeId = sib.id;
          renderKbBlocks();
          renderKbSource();
        });
        el.kbSource.appendChild(btn);
      });
      if (siblings.length > shown.length) {
        var more = document.createElement("div");
        more.className = "hint";
        more.textContent = "…" + tr("另有") + " " + (siblings.length - shown.length) + " " + tr("块，可用检索定位");
        el.kbSource.appendChild(more);
      }
    }

    // v2.2.0：跨文档引用反链——「这段话被哪些其它文档引用过」。
    // 数据随 /api/kb/browse 一并返回（item.cited_by），前端不再另发请求：
    // 守住 test_v164_i18n 的「本轮不引入新 API 路径」守护。
    var cited = item.cited_by || [];
    var blHead = document.createElement("div");
    // 用独立 class：kb-rel-head 是「同源块」专用语义（测试按该 class 计数），
    // 反链复用会污染既有断言。
    blHead.className = "kb-backlink-head";
    blHead.textContent = tr("跨文档引用") + " · " + cited.length;
    el.kbSource.appendChild(blHead);
    if (!cited.length) {
      var blNone = document.createElement("div");
      blNone.className = "hint";
      blNone.textContent = tr("暂无其它文档引用此块");
      el.kbSource.appendChild(blNone);
    } else {
      cited.slice(0, 20).forEach(function (it) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "kb-backlink-item";
        btn.textContent = "(" + (it.doc_id || "") + "#" + (it.block || "") + ") " +
                          (it.snippet || it.locator || "");
        btn.title = (it.source_file || "") + "\n" + (it.snippet || "");
        btn.addEventListener("click", function () {
          kbView.activeId = it.id;
          renderKbBlocks();
          renderKbSource();
        });
        el.kbSource.appendChild(btn);
      });
    }
  }

  function renderKbThreeCol(items, docs, mode) {
    kbView.items = items || [];
    kbView.docs = docs || [];
    kbView.mode = mode || "browse";
    if (el.kbResults) el.kbResults.dataset.results = JSON.stringify(kbView.items);
    if (!kbView.docs.some(function (d) { return d.doc_id === kbView.activeDoc; })) {
      kbView.activeDoc = kbView.docs.length ? kbView.docs[0].doc_id : "";
    }
    if (!kbView.items.some(function (i) { return i.id === kbView.activeId; })) {
      kbView.activeId = kbView.items.length ? kbView.items[0].id : "";
    }
    renderKbTree(); renderKbBlocks(); renderKbSource();
  }

  function loadKbBrowse() {
    if (!el.kbResults) return;
    api("/api/kb/browse?limit=200", undefined, 15000).then(function (r) {
      if (!r || !r.ok) {
        el.kbDocTree.textContent = "浏览失败：" + ((r && r.error) || "未知错误");
        return;
      }
      renderKbThreeCol(r.results, r.docs, "browse");
    }).catch(function (err) {
      if (el.kbDocTree) el.kbDocTree.textContent = "浏览失败：" + (err.message || err);
    });
  }

  // v1.8.4：思源式左侧文档目录——点开折叠区才加载，数据复用 /api/kb/browse。
  // 显示的是文档标题（source_file basename 去掉 .refine.md/.md），提纯目录本次不处理。
  var sideKbLoading = false, sideKbLoaded = false;
  function loadSideKbTree() {
    var list = document.getElementById("sideKbList");
    if (!list || sideKbLoading || sideKbLoaded) return;
    sideKbLoading = true;
    api("/api/kb/browse?limit=200", undefined, 15000).then(function (r) {
      sideKbLoading = false;
      if (!r || !r.ok) {
        list.textContent = "载入失败；稍后再点开重试";
        return;
      }
      var docs = (r.docs || []).slice();
      list.textContent = "";
      sideKbLoaded = true;
      if (!docs.length) {
        var empty = document.createElement("div");
        empty.className = "side-kb-empty";
        empty.textContent = "知识库为空";
        list.appendChild(empty);
        return;
      }
      docs.forEach(function (doc) {
        var raw = String(doc.source_file || doc.doc_id);
        var name = raw.split(/[\\/]/).pop()
                      .replace(/\.refine\.md$/i, "").replace(/\.md$/i, "");
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "side-kb-item";
        btn.setAttribute("data-doc-id", doc.doc_id);
        btn.setAttribute("data-full", name);
        btn.title = name;
        var title = document.createElement("span");
        title.className = "side-kb-title";
        title.textContent = name;
        btn.appendChild(title);
        btn.addEventListener("click", function () {
          kbView.activeDoc = doc.doc_id;
          var nodes = document.querySelectorAll(".side-kb-item");
          for (var i = 0; i < nodes.length; i += 1) {
            nodes[i].classList.toggle("active", nodes[i] === btn);
          }
          activatePage("kb");
        });
        list.appendChild(btn);
      });
    }).catch(function (err) {
      sideKbLoading = false;
      list.textContent = "载入失败：" + (err && err.message || err);
    });
  }

  function doKbQuery() {
    var q = (el.kbQuery && el.kbQuery.value || "").trim();
    if (!q) { showError("请输入检索关键词"); return; }
    if (!el.kbResults) return;
    el.kbBlocks.textContent = "检索中…";
    api("/api/kb/query", { q: q }, 30000).then(function (r) {
      if (!r || !r.ok) { el.kbBlocks.textContent = "检索失败：" + ((r && r.error) || "未知错误"); return; }
      if (!r.results || !r.results.length) {
        renderKbThreeCol([], [], "query");
        el.kbBlocks.textContent = "没有匹配的块。点「浏览全部」回到完整视图。";
        return;
      }
      var docs = {};
      r.results.forEach(function (it) {
        var d = docs[it.doc_id] || (docs[it.doc_id] = { doc_id: it.doc_id, blocks: 0, source_file: it.source_file });
        d.blocks += 1;
      });
      kbView.activeDoc = "";
      renderKbThreeCol(r.results, Object.keys(docs).map(function (k) { return docs[k]; }), "query");
    }).catch(function (err) { el.kbBlocks.textContent = "检索失败：" + (err.message || err); });
  }

  // ------------------------------------------------------------------ //
  // v1.3.10：知识库维护——重建索引 / 清空条目
  // S9 风险登记 R3 明确承诺的缓解措施（提供「重建索引」与手动清理入口），
  // 此前**完全没有落地**：条目只增不减、索引损坏后检索静默漏条目且无自愈手段。
  // ------------------------------------------------------------------ //
  var kbResetArmed = false;
  var kbResetTimer = null;

  function doKbRebuild() {
    if (el.kbMaintStatus) el.kbMaintStatus.textContent = "重建中…";
    api("/api/kb/rebuild", {}, 30000).then(function (r) {
      if (!r || !r.ok) {
        var why = (r && r.error) || "未知错误";
        if (el.kbMaintStatus) el.kbMaintStatus.textContent = "重建失败：" + why;
        showError("重建索引失败：" + why);
        return;
      }
      if (el.kbMaintStatus) el.kbMaintStatus.textContent = "索引已重建（" + (r.indexed || 0) + " 条）";
      showNotice("索引已重建：" + (r.indexed || 0) + " 条");
      loadKbStatus();
    }).catch(function (err) {
      if (el.kbMaintStatus) el.kbMaintStatus.textContent = "重建失败";
      showError("重建索引失败：" + (err.message || err));
    });
  }

  function doKbReset() {
    // 破坏性且**不可撤销**（只清条目，不删知识库目录），走两段式确认：
    // 第一次点击只「上膛」（按钮换文案），第二次点击才真执行。
    // 不用 window.confirm：Electron 的同步弹窗会阻塞渲染进程，
    // 且与项目既有的 toast / notice 交互风格不一致。
    if (!kbResetArmed) {
      kbResetArmed = true;
      if (el.btnKbReset) el.btnKbReset.textContent = "再点一次确认清空";
      if (el.kbMaintStatus) el.kbMaintStatus.textContent = "请再次点击确认（5 秒内有效）";
      if (kbResetTimer) clearTimeout(kbResetTimer);
      kbResetTimer = setTimeout(function () {
        kbResetArmed = false;
        if (el.btnKbReset) el.btnKbReset.textContent = "清空条目";
        if (el.kbMaintStatus) el.kbMaintStatus.textContent = "";
      }, 5000);
      return;
    }
    kbResetArmed = false;
    if (kbResetTimer) clearTimeout(kbResetTimer);
    if (el.btnKbReset) el.btnKbReset.textContent = "清空条目";
    if (el.kbMaintStatus) el.kbMaintStatus.textContent = "清空中…";
    api("/api/kb/reset", {}, 30000).then(function (r) {
      if (!r || !r.ok) {
        var why = (r && r.error) || "未知错误";
        if (el.kbMaintStatus) el.kbMaintStatus.textContent = "清空失败：" + why;
        showError("清空失败：" + why);
        return;
      }
      if (el.kbMaintStatus) el.kbMaintStatus.textContent = "已清空";
      showNotice("知识库条目已清空");
      loadKbStatus();
    }).catch(function (err) {
      if (el.kbMaintStatus) el.kbMaintStatus.textContent = "清空失败";
      showError("清空失败：" + (err.message || err));
    });
  }

  function bindKbEvents() {
    if (el.btnKbRefresh) el.btnKbRefresh.addEventListener("click", loadKbStatus);
    if (el.btnKbIngest) el.btnKbIngest.addEventListener("click", doKbIngest);
    // v1.3.10：知识库维护入口
    if (el.btnKbRebuild) el.btnKbRebuild.addEventListener("click", doKbRebuild);
    if (el.btnKbReset) el.btnKbReset.addEventListener("click", doKbReset);
    // S12a：订阅博主/频道
    if (el.btnSubAdd) el.btnSubAdd.addEventListener("click", doSubAdd);
    if (el.btnSubRefresh) el.btnSubRefresh.addEventListener("click", loadSubList);
    if (el.btnSubSyncAll) el.btnSubSyncAll.addEventListener("click", function () { doSubSync([]); });
    if (el.btnSubCancel) el.btnSubCancel.addEventListener("click", function () {
      api("/api/sub/cancel", {}, 10000).then(function () {
        if (el.subStatus) el.subStatus.textContent = "正在取消…";
      });
    });
    // 订阅列表内的行内按钮（事件委托）
    if (el.subList) el.subList.addEventListener("click", function (ev) {
      var t = ev.target;
      if (!t || !t.getAttribute) return;
      var syncId = t.getAttribute("data-sub-sync");
      var delId = t.getAttribute("data-sub-del");
      var toggleId = t.getAttribute("data-sub-toggle");
      if (syncId) { doSubSync([syncId]); return; }
      if (delId) {
        api("/api/sub/remove", { id: delId }, 10000).then(function (r) {
          if (!r || !r.ok) { showError("删除失败：" + ((r && r.error) || "未知")); return; }
          showNotice("订阅已删除"); loadSubList();
        });
        return;
      }
      if (toggleId) {
        api("/api/sub/enabled", { id: toggleId, enabled: t.getAttribute("data-on") === "1" }, 10000)
          .then(function (r) {
            if (!r || !r.ok) { showError("操作失败：" + ((r && r.error) || "未知")); return; }
            loadSubList();
          });
      }
    });
    if (el.btnKbQuery) el.btnKbQuery.addEventListener("click", doKbQuery);
    if (el.btnKbBrowse) el.btnKbBrowse.addEventListener("click", function () {
      if (el.kbQuery) el.kbQuery.value = "";
      loadKbBrowse();
    });
    if (el.kbQuery) el.kbQuery.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); doKbQuery(); }
    });
  }

  // S2a：逐条回显成功 / 失败原因，绝不把「部分成功」说成「全部完成」。
  function doWordEnhance() {
    var inputs = currentInputs();
    if (!inputs.length) {
      var v = el.inputPath.value.trim();
      if (v) inputs = [v];
    }
    inputs = inputs.filter(function (p) { return /\.(docx|doc)$/i.test(p); });
    if (!inputs.length) { showError("请先选择 .docx / .doc 文件"); return; }
    var outdir = (summary && summary.outdir) || lastDoneOutdir ||
                 el.outPath.value.trim();
    if (!outdir) { showError("请先指定输出目录"); return; }
    if (running || previewing) { showNotice("正在处理，请稍候…"); return; }
    var btn = el.btnWordEnhance;
    var old = btn.textContent;
    btn.disabled = true;
    btn.textContent = "解析中…";
    clearBar();
    api("/api/word/enhance", { inputs: inputs, outdir: outdir }, 120000)
      .then(function (r) {
        if (!r.ok) {
          var detail = (r.results || []).filter(function (x) { return !x.ok; })
            .map(function (x) { return x.name + "：" + x.error; }).join("；");
          throw new Error((r.error || "Word 输入增强失败") +
                          (detail ? "（" + detail + "）" : ""));
        }
        var msg = "已生成 " + r.success + " 份增强 .md：" + r.derived_dir;
        if (r.failed) msg += "；另有 " + r.failed + " 项未处理（见产物清单）";
        showNotice(msg + " · " + nowHMS());
      }).catch(function (err) {
        showError(err.message || String(err));
      }).finally(function () {
        btn.textContent = old;
        updateFeatureButtons();
      });
  }

  // S2b：把 MERGED.md / 所选 .md 导出为独立 .docx，逐条回显失败原因。
  function doWordExport() {
    var inputs = currentInputs().filter(function (p) {
      return /\.(md|markdown)$/i.test(p);
    });
    var outdir = (summary && summary.outdir) || lastDoneOutdir ||
                 el.outPath.value.trim();
    if (!outdir) { showError("请先指定输出目录"); return; }
    if (running || previewing) { showNotice("正在处理，请稍候…"); return; }
    var btn = el.btnExportDocx;
    var old = btn.textContent;
    btn.disabled = true;
    btn.textContent = "导出中…";
    clearBar();
    api("/api/word/export", { inputs: inputs, outdir: outdir }, 120000)
      .then(function (r) {
        if (!r.ok) {
          var detail = (r.results || []).filter(function (x) { return !x.ok; })
            .map(function (x) { return x.name + "：" + x.error; }).join("；");
          throw new Error((r.error || "Word 导出失败") +
                          (detail ? "（" + detail + "）" : ""));
        }
        var msg = "已生成 " + r.success + " 份 .docx：" + r.derived_dir;
        if (r.failed) msg += "；另有 " + r.failed + " 项未处理（见产物清单）";
        showNotice(msg + " · " + nowHMS());
      }).catch(function (err) {
        showError(err.message || String(err));
      }).finally(function () {
        btn.textContent = old;
        updateFeatureButtons();
      });
  }

  // S3：长任务同步请求 + 独立进度轮询；「取消转写」会终止本机 whisper 进程树。
  function doAudioTranscribe() {
    var inputs = currentInputs().filter(function (p) {
      return AUDIO_EXT_RE.test(p);
    });
    if (!inputs.length) {
      var v = (el.inputPath && el.inputPath.value || "").trim();
      if (v && AUDIO_EXT_RE.test(v)) inputs = [v];
    }
    if (!inputs.length) { showError("请先选择音频文件（mp3 / wav / m4a / flac 等）"); return; }
    var outdir = (summary && summary.outdir) || lastDoneOutdir ||
                 (el.outPath && el.outPath.value || "").trim();
    if (!outdir) { showError("请先指定输出目录"); return; }
    if (running || previewing) { showNotice("正在处理，请稍候…"); return; }
    var btn = el.btnAudioTranscribe;
    var cancelBtn = el.btnAudioCancel;
    var old = btn.textContent;
    btn.disabled = true;
    btn.textContent = "转写中…";
    cancelBtn.hidden = false;
    cancelBtn.disabled = false;
    clearBar();
    var since = 0;
    var timer = window.setInterval(function () {
      api("/api/audio/status?since=" + since, undefined, 5000).then(function (s) {
        if (!s) return;
        if (s.next) since = s.next;
        var evs = s.events || [];
        if (evs.length) showNotice(evs[evs.length - 1].text + " · " + nowHMS());
      }).catch(function () { /* 进度轮询失败不打断转写 */ });
    }, 800);
    api("/api/audio/transcribe", { inputs: inputs, outdir: outdir }, 900000)
      .then(function (r) {
        if (!r.ok) {
          var detail = (r.results || []).filter(function (x) { return !x.ok; })
            .map(function (x) { return x.name + "：" + x.error; }).join("；");
          throw new Error((r.error || "音频转写失败") +
                          (detail ? "（" + detail + "）" : ""));
        }
        var msg = "已生成 " + r.success + " 份带时间戳的 .md：" + r.derived_dir;
        if (r.failed) msg += "；另有 " + r.failed + " 项未处理（见产物清单）";
        if (r.cancelled) msg = "转写已取消：" + (r.error || "");
        showNotice(msg + " · " + nowHMS());
      }).catch(function (err) {
        showError(err.message || String(err));
      }).finally(function () {
        window.clearInterval(timer);
        cancelBtn.hidden = true;
        btn.textContent = old;
        updateFeatureButtons();
      });
  }

  function doAudioCancel() {
    api("/api/audio/cancel", {}, 5000).then(function (r) {
      if (!r.ok) showError(r.error || "取消失败");
      else showNotice("已请求取消转写（会终止本机工具进程） · " + nowHMS());
    }).catch(function (err) {
      showError(err.message || String(err));
    });
  }

  // S4：独立 video handler 的长任务；绝不复用 /api/audio/* 端点。
  function doVideoTranscribe() {
    var inputs = currentInputs().filter(function (p) {
      return VIDEO_EXT_RE.test(p);
    });
    if (!inputs.length) {
      var v = (el.inputPath && el.inputPath.value || "").trim();
      if (v && VIDEO_EXT_RE.test(v)) inputs = [v];
    }
    if (!inputs.length) { showError("请先选择视频文件（mp4 / mov / mkv / avi / webm 等）"); return; }
    var outdir = (summary && summary.outdir) || lastDoneOutdir ||
                 (el.outPath && el.outPath.value || "").trim();
    if (!outdir) { showError("请先指定输出目录"); return; }
    if (running || previewing) { showNotice("正在处理，请稍候…"); return; }
    var btn = el.btnVideoTranscribe;
    var cancelBtn = el.btnVideoCancel;
    var old = btn.textContent;
    btn.disabled = true;
    btn.textContent = "提取中…";
    cancelBtn.hidden = false;
    cancelBtn.disabled = false;
    clearBar();
    var since = 0;
    var timer = window.setInterval(function () {
      api("/api/video/status?since=" + since, undefined, 5000).then(function (s) {
        if (!s) return;
        if (s.next) since = s.next;
        var evs = s.events || [];
        if (evs.length) showNotice(evs[evs.length - 1].text + " · " + nowHMS());
      }).catch(function () { /* 进度轮询失败不打断提取 */ });
    }, 800);
    api("/api/video/transcribe", { inputs: inputs, outdir: outdir }, 1800000)
      .then(function (r) {
        if (!r.ok) {
          var detail = (r.results || []).filter(function (x) { return !x.ok; })
            .map(function (x) { return x.name + "：" + x.error; }).join("；");
          throw new Error((r.error || "视频提取失败") +
                          (detail ? "（" + detail + "）" : ""));
        }
        var msg = "已生成 " + r.success + " 份三区块 .md：" + r.derived_dir;
        if (r.failed) msg += "；另有 " + r.failed + " 项未处理（见产物清单）";
        if (r.cancelled) msg = "提取已取消：" + (r.error || "");
        showNotice(msg + " · " + nowHMS());
      }).catch(function (err) {
        showError(err.message || String(err));
      }).finally(function () {
        window.clearInterval(timer);
        cancelBtn.hidden = true;
        btn.textContent = old;
        updateFeatureButtons();
      });
  }

  function doVideoCancel() {
    api("/api/video/cancel", {}, 5000).then(function (r) {
      if (!r.ok) showError(r.error || "取消失败");
      else showNotice("已请求取消提取（会终止本机工具进程树） · " + nowHMS());
    }).catch(function (err) {
      showError(err.message || String(err));
    });
  }

  /* ------------------------------ S5：视频链接 → .md ------------------------------ */
  var linkPolling = null;
  var linkSince = 0;

  function linkList() {
    return (el.linkUrls && el.linkUrls.value || "").split(/\r?\n/)
      .map(function (s) { return s.trim(); }).filter(Boolean);
  }

  function doLinkInspect() {
    var urls = linkList();
    if (!urls.length) { showError("请先填写链接"); return; }
    if (el.linkStatus) el.linkStatus.textContent = "预检中…";
    // 只预检第一条（逐条预检在任务启动时统一做）
    api("/api/link/inspect", { url: urls[0] }, 15000).then(function (r) {
      if (!r || !r.ok) {
        if (el.linkStatus) el.linkStatus.textContent = "预检未通过：" +
          (((r || {}).check || {}).error || (r && r.error) || "未知");
        return;
      }
      var c = r.check || {};
      if (el.linkStatus) el.linkStatus.textContent =
        "预检通过：" + (c.host || "") +
        "（IP " + ((c.ips || []).join(", ") || "—") + "）";
    }).catch(function (err) {
      if (el.linkStatus) el.linkStatus.textContent = "预检失败：" + (err.message || err);
    });
  }

  function doLinkRun() {
    var urls = linkList();
    if (!urls.length) { showError("请先填写链接"); return; }
    var out = (el.outPath && el.outPath.value || "").trim();
    if (!out) { showError("请先填写输出目录"); return; }
    if (el.btnLinkRun) { el.btnLinkRun.disabled = true; el.btnLinkRun.textContent = "启动中…"; }
    if (el.btnLinkCancel) el.btnLinkCancel.hidden = false;
    clearBar();
    api("/api/media/run", {
      urls: urls, outdir: out,
      cookie_file: (el.linkCookie && el.linkCookie.value || "").trim()
    }, 15000).then(function (r) {
      if (!r || !r.ok) {
        showError((r && r.error) || "链接提取启动失败");
        updateFeatureButtons();
        return;
      }
      linkSince = 0;
      showNotice("链接提取已启动（共 " + (r.total || urls.length) + " 条） · " + nowHMS());
      startLinkPolling();
    }).catch(function (err) {
      showError(err.message || String(err));
      updateFeatureButtons();
    });
  }

  function doLinkCancel() {
    api("/api/media/cancel", {}, 5000).then(function (r) {
      if (!r.ok) showError(r.error || "取消失败");
      else showNotice("已请求取消链接提取（会清理临时下载） · " + nowHMS());
    }).catch(function (err) { showError(err.message || String(err)); });
  }

  function startLinkPolling() {
    if (linkPolling) clearTimeout(linkPolling);
    var poll = function () {
      api("/api/media/status?since=" + linkSince, undefined, 10000).then(function (s) {
        if (!s) return;
        if (typeof s.next === "number") linkSince = s.next;
        (s.events || []).forEach(function (ev) {
          if (el.linkStatus) el.linkStatus.textContent = ev.text || "";
        });
        if (s.running) {
          linkPolling = setTimeout(poll, 1000);
        } else {
          linkPolling = null;
          if (el.btnLinkCancel) el.btnLinkCancel.hidden = true;
          updateFeatureButtons();
          if (s.state === "done") {
            showNotice("链接提取完成：成功 " + (s.success || 0) +
              " / 失败 " + (s.failed || 0) + " · " + nowHMS());
          } else if (s.state === "failed") {
            showError(s.error || "链接提取失败");
          } else if (s.state === "cancelled") {
            showNotice("链接提取已取消 · " + nowHMS());
          }
        }
      }).catch(function () {
        linkPolling = setTimeout(poll, 2000);
      });
    };
    poll();
  }

  /* ------------------------------ Tabs ------------------------------ */
  /* v1.6.2 统一提取台：来源切换只切换面板显示，不做任何 API 调用、
     不改任务状态、不移动输入 —— 音频/视频的文件输入沿用首页 inputPath，
     与文档提取共用同一份已识别清单（hasAudioInput/hasVideoInput 读的就是它）。 */
  function switchExtractSource(source) {
    var tabs = document.querySelectorAll("[data-extract-tab]");
    for (var i = 0; i < tabs.length; i += 1) {
      tabs[i].classList.toggle("active", tabs[i].getAttribute("data-extract-tab") === source);
    }
    var panels = document.querySelectorAll("[data-extract-panel]");
    for (var j = 0; j < panels.length; j += 1) {
      panels[j].hidden = panels[j].getAttribute("data-extract-panel") !== source;
    }
    // 切到某来源时刷新一次工具能力，保证「未启用」按钮状态是当前真实值
    if (source === "audio" || source === "video") loadTools();
    if (source === "sub") { loadSubList(); loadSubSchedStatus(); }
  }

  function switchVideoSub(mode) {
    var tabs = document.querySelectorAll("[data-video-sub]");
    for (var i = 0; i < tabs.length; i += 1) {
      tabs[i].classList.toggle("active", tabs[i].getAttribute("data-video-sub") === mode);
    }
    var panels = document.querySelectorAll("[data-video-subpanel]");
    for (var j = 0; j < panels.length; j += 1) {
      panels[j].hidden = panels[j].getAttribute("data-video-subpanel") !== mode;
    }
    if (mode === "link") updateFeatureButtons();
  }

  function bindExtractSourceTabs() {
    var srcTabs = document.querySelectorAll("[data-extract-tab]");
    for (var i = 0; i < srcTabs.length; i += 1) {
      srcTabs[i].addEventListener("click", function () {
        switchExtractSource(this.getAttribute("data-extract-tab"));
      });
    }
    var vTabs = document.querySelectorAll("[data-video-sub]");
    for (var j = 0; j < vTabs.length; j += 1) {
      vTabs[j].addEventListener("click", function () {
        switchVideoSub(this.getAttribute("data-video-sub"));
      });
    }
  }

  function activateTab(name) {
    // v1.6.2：只切结果区 tab，不碰统一提取台的来源 tab（二者都带 .tab 类）
    var tabs = document.querySelectorAll(".tab[data-tab]");
    for (var i = 0; i < tabs.length; i += 1) {
      tabs[i].classList.toggle("active", tabs[i].getAttribute("data-tab") === name);
    }
    var panels = document.querySelectorAll(".panel");
    for (var j = 0; j < panels.length; j += 1) {
      panels[j].classList.toggle("active", panels[j].id === "tab-" + name);
    }
    if (name === "log") {
      el.logBox.scrollTop = el.logBox.scrollHeight;
    }
  }

  /* ------------------------------ 初始化 ------------------------------ */
  function init() {
    // 页面初始化一律从干净状态起步，避免残留状态位把控件锁死。
    running = false;
    previewing = false;
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    el.outPath.value = defaultOutdir();
    // 记住上次用过的输出目录（服务端状态优先，见下面的 /api/state 处理）
    var savedOut = lsGet(LS_OUTDIR);
    if (savedOut) el.outPath.value = savedOut;
    var tabs = document.querySelectorAll(".tab[data-tab]");
    for (var i = 0; i < tabs.length; i += 1) {
      tabs[i].addEventListener("click", function () {
        activateTab(this.getAttribute("data-tab"));
      });
    }
    // v1.6.2：统一提取台——四类来源 tab + 视频子切换（纯展示层，不碰任务状态）
    bindExtractSourceTabs();
    applyLang("zh");  // 默认中文；后端设置返回后由 applySettings 覆盖
    syncShellTitle();
    initShellMenu();

    el.btnPreview.addEventListener("click", function () { doPreview(); });
    // v0.4.9：清单标题栏的「预览分流」只对勾选文件生效；未识别任何文件时回退全量。
    el.btnPreviewInline.addEventListener("click", function () {
      if (!fileItems.length) { doPreview(); return; }
      var picked = checkedFilePaths();
      if (!picked.length) { showNotice("请先勾选要预览的文件"); return; }
      doPreview(picked);
    });
    // 显式忽略事件对象：doRun(opts) 的 opts 是业务参数，不能被 MouseEvent 混入
    el.btnRun.addEventListener("click", function () { doRun(); });
    // v1.5.0：一键流水线（提取 → 提纯 → 入库）
    if (el.btnRunAndIngest) el.btnRunAndIngest.addEventListener("click", doRunAndIngest);
    el.btnCancel.addEventListener("click", doCancel);
    el.btnOpenMerged.addEventListener("click", function () { openMerged(); });
    if (el.btnDoneOpenMerged) el.btnDoneOpenMerged.addEventListener("click", function () { openMerged(); });
    el.btnBrowseOut.addEventListener("click", browseOutput);
    el.btnPickFiles.addEventListener("click", pickFiles);
    bindKbEvents();
    bindReviseSync();
    bindArtifacts();
    bindHistory();
    el.btnSummarize.addEventListener("click", doSummarize);
    el.btnExportDocx.addEventListener("click", doWordExport);
    el.btnWordEnhance.addEventListener("click", doWordEnhance);
    el.btnAudioTranscribe.addEventListener("click", doAudioTranscribe);
    el.btnAudioCancel.addEventListener("click", doAudioCancel);
    el.btnVideoTranscribe.addEventListener("click", doVideoTranscribe);
    el.btnVideoCancel.addEventListener("click", doVideoCancel);
    // S5：链接提取
    if (el.linkUrls) el.linkUrls.addEventListener("input", updateFeatureButtons);
    if (el.btnLinkRun) el.btnLinkRun.addEventListener("click", doLinkRun);
    if (el.btnLinkInspect) el.btnLinkInspect.addEventListener("click", doLinkInspect);
    if (el.btnLinkCancel) el.btnLinkCancel.addEventListener("click", doLinkCancel);
    if (el.btnToggleFiles) el.btnToggleFiles.addEventListener("click", function () {
      var willHide = !el.fileList.hidden;
      el.fileList.hidden = willHide;
      el.btnToggleFiles.textContent = willHide ? "展开" : "收起";
    });
    // v0.4.9：全选框联动
    if (el.fileCheckAll) {
      el.fileCheckAll.addEventListener("change", function () {
        setAllChecked(el.fileCheckAll.checked);
        el.fileCheckAll.indeterminate = false;
      });
    }
    setupDropZone();
    el.inputPath.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { e.preventDefault(); doPreview(); }
    });
    el.inputPath.addEventListener("input", function () {
      el.inputMeta.textContent = "未选择输入";
      el.inputMeta.classList.remove("filled");
      sel.inputs = [];
      clearFileList();
      rememberPaths();
    });
    el.outPath.addEventListener("input", rememberPaths);
    el.outPath.addEventListener("change", refreshMergedButton);

    // 原生菜单「帮助 → 关于精核」通知：切到应用内关于页（v2.0.2 整页展示），
    // 与「功能 → 设置」走同一套 activatePage，不再是弹窗或 Electron 原生面板。
    if (window.desktopMenu && typeof window.desktopMenu.onNavigate === "function") {
      window.desktopMenu.onNavigate(function (page) {
        if (page) activatePage(page);
      });
    }

    // 左侧导航：页面切换（单击）+ 折叠/展开（双击任意导航项）
    // 用户裁决 2026-11-23：取消顶部横杠按钮，改为双击导航项折叠/展开。
    // 单击仍切页、双击仍会顺带切页（已确认接受），折叠切换是额外的 dblclick 行为。
    var navItems = document.querySelectorAll(".nav-item");
    for (var n = 0; n < navItems.length; n += 1) {
      navItems[n].addEventListener("click", function () {
        activatePage(this.getAttribute("data-page"));
      });
      navItems[n].addEventListener("dblclick", function () {
        setNavCollapsed(!el.appShell.classList.contains("nav-collapsed"));
      });
    }
    // v1.8.4：左侧文档目录折叠区——第一次点开才请求数据，之后只切换显隐。
    var sideKbToggle = document.getElementById("sideKbToggle");
    if (sideKbToggle) {
      sideKbToggle.addEventListener("click", function () {
        var list = document.getElementById("sideKbList");
        if (!list) return;
        var opening = list.hidden;
        list.hidden = !opening;
        sideKbToggle.setAttribute("aria-expanded", opening ? "true" : "false");
        if (opening) loadSideKbTree();
      });
    }
    // v2.0.0：页眉「功能」下拉开合。菜单项本身用 data-goto，走下面统一的
    // 跨页跳转绑定，无需重复接线；点击后收起菜单。点击外部 / Esc 也收起。
    if (el.btnHeaderMenu && el.headerMenuPop) {
      el.btnHeaderMenu.addEventListener("click", function (e) {
        e.stopPropagation();
        var opening = el.headerMenuPop.hidden;
        el.headerMenuPop.hidden = !opening;
        el.btnHeaderMenu.setAttribute("aria-expanded", opening ? "true" : "false");
      });
      var menuItems = el.headerMenuPop.querySelectorAll("[data-goto]");
      for (var mi = 0; mi < menuItems.length; mi += 1) {
        menuItems[mi].addEventListener("click", function () {
          el.headerMenuPop.hidden = true;
          el.btnHeaderMenu.setAttribute("aria-expanded", "false");
        });
      }
      document.addEventListener("click", function (e) {
        if (el.headerMenuPop.hidden) return;
        if (!el.headerMenuPop.contains(e.target) && e.target !== el.btnHeaderMenu) {
          el.headerMenuPop.hidden = true;
          el.btnHeaderMenu.setAttribute("aria-expanded", "false");
        }
      });
    }

    // S14：流程指引卡片的跨页跳转
    // v1.7.1：首页流程指引条也走这套机制（data-goto），新增元素自动被覆盖。
    // v2.0.0：页眉功能菜单项（精读/修订/设置）同样复用此绑定。
    var gotoBtns = document.querySelectorAll("[data-goto]");
    for (var gi = 0; gi < gotoBtns.length; gi += 1) {
      gotoBtns[gi].addEventListener("click", function () {
        activatePage(this.getAttribute("data-goto"));
      });
    }
    // S7d：精读 / 修订 / 后端配置
    if (el.btnSaveBackend) el.btnSaveBackend.addEventListener("click", function () { saveBackendCfg(false); });
    if (el.btnProbeBackend) el.btnProbeBackend.addEventListener("click", function () { saveBackendCfg(true); });
    if (el.beMode) el.beMode.addEventListener("change", function () { applyBackendMode(); });
    if (el.btnPickRefine) el.btnPickRefine.addEventListener("click", function () { pickRefineSource(false); });
    if (el.btnPickRevise) el.btnPickRevise.addEventListener("click", function () { pickRefineSource(true); });
    if (el.btnStartRefine) el.btnStartRefine.addEventListener("click", function () {
      var path = (el.refineSource && el.refineSource.value || "").trim();
      if (!path) { showError("请先选择已转换的 md 文件"); return; }
      var model = (el.refineModel && el.refineModel.value || "").trim();
      // v1.0.7：补传 outdir —— 此前唯二漏传，导致产物嵌进冻结盘
      // （out/md/derived/，修订再套一层 derived/derived/）
      var refineOut = (el.outPath && el.outPath.value || lastDoneOutdir || "").trim();
      api("/api/refine/start", { path: path, model: model, outdir: refineOut }, 15000).then(function (r) {
        if (!r || !r.ok) { showError("精读启动失败：" + ((r && r.error) || "未知")); return; }
        el.btnStartRefine.disabled = true;
        startRefinePolling(false);
      }).catch(function (err) { showError(err.message || err); });
    });
    if (el.btnStartRevise) el.btnStartRevise.addEventListener("click", function () {
      var path = (el.reviseSource && el.reviseSource.value || "").trim();
      if (!path) { showError("请先选择精读产物 .refine.md"); return; }
      var instruction = (el.reviseInstruction && el.reviseInstruction.value || "").trim();
      var reviseOut = (el.outPath && el.outPath.value || lastDoneOutdir || "").trim();
      api("/api/revise/start", { path: path, instruction: instruction, outdir: reviseOut }, 15000).then(function (r) {
        if (!r || !r.ok) { showError("修订启动失败：" + ((r && r.error) || "未知")); return; }
        el.btnStartRevise.disabled = true;
        startRefinePolling(true);
      }).catch(function (err) { showError(err.message || err); });
    });
    if (el.btnCancelRefine) el.btnCancelRefine.addEventListener("click", function () {
      api("/api/refine/cancel", {}, 10000).then(function () {
        if (el.refineProgress) el.refineProgress.textContent = "已请求取消";
      });
    });
    if (el.btnOpenRefine) el.btnOpenRefine.addEventListener("click", function () {
      var p = el.refineResult && el.refineResult.dataset.path;
      if (p) api("/api/refine/open", { path: p }, 10000);
    });
    if (el.btnOpenReviseHtml) el.btnOpenReviseHtml.addEventListener("click", function () {
      var p = el.reviseResult && el.reviseResult.dataset.html;
      if (p) api("/api/refine/open", { path: p }, 10000);
    });
    if (el.setLangZh) el.setLangZh.addEventListener("change", function () {
      if (el.setLangZh.checked) { applyLang("zh"); uiPrefOverride.lang = "zh"; persistUiPref("lang", "zh"); }
    });
    if (el.setLangEn) el.setLangEn.addEventListener("change", function () {
      if (el.setLangEn.checked) { applyLang("en"); uiPrefOverride.lang = "en"; persistUiPref("lang", "en"); }
    });
    // v1.8.6：页头右上角「中 / EN」按钮——单击切换并显示下一个语言。
    // 与设置页单选共用 applyLang → uiPrefOverride → persistUiPref 链路，真源一致。
    if (el.headerTag) el.headerTag.addEventListener("click", function () {
      var next = (currentLang === "en") ? "zh" : "en";
      applyLang(next);
      uiPrefOverride.lang = next;
      persistUiPref("lang", next);
    });
    // v1.8.7：页头「浅 / 深」按钮——单击切换主题，与中英按钮同一交互模式。
    // 复用设置页单选的 applyTheme → uiPrefOverride → persistUiPref 链路，真源一致。
    if (el.themeTag) el.themeTag.addEventListener("click", function () {
      var next = (currentTheme === "dark") ? "light" : "dark";
      applyTheme(next);
      uiPrefOverride.theme = next;
      persistUiPref("theme", next);
    });
    // v1.7.0：主题即时预览（保存后永久生效，与语言一致）
    // v1.7.1：主题改为点选即落盘——原先只改 DOM，切页回来会被后端旧值盖回浅色。
    if (el.setThemeLight) el.setThemeLight.addEventListener("change", function () {
      if (el.setThemeLight.checked) { applyTheme("light"); uiPrefOverride.theme = "light"; persistUiPref("theme", "light"); }
    });
    if (el.setThemeDark) el.setThemeDark.addEventListener("change", function () {
      if (el.setThemeDark.checked) { applyTheme("dark"); uiPrefOverride.theme = "dark"; persistUiPref("theme", "dark"); }
    });
    // v1.7.0：命令面板输入即时过滤；点遮罩空白处关闭
    if (el.cmdInput) el.cmdInput.addEventListener("input", function () {
      cmdActive = 0;
      renderCmdList();
    });
    if (el.cmdOverlay) el.cmdOverlay.addEventListener("click", function (ev) {
      if (ev.target === el.cmdOverlay) closeCmdPalette();
    });
    if (el.btnSaveSettings) {
      el.btnSaveSettings.addEventListener("click", function () {
        saveSettings(readSettingsForm(), "已保存");
      });
    }
    if (el.btnPickIndir) {
      el.btnPickIndir.addEventListener("click", function () { pickDefaultFolder(el.setDefaultIndir); });
    }
    if (el.btnPickOutdir) {
      el.btnPickOutdir.addEventListener("click", function () { pickDefaultFolder(el.setDefaultOutdir); });
    }
    if (el.btnResetSettings) {
      el.btnResetSettings.addEventListener("click", function () {
        var desk = settings.default_desktop || "";
        saveSettings({
          auto_exit: true,
          exit_grace_seconds: 90,
          remember_paths: true,
          default_outdir: desk,
          default_indir: desk,
          // v2.2.5：可调参数一并恢复默认（空段 = 清除进程内覆盖）
          tuning: {}
        }, "已恢复默认");
      });
    }
    if (el.btnOpenAboutLog) {
      el.btnOpenAboutLog.addEventListener("click", function () { openLogFile(); });
    }
    if (el.btnExportData) {
      el.btnExportData.addEventListener("click", function () { exportData(); });
    }
    if (el.btnCheckUpdate) {
      el.btnCheckUpdate.addEventListener("click", function () { checkUpdate(); });
    }
    if (el.btnUpdateNow) {
      el.btnUpdateNow.addEventListener("click", function () { startUpdate(); });
    }
    if (el.btnUpdateCancel) {
      el.btnUpdateCancel.addEventListener("click", function () { cancelUpdate(); });
    }
    if (el.btnOpenAboutSettings) {
      el.btnOpenAboutSettings.addEventListener("click", function () {
        api("/api/settings", undefined, 10000).then(function (r) {
          if (!r || !r.settings_file) { showNotice("设置文件路径尚未就绪。"); return; }
          api("/api/open", { path: r.settings_file }, 10000)
            .then(function (res) {
              if (!res || !res.ok) showError("打开设置文件失败：" + ((res && res.error) || "未知"));
            })
            .catch(function (err) { showError("打开设置文件失败：" + (err.message || err)); });
        }).catch(function (err) {
          showError("读取设置文件路径失败：" + (err.message || err));
        });
      });
    }
    bindComponentEvents();
    setNavCollapsed(lsGet(LS_NAV) === "1");
    initNavResize();
    activatePage("home");

    // 桌面端快捷键：Ctrl+K 命令面板、Ctrl+Enter 开始提取、Esc 取消运行中的任务
    document.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && (e.key === "k" || e.key === "K")) {
        e.preventDefault();
        toggleCmdPalette();
        return;
      }
      if (cmdOpen) {
        if (e.key === "Escape") { e.preventDefault(); closeCmdPalette(); return; }
        if (e.key === "ArrowDown") { e.preventDefault(); cmdMove(1); return; }
        if (e.key === "ArrowUp") { e.preventDefault(); cmdMove(-1); return; }
        if (e.key === "Enter") { e.preventDefault(); cmdExecuteActive(); return; }
      }
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        if (!running && !previewing) doRun();
        return;
      }
      if (e.key === "Escape" && running) {
        e.preventDefault();
        doCancel();
      }
    });

    updateControls();
    setState("idle");
    updateFeatureButtons();

    // v1.7.3：绑定首次启动组件向导的事件（安装选中 / 跳过 / 关闭 ×）
    bindSetupWizard();
    // 启动即读后端设置：决定「默认输出目录」与「是否记住路径」
    api("/api/settings", undefined, 10000).then(function (r) {
      if (!r || !r.ok) return;
      applySettings(r.settings);
      if (settings.default_outdir) {
        el.outPath.value = settings.default_outdir;
        refreshMergedButton();
      }
      // v1.7.3：首次启动（component_setup_done=false）弹一次组件向导。
      // 放在设置加载后，确保 applySettings 已把标记写入 settings。
      maybeShowSetupWizard();
    }).catch(function () { /* 读不到设置就用默认值，不影响使用 */ });

    // 桌面端「关窗即退」心跳：每 2 秒上报一次「窗口还开着」。
    // 窗口关闭后心跳停止，服务端看门狗在宽限期后自动退出，
    // 不再留无界面的后台进程。请求失败静默忽略（服务已退出时亦然）。
    setInterval(function () {
      api("/api/heartbeat", undefined, 5000).catch(function () {});
    }, 2000);

    api("/api/state", undefined, 10000).then(function (st) {
      if (st.python) {
      }
      // 窗口标题 / 页头 / 侧栏版本标签：v0.4.0 起版本号唯一来源是后端 /api/state，
      // 必须在启动时注入。loadAbout() 只在切到「关于」页时才跑，不能让它负责
      // 全局标签，否则首页的 headerTag 会一直停留在占位符「—」。
      if (st.version && st.version !== "unknown") {
        document.title = "精核 · 文件提取 v" + st.version;
        syncShellTitle();
        // v1.8.6：页头徽章改为语言切换按钮，文字由 applyLang() 统一渲染，
        // 这里不再注入版本号（版本号仍保留在窗口标题与 aboutVersion）。
      }
      if (st.log_file) {
        logFile = st.log_file;
      }
      if (Array.isArray(st.inputs) && st.inputs.length > 1) {
        sel.inputs = st.inputs.slice();
        el.inputPath.value = st.inputs[0];
        el.inputPath.title = st.inputs.join("\n");
        el.inputMeta.textContent = "上次用了 " + st.inputs.length +
          " 个文件，点击「预览分流」查看清单";
      } else if (st.input) {
        el.inputPath.value = st.input;
        el.inputMeta.textContent = "上次使用的输入，点击「预览分流」查看件数";
      } else if (Array.isArray(st.inputs) && st.inputs.length === 1) {
        el.inputPath.value = st.inputs[0];
        el.inputMeta.textContent = "上次使用的输入，点击「预览分流」查看件数";
      } else {
        // 服务端没有上次记录（软件重启过）：用 localStorage 里的路径顶上
        var savedIn = lsGet(LS_INPUT);
        if (savedIn) {
          el.inputPath.value = savedIn;
          el.inputMeta.textContent = "已记住上次的输入路径，点击「预览分流」查看件数";
        }
      }
      if (st.outdir) el.outPath.value = st.outdir;
      else if (savedOut) el.outPath.value = savedOut;
      // 重启后按实际产物恢复「打开合并文档」入口，不再依赖内存里的 summary
      refreshMergedButton();
      if (st.running) {
        // 后端残留 running=true 不能直接 startRunning()（会把前端永久锁死）：
        // 先带超时确认 /api/progress 确实仍在运行，确认失败则保持解锁并提示。
        api("/api/progress?since=0", undefined, 10000).then(function (r) {
          if (r && r.running === true) {
            resetRunUI();
            startRunning();
          } else {
            showNotice("上次任务已结束，界面已恢复可用。");
            updateControls();
          }
        }).catch(function (err) {
          showNotice("无法确认上次任务状态，界面已恢复可用：" + (err.message || err));
          updateControls();
        });
      }
    }).catch(function (err) {
      showError("无法连接本地服务：" + (err.message || err));
    });

    // S1：工具健康探测只在启动时跑一次，绝不挂到 400ms 轮询上。
    loadTools();
    // S8：按当前配置初始化模式联动（抽取式/大模型），避免首屏控件状态不对
    api("/api/refine/backend", undefined, 10000).then(function (r) {
      var cfg = (r && r.config) || {};
      if (el.beMode) el.beMode.value = cfg.mode || "extract";
      if (el.beRounds) el.beRounds.value = String(cfg.refine_rounds || 1);
      if (el.beAllowSupplement) {
        el.beAllowSupplement.checked = !!cfg.allow_suppplement;
      }
      applyBackendMode();
    }).catch(function () { applyBackendMode(); });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
