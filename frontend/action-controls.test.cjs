const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { test } = require("node:test");
const ts = require("typescript");

function mount(portal, component, props, formPending = false) {
  const slots = [];
  const messages = [];
  let cursor = 0;
  const react = {
    createContext: () => ({ Provider: "provider" }),
    useContext: () => formPending,
    useRef: (value) => {
      const index = cursor++;
      return slots[index] ??= { current: value };
    },
    useState: (value) => {
      const index = cursor++;
      if (!(index in slots)) slots[index] = value;
      return [slots[index], (next) => { slots[index] = next; }];
    },
  };
  const filename = path.resolve(__dirname, "..", portal, "src/components/ActionControls.tsx");
  const code = ts.transpileModule(readFileSync(filename, "utf8"), {
    compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS },
  }).outputText;
  const exports = {};
  vm.runInNewContext(code, {
    exports,
    require: (name) => {
      if (name === "react") return react;
      if (name === "react/jsx-runtime") return { jsx: (type, props) => ({ type, props }), jsxs: (type, props) => ({ type, props }) };
      if (name === "lucide-react") return { Loader2: "spinner" };
      if (name === "@/context/AppContext") return { useApp: () => ({ showToast: (message) => messages.push(message) }) };
      throw new Error(`Unexpected import: ${name}`);
    },
  });
  return {
    messages,
    render: () => { cursor = 0; return exports[component](props); },
  };
}

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

const flush = () => new Promise(setImmediate);
const event = () => ({ prevented: false, preventDefault() { this.prevented = true; } });

for (const portal of ["frontend", "shop-portal", "admin-portal"]) {
  test(`${portal}: rapid clicks run once, show loading, and unlock after completion`, async () => {
    const action = deferred();
    let calls = 0;
    const control = mount(portal, "ActionButton", { children: "Save", onClick: () => { calls++; return action.promise; } });
    const original = control.render();
    original.props.onClick(event());
    original.props.onClick(event());
    assert.equal(calls, 1);
    const busy = control.render();
    assert.equal(busy.props.disabled, true);
    assert.equal(busy.props["aria-busy"], true);
    assert.equal(busy.props.children[0].type, "spinner");
    assert.equal(busy.props.children[2].props.role, "status");
    action.resolve();
    await flush();
    assert.equal(control.render().props.disabled, false);
    control.render().props.onClick(event());
    assert.equal(calls, 2);
    await flush();
  });

  test(`${portal}: failed requests unlock and allow retry`, async () => {
    const action = deferred();
    let calls = 0;
    const control = mount(portal, "ActionButton", { onClick: () => { calls++; return action.promise; } });
    control.render().props.onClick(event());
    action.reject("Request failed");
    await flush();
    assert.equal(control.render().props.disabled, false);
    assert.equal(control.messages.length, 1);
    control.render().props.onClick(event());
    assert.equal(calls, 2);
    await flush();
  });

  test(`${portal}: keyboard and click submissions share an immediate form lock`, async () => {
    const action = deferred();
    let calls = 0;
    const control = mount(portal, "ActionForm", { onSubmit: () => { calls++; return action.promise; } });
    const original = control.render().props.children;
    const first = event();
    original.props.onSubmit(first);
    original.props.onSubmit(event());
    assert.equal(first.prevented, true);
    assert.equal(calls, 1);
    assert.equal(control.render().props.value, true);
    assert.equal(control.render().props.children.props["aria-busy"], true);
    action.resolve();
    await flush();
    assert.equal(control.render().props.value, false);
  });

  test(`${portal}: form pending state disables buttons and marks submit busy`, () => {
    const submit = mount(portal, "ActionButton", { type: "submit" }, true).render();
    const cancel = mount(portal, "ActionButton", { type: "button" }, true).render();
    assert.equal(submit.props.disabled, true);
    assert.equal(submit.props["aria-busy"], true);
    assert.equal(cancel.props.disabled, true);
    assert.equal(cancel.props["aria-busy"], undefined);
  });

  test(`${portal}: synchronous actions remain immediate and disabled actions do not run`, () => {
    let calls = 0;
    const control = mount(portal, "ActionButton", { onClick: () => { calls++; } });
    control.render().props.onClick(event());
    control.render().props.onClick(event());
    assert.equal(calls, 2);
    assert.equal(control.render().props["aria-busy"], undefined);
    const disabled = mount(portal, "ActionButton", { disabled: true, onClick: () => { calls++; } });
    disabled.render().props.onClick(event());
    assert.equal(calls, 2);
  });

  test(`${portal}: synchronous failures release the lock`, () => {
    let calls = 0;
    const control = mount(portal, "ActionButton", { onClick: () => { calls++; throw "Failed"; } });
    const button = control.render();
    button.props.onClick(event());
    button.props.onClick(event());
    assert.equal(calls, 2);
    assert.equal(control.messages.length, 2);
    assert.equal(control.render().props.disabled, false);
  });
}
