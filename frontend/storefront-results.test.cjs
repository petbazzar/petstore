const assert = require("node:assert/strict");
const { existsSync, readFileSync } = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");
const ts = require("typescript");

const sources = new Map();
const flush = () => new Promise(setImmediate);
const jsx = (type, props) => ({ type, props });

function mount(page, { locality = { name: "Anna Nagar", lat: 9.93, lng: 78.15 }, query = "", params = {}, petState = null } = {}) {
  const calls = [];
  const observers = new Set();
  const modules = new Map();
  const slots = [];
  const nav = { useParams: () => params, useSearchParams: () => searchParams, useRouter: () => ({ replace() {} }) };
  const searchParams = new URLSearchParams(query);
  let cursor, effects;
  const react = {
    Suspense: ({ children }) => children,
    useState(initial) {
      const index = cursor++;
      if (!(index in slots)) slots[index] = typeof initial === "function" ? initial() : initial;
      return [slots[index], (next) => { slots[index] = typeof next === "function" ? next(slots[index]) : next; }];
    },
    useRef(initial) {
      const index = cursor++;
      return slots[index] ??= { current: initial };
    },
    useEffect(effect, deps) {
      const index = cursor++;
      const previous = slots[index];
      if (!previous || deps.some((dep, i) => !Object.is(dep, previous.deps[i]))) {
        effects.push(() => {
          previous?.cleanup?.();
          slots[index] = { deps, cleanup: effect() };
        });
      }
    },
  };
  const stubs = {
    react,
    "react/jsx-runtime": { jsx, jsxs: jsx, Fragment: "fragment" },
    "next/link": "link",
    "next/navigation": nav,
    "lucide-react": new Proxy({}, { get: (_, icon) => icon }),
    "@/context/AppContext": { useApp: () => ({ locality, cart: [] }) },
    "@/components/ActionControls": { ActionButton: "button", ActionForm: "form" },
    "@/components/StorefrontHeader": { StorefrontHeader: "header" },
    "@/components/StorefrontFooter": { StorefrontFooter: "footer" },
    "@/components/LocationModal": { LocationGate: "location-gate" },
  };
  function fetch(url, options) {
    return new Promise((resolve, reject) => {
      calls.push({
        url,
        signal: options.signal,
        respond: (data, status = 200) => resolve(new Response(JSON.stringify(data), { status })),
        reject,
      });
    });
  }
  class IntersectionObserver {
    constructor(onIntersection) { this.onIntersection = onIntersection; }
    observe() { observers.add(this); }
    disconnect() { observers.delete(this); }
  }
  function load(name) {
    if (Object.hasOwn(stubs, name)) return stubs[name];
    if (modules.has(name)) return modules.get(name);
    const base = path.join(__dirname, "src", name.slice(2));
    const file = existsSync(`${base}.tsx`) ? `${base}.tsx` : `${base}.ts`;
    if (!sources.has(file)) {
      sources.set(file, ts.transpileModule(readFileSync(file, "utf8"), {
        compilerOptions: { jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2017 },
      }).outputText);
    }
    const exports = {};
    vm.runInNewContext(sources.get(file), {
      exports,
      require: load,
      fetch,
      AbortController,
      URLSearchParams,
      crypto: require("node:crypto").webcrypto,
      IntersectionObserver,
      process: { env: {} },
      window: { addEventListener() {}, removeEventListener() {} },
      localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
      sessionStorage: { getItem: () => petState && JSON.stringify(petState), setItem() {} },
    });
    modules.set(name, exports);
    return exports;
  }
  function expand(node) {
    if (Array.isArray(node)) return node.map(expand);
    if (node?.props) {
      if (typeof node.type === "function") return expand(node.type(node.props));
      if (node.props.ref) node.props.ref.current = {};
      return jsx(node.type, { ...node.props, children: expand(node.props.children) });
    }
    return node;
  }
  return {
    calls,
    intersect() {
      for (const observer of observers) observer.onIntersection([{ isIntersecting: true }]);
    },
    render() {
      cursor = 0;
      effects = [];
      const tree = expand(load(page).default());
      effects.forEach((effect) => effect());
      return tree;
    },
  };
}

function text(node) {
  if (Array.isArray(node)) return node.map(text).join("");
  if (typeof node === "string" || typeof node === "number") return String(node);
  return node?.props ? text(node.props.children) : "";
}

function find(node, predicate) {
  if (Array.isArray(node)) {
    for (const child of node) {
      const match = find(child, predicate);
      if (match) return match;
    }
  } else if (node?.props) {
    return predicate(node) ? node : find(node.props.children, predicate);
  }
}

const button = (tree, label) => find(tree, (node) => node.type === "button" && text(node) === label);

test("home hides only empty inventory sections", async () => {
  const page = mount("@/app/page");
  page.render();
  page.calls[0].respond({ pet_types: [], categories: [{ id: 1, name: "Dog Food" }], featured_products: [], shops: [] });
  await flush();
  const body = text(page.render());
  assert.match(body, /Popular Categories.*Dog Food/);
  assert.doesNotMatch(body, /Shop by Pet|Featured Pet Essentials|Popular Madurai Pet Shops/);
  assert.match(body, /no products or shops to browse yet/);
});

