/* Seedshelf kiosk.
 *
 * A single page with one task per screen. Checkouts and returns made while the
 * network is down are kept in an on-device outbox and sent when it comes back;
 * the server de-duplicates them by their client reference.
 */
(() => {
  "use strict";

  const config = JSON.parse(document.getElementById("kiosk-config").textContent);
  const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
  const $ = (selector, root = document) => root.querySelector(selector);
  const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

  const OUTBOX_KEY = "seedshelf.kiosk.outbox";
  const CATALOG_KEY = "seedshelf.kiosk.catalog";
  const ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ";
  const RECEIPT_SECONDS = 45;
  const IDLE_WARNING_SECONDS = 10;

  const state = {
    screen: "home",
    mode: "borrow",
    card: "",
    name: "",
    neighborhood: "",
    basket: new Map(),
    crop: "",
    catalog: { varieties: [], crops: [] },
    ret: null,
  };

  // ---------------------------------------------------------------- helpers

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : String(value));
    }
    for (const child of children.flat()) {
      if (child === null || child === undefined || child === false) continue;
      node.append(child instanceof Node ? child : document.createTextNode(String(child)));
    }
    return node;
  }

  function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "icon");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
    use.setAttribute("href", `#i-${name}`);
    svg.append(use);
    return svg;
  }

  function randomCode(length) {
    const bytes = crypto.getRandomValues(new Uint8Array(length));
    return Array.from(bytes, (byte) => ALPHABET[byte % ALPHABET.length]).join("");
  }

  function uuid() {
    if (crypto.randomUUID) return crypto.randomUUID();
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
  }

  function setError(name, message) {
    const node = $(`[data-error="${name}"]`);
    if (node) node.textContent = message || "";
  }

  function packetsInBasket() {
    let total = 0;
    for (const item of state.basket.values()) total += item.packets;
    return total;
  }

  function plural(count, one, many) {
    return `${count} ${count === 1 ? one : many}`;
  }

  // ---------------------------------------------------------------- API & outbox

  class ApiError extends Error {
    constructor(message, status, data) {
      super(message);
      this.status = status;
      this.data = data || {};
    }
  }

  async function api(url, body) {
    const response = await fetch(url, {
      method: body ? "POST" : "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json", "Content-Type": "application/json", "X-CSRFToken": csrfToken },
      body: body ? JSON.stringify(body) : undefined,
    });
    let data = {};
    try {
      data = await response.json();
    } catch (error) {
      data = {};
    }
    if (!response.ok) {
      throw new ApiError(data.message || "Something went wrong. Please ask a volunteer.", response.status, data);
    }
    return data;
  }

  function isOffline(error) {
    return !(error instanceof ApiError) || error.status >= 502;
  }

  function readOutbox() {
    try {
      return JSON.parse(localStorage.getItem(OUTBOX_KEY) || "[]");
    } catch (error) {
      return [];
    }
  }

  function writeOutbox(items) {
    localStorage.setItem(OUTBOX_KEY, JSON.stringify(items));
    renderOutbox();
  }

  function enqueue(url, body) {
    writeOutbox([...readOutbox(), { url, body, at: Date.now() }]);
  }

  function dequeue(clientRef) {
    writeOutbox(readOutbox().filter((item) => item.body.clientRef !== clientRef));
  }

  let syncing = false;
  async function sync() {
    if (syncing || !navigator.onLine) return;
    syncing = true;
    try {
      for (const item of readOutbox()) {
        try {
          await api(item.url, item.body);
          dequeue(item.body.clientRef);
        } catch (error) {
          if (isOffline(error)) break;
          console.warn("Seedshelf: a saved kiosk record was refused by the server", error);
          dequeue(item.body.clientRef);
        }
      }
    } finally {
      syncing = false;
    }
  }

  function renderOutbox() {
    const count = readOutbox().length;
    const pill = $("[data-outbox]");
    pill.hidden = count === 0;
    pill.textContent = `${plural(count, "record", "records")} waiting to sync`;
  }

  function renderOnline() {
    $("[data-offline]").hidden = navigator.onLine;
  }

  // ---------------------------------------------------------------- catalog

  async function loadCatalog() {
    try {
      const data = await api(config.urls.catalog);
      localStorage.setItem(CATALOG_KEY, JSON.stringify(data));
      state.catalog = data;
    } catch (error) {
      try {
        state.catalog = JSON.parse(localStorage.getItem(CATALOG_KEY) || "null") || state.catalog;
      } catch (parseError) {
        /* keep what we have */
      }
    }
    renderChips();
    renderGrid();
  }

  function findByLot(code) {
    const wanted = code.toUpperCase();
    return state.catalog.varieties.find((variety) => (variety.lots || []).includes(wanted));
  }

  function lotCodeFrom(text) {
    const value = (text || "").trim();
    const match = value.match(/\/l\/([A-Za-z0-9-]+)\/?$/);
    return (match ? match[1] : value).toUpperCase();
  }

  // ---------------------------------------------------------------- screens

  function show(screen) {
    state.screen = screen;
    for (const section of $$(".screen")) section.hidden = section.dataset.screen !== screen;
    $(".k-home-btn").hidden = screen === "home";
    window.scrollTo({ top: 0 });
    const target = $(`[data-screen="${screen}"] input:not([type=hidden])`);
    if (target && !("ontouchstart" in window)) target.focus({ preventScroll: true });
    resetIdle();
  }

  function startOver() {
    stopCountdown();
    closeCamera();
    state.mode = "borrow";
    state.card = "";
    state.name = "";
    state.neighborhood = "";
    state.basket.clear();
    state.crop = "";
    state.ret = null;
    for (const form of $$("form")) form.reset();
    for (const node of $$(".k-error")) node.textContent = "";
    renderBasket();
    show("home");
  }

  // ---------------------------------------------------------------- borrowing

  function renderChips() {
    const holder = $("[data-crop-chips]");
    holder.replaceChildren();
    const crops = state.catalog.crops.filter((crop) => crop.inStock);
    const chip = (code, label, emoji) =>
      el(
        "button",
        {
          class: "k-chip",
          type: "button",
          "aria-pressed": state.crop === code ? "true" : "false",
          onclick: () => {
            state.crop = code;
            renderChips();
            renderGrid();
          },
        },
        emoji ? el("span", { "aria-hidden": "true" }, emoji) : null,
        label
      );
    holder.append(chip("", "All seeds", ""));
    for (const crop of crops) holder.append(chip(crop.code, crop.name, crop.emoji));
  }

  function varietyCard(variety, { selectable, onSelect }) {
    const inBasket = state.basket.get(String(variety.id));
    const tags = [
      el("span", { class: `k-tag k-tag-${variety.difficulty}`, title: "Seed-saving difficulty" }, `${variety.difficultyLabel} to save`),
    ];
    if (variety.local) tags.push(el("span", { class: "k-tag" }, "Local"));
    if (variety.heirloom) tags.push(el("span", { class: "k-tag" }, "Heirloom"));
    return el(
      "button",
      {
        class: "k-card",
        type: "button",
        "aria-pressed": selectable && inBasket ? "true" : "false",
        disabled: selectable === "stock" && variety.packets < 1,
        onclick: onSelect,
      },
      inBasket && selectable ? el("span", { class: "k-qty", "aria-label": "In your basket" }, "✓") : null,
      el("span", { class: "k-emoji", "aria-hidden": "true" }, variety.emoji || "🌱"),
      el("b", {}, variety.name),
      el("span", { class: "k-sub" }, variety.crop + (variety.days ? ` · ${variety.days} days` : "")),
      el(
        "span",
        { class: "k-meta" },
        tags,
        selectable === "stock" ? el("span", { class: "k-sub" }, `${variety.packets} left`) : null
      )
    );
  }

  function renderGrid() {
    const grid = $("[data-variety-grid]");
    grid.replaceChildren();
    const borrowing = state.mode === "borrow";
    const varieties = state.catalog.varieties.filter(
      (variety) => variety.packets > 0 && (!state.crop || variety.cropCode === state.crop)
    );
    if (!varieties.length) {
      grid.append(el("p", { class: "k-empty" }, "Nothing on the shelf here right now. Check back soon!"));
      return;
    }
    for (const variety of varieties) {
      grid.append(
        varietyCard(variety, {
          selectable: borrowing ? "stock" : false,
          onSelect: () => (borrowing ? toggleVariety(variety) : startBorrowFromBrowse()),
        })
      );
    }
  }

  function toggleVariety(variety, lotCode) {
    const key = String(variety.id);
    if (state.basket.has(key)) {
      state.basket.delete(key);
    } else {
      if (packetsInBasket() >= config.maxPackets && !config.staff) {
        flashBasket(`That's ${config.maxPackets} packets, the limit for one visit.`);
        return;
      }
      state.basket.set(key, { variety, lot: lotCode || "", packets: 1 });
    }
    renderGrid();
    renderBasket();
  }

  let basketTimer = null;
  function flashBasket(message) {
    const count = $("[data-basket-count]");
    count.textContent = message;
    clearTimeout(basketTimer);
    basketTimer = setTimeout(renderBasket, 2500);
  }

  function renderBasket() {
    const total = packetsInBasket();
    const bar = $("[data-basket]");
    bar.hidden = state.mode !== "borrow" || total === 0;
    $("[data-basket-count]").textContent = `${plural(total, "packet", "packets")} of ${config.maxPackets}`;
  }

  function startBorrowFromBrowse() {
    state.mode = "borrow";
    show("identify");
  }

  function enterPicker() {
    state.mode = "borrow";
    $("[data-greeting]").textContent = state.name ? `Hi ${state.name}! Choose your seeds` : "Choose your seeds";
    $("[data-mode-note]").textContent = `Tap up to ${config.maxPackets} varieties. Tap again to put one back.`;
    $("[data-form='scan-packet']").hidden = false;
    renderChips();
    renderGrid();
    renderBasket();
    show("pick");
  }

  function enterBrowse() {
    state.mode = "browse";
    $("[data-greeting]").textContent = "What's on the shelf";
    $("[data-mode-note]").textContent = "Tap any seed to start borrowing.";
    $("[data-form='scan-packet']").hidden = true;
    renderChips();
    renderGrid();
    renderBasket();
    show("pick");
  }

  function renderReview() {
    const list = $("[data-review-list]");
    list.replaceChildren();
    for (const [key, item] of state.basket) {
      list.append(
        el(
          "li",
          {},
          el("span", { class: "k-emoji", "aria-hidden": "true" }, item.variety.emoji || "🌱"),
          el(
            "div",
            { class: "grow" },
            el("b", {}, item.variety.name),
            el("span", { class: "k-sub" }, `${item.variety.crop} · ${item.variety.difficultyLabel} to save`)
          ),
          el(
            "button",
            {
              class: "k-btn k-btn-small k-remove",
              type: "button",
              onclick: () => {
                state.basket.delete(key);
                renderBasket();
                if (state.basket.size) renderReview();
                else enterPicker();
              },
            },
            icon("x"),
            "Remove"
          )
        )
      );
    }
    $("[data-checkout-label]").textContent = `Check out ${plural(packetsInBasket(), "packet", "packets")}`;
    $("[data-return-by]").textContent = config.returnBy;
    setError("checkout", "");
  }

  async function checkout(button) {
    const code = randomCode(6);
    const body = {
      clientRef: uuid(),
      code: `${code.slice(0, 3)}-${code.slice(3)}`,
      card: state.card,
      neighborhood: state.neighborhood,
      items: Array.from(state.basket.values(), (item) =>
        item.lot ? { lot: item.lot, packets: item.packets } : { variety: item.variety.id, packets: item.packets }
      ),
    };
    button.disabled = true;
    try {
      const data = await api(config.urls.checkout, body);
      showReceipt(data, false);
    } catch (error) {
      if (isOffline(error)) {
        enqueue(config.urls.checkout, body);
        showReceipt(
          {
            code: body.code,
            name: state.name,
            due: config.returnBy,
            items: Array.from(state.basket.values(), (item) => ({
              variety: item.variety.name,
              crop: item.variety.crop,
              emoji: item.variety.emoji,
              packets: item.packets,
              difficulty: item.variety.difficultyLabel,
            })),
          },
          true
        );
      } else {
        setError("checkout", error.message);
      }
    } finally {
      button.disabled = false;
    }
  }

  function showReceipt(data, offline) {
    $("[data-receipt-title]").textContent = data.name ? `You're all set, ${data.name}!` : "You're all set!";
    $("[data-receipt-code]").textContent = data.code;
    $("[data-receipt-offline]").hidden = !offline;
    $("[data-receipt-due]").textContent = data.due || config.returnBy;
    const list = $("[data-receipt-list]");
    list.replaceChildren();
    for (const item of data.items || []) {
      const tip = item.isolation
        ? `${item.difficulty} to save · ${item.pollination.toLowerCase()}, keep ${item.isolation} from other varieties`
        : `${item.difficulty} to save`;
      list.append(
        el(
          "li",
          {},
          el("span", { class: "k-emoji", "aria-hidden": "true" }, item.emoji || "🌱"),
          el("div", { class: "grow" }, el("b", {}, `${item.variety}${item.packets > 1 ? ` × ${item.packets}` : ""}`), el("span", { class: "k-sub" }, tip))
        )
      );
    }
    state.basket.clear();
    renderBasket();
    show("receipt");
    startCountdown("receipt");
    loadCatalog();
  }

  // ---------------------------------------------------------------- returns

  function normalizeReceipt(text) {
    const cleaned = (text || "").toUpperCase().replace(/[^0-9A-Z]/g, "");
    if (cleaned.length === 6 && [...cleaned].every((ch) => ALPHABET.includes(ch))) {
      return `${cleaned.slice(0, 3)}-${cleaned.slice(3)}`;
    }
    return null;
  }

  function renderLoans(loans) {
    const holder = $("[data-loan-list]");
    holder.replaceChildren();
    for (const loan of loans) {
      holder.append(
        el(
          "button",
          { class: "k-choice", type: "button", onclick: () => beginReturn(loan.variety, loan.id) },
          el("span", { class: "k-emoji", "aria-hidden": "true" }, loan.emoji || "🌱"),
          el("span", {}, loan.name, el("small", {}, `${loan.crop} · borrowed ${loan.borrowed}`))
        )
      );
    }
  }

  function renderReturnGrid(query = "") {
    const grid = $("[data-return-grid]");
    grid.replaceChildren();
    const q = query.trim().toLowerCase();
    const varieties = state.catalog.varieties.filter(
      (variety) => !q || variety.name.toLowerCase().includes(q) || variety.crop.toLowerCase().includes(q)
    );
    if (!varieties.length) {
      grid.append(el("p", { class: "k-empty" }, "No match. Try another word, or ask a volunteer."));
      return;
    }
    for (const variety of varieties) {
      grid.append(varietyCard(variety, { selectable: false, onSelect: () => beginReturn(variety.id, null) }));
    }
  }

  async function beginReturn(varietyId, loanId) {
    let data;
    try {
      data = await api(config.urls.questions.replace("{id}", String(varietyId)));
    } catch (error) {
      setError("r-identify", isOffline(error)
        ? "The kiosk is offline. Please leave your seed with a note at the desk."
        : error.message);
      show("r-identify");
      return;
    }
    const steps = [
      {
        key: "outcome",
        prompt: `What are you bringing back from ${data.variety.name}?`,
        kind: "choice",
        choices: data.outcomes,
        help: "",
      },
      ...data.questions.map((question) => ({ ...question, isQuestion: true })),
      {
        key: "amount",
        prompt: "About how much seed?",
        kind: "choice",
        choices: data.amounts,
        seedOnly: true,
        help: "A volunteer will weigh and pack it.",
      },
    ];
    state.ret = {
      variety: data.variety,
      loan: loanId,
      harvestYear: data.harvestYear,
      steps,
      answers: {},
      history: [],
      index: -1,
      rating: null,
    };
    nextStep();
  }

  function stepApplies(step) {
    const answers = state.ret.answers;
    if ((step.isQuestion || step.seedOnly) && answers.outcome !== "seed") return false;
    if (step.show_if && answers[step.show_if.key] !== step.show_if.value) return false;
    return true;
  }

  function nextStep() {
    const ret = state.ret;
    for (let i = ret.index + 1; i < ret.steps.length; i += 1) {
      if (stepApplies(ret.steps[i])) {
        if (ret.index >= 0) ret.history.push(ret.index);
        ret.index = i;
        renderStep();
        return;
      }
    }
    if (ret.index >= 0) ret.history.push(ret.index);
    ret.index = ret.steps.length;
    renderNotes();
  }

  function previousStep() {
    const ret = state.ret;
    if (!ret || !ret.history.length) {
      show("r-identify");
      return;
    }
    ret.index = ret.history.pop();
    renderStep();
  }

  function renderStep() {
    const ret = state.ret;
    const step = ret.steps[ret.index];
    const applicable = ret.steps.filter(stepApplies);
    const position = applicable.indexOf(step) + 1;
    $("[data-step-progress]").textContent = `${ret.variety.emoji || ""} ${ret.variety.name} · step ${position} of ${applicable.length + 1}`;
    $("[data-step-prompt]").textContent = step.prompt;
    $("[data-step-help]").textContent = step.help || "";
    const choices = $("[data-step-choices]");
    choices.replaceChildren();
    const numberForm = $("[data-form='r-number']");
    if (step.kind === "number") {
      choices.hidden = true;
      numberForm.hidden = false;
      const input = numberForm.elements.value;
      input.value = ret.answers[step.key] || "";
      input.min = step.min_value || 1;
      input.max = step.max_value || 10000;
    } else {
      choices.hidden = false;
      numberForm.hidden = true;
      for (const choice of step.choices) {
        choices.append(
          el(
            "button",
            {
              class: "k-choice",
              type: "button",
              "aria-pressed": ret.answers[step.key] === choice.value ? "true" : "false",
              onclick: () => {
                ret.answers[step.key] = choice.value;
                nextStep();
              },
            },
            choice.label
          )
        );
      }
    }
    show("r-step");
  }

  function renderNotes() {
    const ret = state.ret;
    for (const star of $$("[data-star]")) {
      const value = Number(star.dataset.star);
      star.classList.toggle("on", ret.rating !== null && value <= ret.rating);
      star.setAttribute("aria-checked", ret.rating === value ? "true" : "false");
    }
    setError("return", "");
    show("r-notes");
  }

  async function submitReturn(form) {
    const ret = state.ret;
    const answers = {};
    for (const step of ret.steps) {
      if (step.isQuestion && stepApplies(step) && step.key in ret.answers) answers[step.key] = ret.answers[step.key];
    }
    const body = {
      clientRef: uuid(),
      code: `R-${randomCode(5)}`,
      variety: ret.variety.id,
      loan: ret.loan,
      card: state.card,
      outcome: ret.answers.outcome,
      answers,
      amount: ret.answers.amount || "",
      rating: ret.rating,
      notes: form.elements.notes.value,
      grownIn: form.elements.grownIn.value,
      harvestYear: ret.harvestYear,
    };
    const button = form.querySelector("[type=submit]");
    button.disabled = true;
    try {
      const data = await api(config.urls.return, body);
      showReturnDone(data, false);
    } catch (error) {
      if (isOffline(error)) {
        enqueue(config.urls.return, body);
        showReturnDone({ code: body.code, seed: body.outcome === "seed", grade: "" }, true);
      } else {
        setError("return", error.message);
      }
    } finally {
      button.disabled = false;
    }
  }

  const GRADE_MESSAGES = {
    A: "From your answers this sounds like library-grade seed. Wonderful!",
    B: "From your answers this sounds like good seed. A volunteer will test how well it sprouts.",
    C: "Thank you! We'll label it “may be crossed” so the next grower knows to expect surprises.",
    R: "Seed has to be completely dry before we can store it. Please spread it out for another week or two, then bring it back.",
  };

  function showReturnDone(data, offline) {
    $("[data-envelope]").hidden = !data.seed || data.grade === "R";
    $("[data-return-code]").textContent = data.code;
    let message = data.seed ? GRADE_MESSAGES[data.grade] || "A volunteer will take it in soon." : "Thanks for telling us how it grew. It helps the next gardener choose.";
    if (offline) message += " (Saved on this kiosk; it will sync when the network is back.)";
    $("[data-return-message]").textContent = message;
    show("r-done");
    startCountdown("r-done");
  }

  // ---------------------------------------------------------------- camera scanning

  let cameraStream = null;
  let cameraTimer = null;

  async function openCamera(onCode) {
    if (!("BarcodeDetector" in window) || !navigator.mediaDevices) return;
    const overlay = $("[data-camera]");
    const video = $("[data-video]");
    try {
      const supported = await window.BarcodeDetector.getSupportedFormats();
      const wanted = ["qr_code", "code_128", "code_39", "codabar", "ean_13", "itf"].filter((f) => supported.includes(f));
      const detector = new window.BarcodeDetector({ formats: wanted.length ? wanted : supported });
      cameraStream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" } });
      video.srcObject = cameraStream;
      await video.play();
      overlay.hidden = false;
      const scan = async () => {
        if (!cameraStream) return;
        try {
          const codes = await detector.detect(video);
          if (codes.length) {
            const value = codes[0].rawValue;
            closeCamera();
            onCode(value);
            return;
          }
        } catch (error) {
          /* keep scanning */
        }
        cameraTimer = setTimeout(scan, 250);
      };
      scan();
    } catch (error) {
      closeCamera();
    }
  }

  function closeCamera() {
    clearTimeout(cameraTimer);
    if (cameraStream) cameraStream.getTracks().forEach((track) => track.stop());
    cameraStream = null;
    $("[data-camera]").hidden = true;
  }

  // ---------------------------------------------------------------- idle & countdowns

  let idleTimer = null;
  let idleCountdown = null;

  function resetIdle() {
    clearTimeout(idleTimer);
    clearInterval(idleCountdown);
    $("[data-idle]").hidden = true;
    if (state.screen === "home") return;
    idleTimer = setTimeout(warnIdle, config.idleSeconds * 1000);
  }

  function warnIdle() {
    let remaining = IDLE_WARNING_SECONDS;
    const overlay = $("[data-idle]");
    overlay.hidden = false;
    $("[data-idle-count]").textContent = remaining;
    idleCountdown = setInterval(() => {
      remaining -= 1;
      $("[data-idle-count]").textContent = remaining;
      if (remaining <= 0) {
        clearInterval(idleCountdown);
        overlay.hidden = true;
        startOver();
      }
    }, 1000);
  }

  let countdownTimer = null;
  function startCountdown(screen) {
    stopCountdown();
    let remaining = RECEIPT_SECONDS;
    const label = $(`[data-screen="${screen}"] [data-countdown]`);
    const tick = () => {
      label.textContent = `(${remaining})`;
      remaining -= 1;
      if (remaining < 0) startOver();
    };
    tick();
    countdownTimer = setInterval(tick, 1000);
  }

  function stopCountdown() {
    clearInterval(countdownTimer);
    for (const label of $$("[data-countdown]")) label.textContent = "";
  }

  // ---------------------------------------------------------------- wiring

  const actions = {
    home: startOver,
    borrow: () => {
      state.mode = "borrow";
      show("identify");
    },
    browse: enterBrowse,
    return: () => {
      state.ret = null;
      show("r-identify");
    },
    anonymous: () => show("anonymous"),
    review: () => {
      renderReview();
      show("review");
    },
    "back-to-pick": enterPicker,
    checkout: (button) => checkout(button),
    "r-choose-variety": () => {
      renderReturnGrid();
      show("r-variety");
    },
    "r-back": () => {
      if (state.screen === "r-notes") {
        state.ret.index = state.ret.history.pop();
        renderStep();
      } else {
        previousStep();
      }
    },
    "still-here": resetIdle,
    "scan-card": () =>
      openCamera((value) => {
        const input = $("[data-form='identify'] input[name=card]");
        input.value = value;
        $("[data-form='identify']").requestSubmit();
      }),
    "scan-packet": () => openCamera((value) => addScannedPacket(value)),
    "close-camera": closeCamera,
  };

  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-action]");
    if (!button) return;
    const action = actions[button.dataset.action];
    if (action) {
      event.preventDefault();
      action(button);
    }
  });

  function addScannedPacket(text) {
    const code = lotCodeFrom(text);
    if (!code) return;
    const variety = findByLot(code);
    if (!variety) {
      flashBasket(`Packet ${code} isn't on the shelf list. Please ask a volunteer.`);
      $("[data-basket]").hidden = false;
      return;
    }
    if (!state.basket.has(String(variety.id))) toggleVariety(variety, code);
  }

  $("[data-form='identify']").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const card = form.elements.card.value.trim();
    if (!card) {
      setError("identify", "Please type or scan your library card number.");
      return;
    }
    const button = form.querySelector("[type=submit]");
    button.disabled = true;
    setError("identify", "");
    try {
      const data = await api(config.urls.identify, { card });
      state.card = card;
      state.name = data.name || "";
      enterPicker();
    } catch (error) {
      if (isOffline(error)) {
        state.card = card;
        enterPicker();
      } else {
        setError("identify", error.message);
      }
    } finally {
      button.disabled = false;
    }
  });

  $("[data-form='anonymous']").addEventListener("submit", (event) => {
    event.preventDefault();
    state.card = "";
    state.name = "";
    state.neighborhood = event.currentTarget.elements.neighborhood.value.trim();
    enterPicker();
  });

  $("[data-form='scan-packet']").addEventListener("submit", (event) => {
    event.preventDefault();
    const input = event.currentTarget.elements.code;
    addScannedPacket(input.value);
    input.value = "";
  });

  $("[data-form='r-identify']").addEventListener("submit", async (event) => {
    event.preventDefault();
    const value = event.currentTarget.elements.lookup.value.trim();
    if (!value) {
      setError("r-identify", "Type your receipt code or card number.");
      return;
    }
    const receipt = normalizeReceipt(value);
    const body = receipt ? { code: receipt } : { card: value };
    if (!receipt) state.card = value;
    setError("r-identify", "");
    try {
      const data = await api(config.urls.loans, body);
      if (data.loans.length) {
        renderLoans(data.loans);
        show("r-loans");
      } else {
        setError("r-identify", "We couldn't find open loans for that. Tap below to pick the seed instead.");
      }
    } catch (error) {
      renderReturnGrid();
      show("r-variety");
    }
  });

  $("[data-form='r-search']").addEventListener("submit", (event) => event.preventDefault());
  $("[data-form='r-search'] input").addEventListener("input", (event) => renderReturnGrid(event.target.value));

  $("[data-form='r-number']").addEventListener("submit", (event) => {
    event.preventDefault();
    const step = state.ret.steps[state.ret.index];
    const value = parseInt(event.currentTarget.elements.value.value, 10);
    if (!Number.isFinite(value) || value < (step.min_value || 1)) return;
    state.ret.answers[step.key] = value;
    nextStep();
  });

  for (const star of $$("[data-star]")) {
    star.addEventListener("click", () => {
      state.ret.rating = Number(star.dataset.star);
      renderNotes();
    });
  }

  $("[data-form='r-notes']").addEventListener("submit", (event) => {
    event.preventDefault();
    submitReturn(event.currentTarget);
  });

  for (const type of ["pointerdown", "keydown", "input"]) {
    document.addEventListener(type, () => {
      if ($("[data-idle]").hidden) resetIdle();
    }, { passive: true });
  }

  window.addEventListener("online", () => {
    renderOnline();
    sync();
    loadCatalog();
  });
  window.addEventListener("offline", renderOnline);

  // ---------------------------------------------------------------- start

  for (const node of $$("[data-max]")) node.textContent = config.maxPackets;
  if (!config.allowAnonymous) for (const node of $$("[data-anon-only]")) node.hidden = true;
  if ("BarcodeDetector" in window) for (const node of $$("[data-needs-camera]")) node.hidden = false;
  renderOnline();
  renderOutbox();
  loadCatalog();
  sync();
  setInterval(sync, 30000);
  setInterval(() => {
    if (state.screen === "home") loadCatalog();
  }, 5 * 60 * 1000);

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register(config.urls.sw, { scope: config.urls.home }).catch(() => {});
  }
  show("home");
})();
