/**
 * 单细胞 —— 界面（看，不做别的）
 *
 * 定位：使用者看状态、点放行。造细胞是 agent 的活。
 * 前端不调模型，只调本插件后端 /api/plugins/single-cell/*。
 */
(function () {
  const SDK = window.__HERMES_PLUGIN_SDK__;
  const NAME = "single-cell";
  const API = "/api/plugins/" + NAME;

  async function api(path, opts) {
    const r = await fetch(API + path, Object.assign({
      headers: { "Content-Type": "application/json" },
    }, opts || {}));
    if (!r.ok) {
      const t = await r.text();
      throw new Error(r.status + ": " + t.slice(0, 200));
    }
    return r.json();
  }

  function el(tag, attrs, children) {
    const e = document.createElement(tag);
    if (attrs) for (const k in attrs) {
      if (k === "style") e.style.cssText = attrs[k];
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), attrs[k]);
      else e.setAttribute(k, attrs[k]);
    }
    (children || []).forEach(function (c) {
      e.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return e;
  }

  const S = {
    muted: "color:var(--ui-text-secondary);font-size:12px;",
    row: "display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--ui-stroke-secondary);",
    btn: "padding:3px 10px;border-radius:6px;border:1px solid var(--ui-stroke-secondary);background:transparent;color:var(--ui-text-primary);cursor:pointer;font-size:12px;",
    badge: "padding:1px 7px;border-radius:10px;font-size:11px;",
    input: "width:100%;padding:8px 10px;border-radius:6px;border:1px solid var(--ui-stroke-secondary);background:transparent;color:var(--ui-text-primary);font-size:13px;box-sizing:border-box;",
  };

  // 取词：缺 key 回退 key 本身，绝不返回空串
  function makeT(catalog) {
    return function (key, vars) {
      let cur = catalog;
      const parts = key.split(".");
      for (let i = 0; i < parts.length; i++) {
        if (!cur || typeof cur !== "object" || !(parts[i] in cur)) { cur = undefined; break; }
        cur = cur[parts[i]];
      }
      let s = typeof cur === "string" ? cur : key;
      if (vars) for (const k in vars) s = s.split("{" + k + "}").join(String(vars[k]));
      return s;
    };
  }

  function badge(text, tone) {
    const color = tone === "ok" ? "var(--ui-accent)" :
                  tone === "bad" ? "#d9534f" : "var(--ui-text-secondary)";
    const b = el("span", { style: S.badge + "color:" + color + ";border:1px solid " + color + ";" }, [text]);
    return b;
  }

  function App() {
    const state = { lang: "zh", catalog: {}, supported: ["zh", "en"], endonyms: {} };
    function t(k, v) { return makeT(state.catalog)(k, v); }

    const root = el("div", { style: "padding:16px;font-size:13px;color:var(--ui-text-primary);" });
    const head = el("div");
    const listBox = el("div");
    const detailBox = el("div", { style: "margin-top:16px;" });
    root.appendChild(head);
    root.appendChild(listBox);
    root.appendChild(detailBox);

    async function boot() {
      try {
        const d = await api("/lang");
        state.lang = d.lang || "zh";
        state.catalog = d.catalog || {};
        state.supported = d.supported || ["zh", "en"];
        state.endonyms = d.endonyms || {};
      } catch (e) { /* 后端没起来也要能显示：t() 回显 key */ }
      drawHead();
      loadList();
    }

    function nextLang() {
      const list = state.supported;
      const i = list.indexOf(state.lang);
      return list[(i + 1) % list.length];
    }

    async function toggleLang() {
      const next = nextLang();
      try {
        const r = await api("/lang", { method: "POST", body: JSON.stringify({ lang: next }) });
        state.lang = r.lang || next;
        state.catalog = r.catalog || state.catalog;
      } catch (e) { return; }
      drawHead();
      // 重绘当前视图，别把用户踢回列表
      if (detailBox.dataset.view === "create") startCreate();
      else if (detailBox.dataset.cell) showDetail(detailBox.dataset.cell);
      else loadList();
    }

    function drawHead() {
      head.innerHTML = "";
      head.appendChild(el("div", { style: "display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;" }, [
        el("div", {}, [
          el("div", { style: "font-size:15px;font-weight:600;" }, [t("meta.name")]),
          el("div", { style: S.muted }, [t("meta.tagline")]),
        ]),
        el("div", { style: "display:flex;gap:8px;align-items:center;" }, [
          el("button", {
            style: S.btn,
            title: t("lang.switch"),
            onclick: toggleLang,
          }, [state.endonyms[nextLang()] || nextLang().toUpperCase()]),
          el("button", { style: S.btn, onclick: function () { startCreate(); } }, [t("list.new_cell")]),
          el("button", { style: S.btn, onclick: function () { loadList(); } }, [t("common.refresh")]),
        ]),
      ]));
    }

    // ── 引导式创建 ────────────────────────────────────
    function startCreate() {
      detailBox.innerHTML = "";
      detailBox.dataset.view = "create";
      detailBox.dataset.cell = "";
      listBox.innerHTML = "";   // 创建中藏起空状态/列表，别让人看到两个入口
      const box = el("div", {
        style: "border:1px solid var(--ui-stroke-secondary);border-radius:10px;padding:20px;max-width:620px;",
      });

      box.appendChild(el("div", { style: "font-size:15px;font-weight:600;margin-bottom:6px;" },
        [t("create.title")]));
      box.appendChild(el("div", { style: S.muted + "margin-bottom:16px;line-height:1.6;" },
        [t("create.desc")]));

      box.appendChild(el("div", { style: "font-size:13px;margin-bottom:6px;" },
        [t("create.name_label")]));
      const input = el("input", {
        type: "text",
        placeholder: t("create.name_placeholder"),
        style: S.input,
      });
      box.appendChild(input);

      const step2 = el("div", { style: "margin-top:18px;display:none;" });
      box.appendChild(step2);

      const go = el("button", {
        style: S.btn + "margin-top:14px;padding:6px 16px;",
        onclick: function () {
          const cellName = (input.value || "").trim();
          if (!cellName) { input.focus(); return; }
          // 指令由后端生成，前端不拼话术
          api("/prompt?name=" + encodeURIComponent(cellName) + "&lang=" + state.lang)
            .then(function (d) {
              step2.innerHTML = "";
              step2.style.display = "block";
              step2.appendChild(el("div", { style: "font-size:13px;margin-bottom:6px;" },
                [t("create.sent_draft")]));
              const ta = el("textarea", {
                readonly: "",
                style: "width:100%;height:96px;padding:10px;border-radius:6px;" +
                       "border:1px solid var(--ui-stroke-secondary);background:transparent;" +
                       "color:var(--ui-text-primary);font-size:12px;line-height:1.6;box-sizing:border-box;resize:vertical;",
              });
              ta.value = d.prompt;
              step2.appendChild(ta);
              const row = el("div", { style: "display:flex;gap:8px;margin-top:8px;" }, [
                el("button", {
                  style: S.btn,
                  onclick: function () {
                    const btn = this;
                    const done = function (ok) {
                      btn.textContent = ok ? t("create.copied") : t("create.copy_failed");
                      setTimeout(function () { btn.textContent = t("create.copy_prompt"); }, 2200);
                    };
                    // 无论成败都先选中文本：最坏情况用户按 Ctrl+C
                    try { ta.focus(); ta.select(); } catch (e) {}
                    if (navigator.clipboard && navigator.clipboard.writeText) {
                      navigator.clipboard.writeText(d.prompt).then(
                        function () { done(true); },
                        function () { done(false); }
                      );
                      return;
                    }
                    let ok = false;
                    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
                    done(ok);
                  },
                }, [t("create.copy_prompt")]),
                el("button", {
                  style: S.btn,
                  onclick: function () { detailBox.innerHTML = ""; detailBox.dataset.view = ""; loadList(); },
                }, [t("common.refresh")]),
              ]);
              step2.appendChild(row);
              ta.focus();
              ta.select();
            })
            .catch(function (e) {
              step2.style.display = "block";
              step2.appendChild(el("div", { style: "color:#d9534f;font-size:12px;" },
                [t("create.start_failed", { error: e.message })]));
            });
        },
      }, [t("common.next")]);
      box.appendChild(go);

      const cancel = el("button", {
        style: "background:transparent;border:none;color:var(--ui-text-secondary);" +
               "cursor:pointer;font-size:12px;margin-left:10px;",
        onclick: function () { detailBox.innerHTML = ""; detailBox.dataset.view = ""; loadList(); },
      }, [t("common.cancel")]);
      box.appendChild(cancel);

      detailBox.appendChild(box);
      input.focus();
      input.addEventListener("keydown", function (e) {
        if (e.key === "Enter") go.click();
      });
    }

    async function loadList() {
      detailBox.dataset.view = "";
      detailBox.dataset.cell = "";
      listBox.innerHTML = "";
      try {
        const d = await api("/cells");
        if (!d.cells || !d.cells.length) {
          // 空状态 = 引导，不是报错
          const empty = el("div", {
            style: "border:1px dashed var(--ui-stroke-secondary);border-radius:10px;" +
                   "padding:36px 20px;text-align:center;margin-top:8px;",
          }, [
            el("div", { style: "font-size:14px;margin-bottom:8px;" }, [t("list.empty_title")]),
            el("div", { style: S.muted + "margin-bottom:16px;line-height:1.6;" },
              [t("list.empty_desc")]),
            el("button", {
              style: S.btn + "padding:6px 18px;",
              onclick: function () { startCreate(); },
            }, [t("list.empty_action")]),
          ]);
          listBox.appendChild(empty);
          return;
        }
        d.cells.forEach(function (c) {
          const row = el("div", { style: S.row + "cursor:pointer;" }, [
            el("div", { style: "flex:1;" }, [
              el("div", { style: "font-weight:500;" }, [c.name]),
              el("div", { style: S.muted }, [c.pipeline || ""]),
            ]),
            badge(c.progress || "", "ok"),
          ]);
          row.addEventListener("click", function () { showDetail(c.name); });
          listBox.appendChild(row);
        });
      } catch (e) {
        listBox.appendChild(el("div", { style: "color:#d9534f;" },
          [t("list.read_failed", { error: e.message })]));
      }
    }

    async function showDetail(cellName) {
      detailBox.innerHTML = "";
      detailBox.dataset.view = "";
      detailBox.dataset.cell = cellName;
      try {
        const d = await api("/cell/" + encodeURIComponent(cellName));
        detailBox.appendChild(el("div", { style: "font-size:14px;font-weight:600;margin-bottom:4px;" }, [d.pipeline || cellName]));
        detailBox.appendChild(el("div", { style: S.muted + "margin-bottom:12px;" },
          [t("stage.path") + ": " + d.path]));

        const envKeys = Object.keys(d.env || {});
        if (envKeys.length) {
          detailBox.appendChild(el("div", { style: "margin-bottom:10px;" }, [
            el("div", { style: S.muted }, [t("stage.env")]),
            el("div", {}, envKeys.map(function (k) {
              return el("span", { style: "margin-right:10px;font-size:12px;" }, [k]);
            })),
          ]));
        }

        (d.stages || []).forEach(function (s, i) {
          const blocked = (s.blocked || []).length > 0;
          const stateText = s.state === "done" ? t("stage.state_done")
                         : blocked ? t("stage.state_blocked")
                         : t("stage.state_pending");
          const card = el("div", { style: "border:1px solid var(--ui-stroke-secondary);border-radius:8px;padding:10px;margin-bottom:8px;" }, [
            el("div", { style: "display:flex;align-items:center;gap:8px;" }, [
              badge((i + 1) + "", "ok"),
              el("div", { style: "flex:1;font-weight:500;" }, [s.name || s.id]),
              badge(stateText, s.state === "done" ? "ok" : (blocked ? "bad" : "")),
            ]),
            el("div", { style: S.muted + "margin-top:6px;" }, [
              t("stage.executor") + " " + (s.executor || "?"),
              " · " + t("stage.verifier") + " " + (s.verifier || "?"),
              " · " + t("stage.env") + " " + (s.env || "?"),
            ]),
          ]);

          if ((s.notes || []).length) {
            card.appendChild(el("div", { style: S.muted + "margin-top:4px;" }, s.notes.map(function (n) { return el("div", {}, [n]); })));
          }
          if (blocked) {
            card.appendChild(el("div", { style: "color:#d9534f;font-size:12px;margin-top:4px;" },
              s.blocked.map(function (b) { return el("div", {}, ["· " + b]); })));
          }
          if (s.need_gate) {
            const g = el("div", { style: "margin-top:8px;" }, []);
            g.appendChild(el("button", {
              style: S.btn,
              onclick: function () {
                api("/gate", {
                  method: "POST",
                  body: JSON.stringify({ name: cellName, stage: s.id }),
                }).then(function () { showDetail(cellName); })
                  .catch(function (e) {
                    g.appendChild(el("div", { style: "color:#d9534f;font-size:12px;" },
                      [t("stage.approve_failed", { error: e.message })]));
                  });
              },
            }, [t("stage.approve_action")]));
            card.appendChild(g);
          }
          detailBox.appendChild(card);
        });
      } catch (e) {
        detailBox.appendChild(el("div", { style: "color:#d9534f;" },
          [t("list.read_failed", { error: e.message })]));
      }
    }

    boot();
    return root;
  }

  SDK.register(NAME, App);
})();