test("home reports an outage and retry can recover to a populated section", async () => {
  const page = mount("@/app/page");
  page.render();
  page.calls[0].reject(new Error("network down"));
  await flush();
  const failed = page.render();
  assert.match(text(find(failed, (node) => node.props.role === "alert")), /couldn't load the storefront/);
  assert.doesNotMatch(text(failed), /no products or shops/);
  button(failed, "Try Again").props.onClick();
  page.render();
  assert.equal(page.calls[1].url, page.calls[0].url);
  page.calls[1].respond({ featured_products: [{ id: 1, name: "Puppy Food" }] });
  await flush();
  assert.match(text(page.render()), /Featured Pet Essentials.*Puppy Food/);
});

test("services distinguish a failed request from no matches and can broaden the search", async () => {
  const page = mount("@/app/services/page");
  page.render();
  page.calls[0].respond({ detail: "Server error" }, 500);
  await flush();
  const failed = page.render();
  assert.match(text(failed), /couldn't load nearby services/);
  assert.doesNotMatch(text(failed), /No Grooming|Showing 0|Select Your Pet/);
  button(failed, "Try Again").props.onClick();
  page.render();
  page.calls[1].respond({ services: [], pet_types: [{ id: 1, slug: "dogs", name: "Dogs" }] });
  await flush();
  const empty = page.render();
  assert.match(text(empty), /No Grooming services found for Dogs/);
  assert.equal(button(empty, "Map"), undefined);
  button(empty, "Show All Services").props.onClick();
  page.render();
  assert.equal(new URL(page.calls[2].url, "http://test").searchParams.get("service_type"), "all");
  page.calls[2].respond({ services: [], pet_types: [{ id: 1, slug: "dogs", name: "Dogs" }] });
  await flush();
  const all = page.render();
  assert.match(text(all), /No pet care services found for Dogs/);
  assert.equal(button(all, "Show All Services"), undefined);
});

test("services ignore a previous filter request even if it settles later", async () => {
  const page = mount("@/app/services/page");
  button(page.render(), "All Services").props.onClick();
  page.render();
  assert.equal(page.calls[0].signal.aborted, true);
  page.calls[1].respond({ services: [], pet_types: [] });
  await flush();
  page.calls[0].respond({ detail: "Late error" }, 500);
  await flush();
  const body = text(page.render());
  assert.match(body, /No pet care services found/);
  assert.doesNotMatch(body, /couldn't load nearby services|No Grooming/);
});

test("catalog does not show an outage as zero products, and preserves filters on retry", async () => {
  const page = mount("@/app/products/page", { query: "q=collar" });
  page.render();
  page.calls[0].respond({ detail: "Server error" }, 503);
  await flush();
  const failed = page.render();
  assert.match(text(failed), /couldn't load products/);
  assert.doesNotMatch(text(failed), /0 products|No products/);
  button(failed, "Try Again").props.onClick();
  page.render();
  assert.equal(page.calls[1].url, page.calls[0].url);
  page.calls[1].respond({ products: [], total: 0, filters: { brands: [] } });
  await flush();
  const empty = page.render();
  assert.match(text(empty), /No products match your search or filters/);
  assert.doesNotMatch(text(empty), /Brands \(0\)/);
  assert.ok(button(empty, "Reset All Filters"));
});

test("pet discovery retries failed loads without showing an empty list or discarding loaded pets", async () => {
  const page = mount("@/app/pets/page", { petState: { mode: "browse" } });
  page.render();
  page.calls[0].respond({ species: [], breeds: [], shops: [], locations: [] });
  page.render();
  page.calls[1].reject(new Error("Unable to connect"));
  await flush();
  const failed = page.render();
  assert.match(text(failed), /couldn't load pet listings/);
  assert.doesNotMatch(text(failed), /No pets to browse yet/);
  button(failed, "Try Again").props.onClick();
  page.render();
  page.calls[2].respond({ pets: [{ id: 1, pet_name: "Milo" }], has_more: true });
  await flush();
  assert.match(text(page.render()), /Milo.*Scroll for more pets/);
  page.intersect();
  page.render();
  page.calls[3].respond({ detail: "Server error" }, 500);
  await flush();
  const moreFailed = page.render();
  assert.match(text(moreFailed), /Milo.*couldn't load more pets/);
  page.intersect();
  assert.equal(page.calls.length, 4);
  const retry = button(moreFailed, "Try Again").props.onClick();
  assert.equal(page.calls[4].url, page.calls[3].url);
  page.calls[4].respond({ pets: [{ id: 2, pet_name: "Luna" }], has_more: false });
  await retry;
  assert.match(text(page.render()), /Milo.*Luna.*You have seen all matching pets/);
});

test("detail requests distinguish missing listings and unavailable servers", async () => {
  for (const [route, unavailable, missing] of [
    ["@/app/products/[slug]/page", /couldn't load this product/, /Product not found/],
    ["@/app/pets/[slug]/[id]/page", /couldn't load this pet listing/, /Pet listing not found/],
  ]) {
    const page = mount(route, { params: { slug: "example", id: "1" } });
    page.render();
    page.calls[0].respond({ detail: "Server error" }, 500);
    await flush();
    const failed = page.render();
    assert.match(text(failed), unavailable);
    assert.doesNotMatch(text(failed), missing);
    button(failed, "Try Again").props.onClick();
    page.render();
    page.calls[1].respond({ detail: "Listing not found" }, 404);
    await flush();
    assert.match(text(page.render()), missing);
  }
});

test("product detail replaces an empty offers section with availability guidance", async () => {
  const page = mount("@/app/products/[slug]/page", { params: { slug: "example" } });
  page.render();
  page.calls[0].respond({ product: { name: "Puppy Food" }, variants: [] });
  await flush();
  const body = text(page.render());
  assert.match(body, /No shop offers available/);
  assert.doesNotMatch(body, /Compare Madurai Shop Offers|Select Pack Size/);
});
