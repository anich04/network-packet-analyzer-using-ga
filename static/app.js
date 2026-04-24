const elements = {
  apiBaseInput: document.querySelector("#apiBaseInput"),
  startForm: document.querySelector("#startForm"),
  modeSelect: document.querySelector("#modeSelect"),
  pcapField: document.querySelector("#pcapField"),
  interfaceField: document.querySelector("#interfaceField"),
  pcapPathInput: document.querySelector("#pcapPathInput"),
  interfaceInput: document.querySelector("#interfaceInput"),
  packetLimitInput: document.querySelector("#packetLimitInput"),
  timeoutInput: document.querySelector("#timeoutInput"),
  generationsInput: document.querySelector("#generationsInput"),
  populationInput: document.querySelector("#populationInput"),
  eliteInput: document.querySelector("#eliteInput"),
  mutationInput: document.querySelector("#mutationInput"),
  startButton: document.querySelector("#startButton"),
  statusDot: document.querySelector("#statusDot"),
  statusText: document.querySelector("#statusText"),
  metricFitness: document.querySelector("#metricFitness"),
  metricPackets: document.querySelector("#metricPackets"),
  metricFlows: document.querySelector("#metricFlows"),
  metricProtocols: document.querySelector("#metricProtocols"),
  metricEntropy: document.querySelector("#metricEntropy"),
  metricBytes: document.querySelector("#metricBytes"),
  strategyHeadline: document.querySelector("#strategyHeadline"),
  strategyProtocol: document.querySelector("#strategyProtocol"),
  strategyPorts: document.querySelector("#strategyPorts"),
  strategySampling: document.querySelector("#strategySampling"),
  strategySource: document.querySelector("#strategySource"),
  chart: document.querySelector("#fitnessChart"),
  chartTooltip: document.querySelector("#chartTooltip"),
  chartContainer: document.querySelector("#chartContainer"),
  chartLegend: document.querySelector("#chartLegend"),
  historySummary: document.querySelector("#historySummary"),
  historyTableBody: document.querySelector("#historyTableBody"),
  messageBanner: document.querySelector("#messageBanner"),
};

const state = {
  pollHandle: null,
  results: null,
  fitness: null,
};

function getApiBase() {
  const configured = elements.apiBaseInput.value.trim();
  if (configured) {
    return configured.replace(/\/+$/, "");
  }
  return window.location.origin;
}

function buildUrl(path) {
  return `${getApiBase()}${path}`;
}

function getLastItem(items) {
  return items && items.length ? items[items.length - 1] : null;
}

async function request(path, options = {}) {
  const response = await fetch(buildUrl(path), {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });
  const contentType = response.headers.get("Content-Type") || "";
  const rawBody = await response.text();
  let payload = {};

  if (rawBody) {
    if (contentType.includes("application/json")) {
      try {
        payload = JSON.parse(rawBody);
      } catch {
        payload = { error: "Received invalid JSON from the backend." };
      }
    } else {
      try {
        payload = JSON.parse(rawBody);
      } catch {
        payload = { error: rawBody };
      }
    }
  }

  if (!response.ok) {
    throw new Error(
      payload.error || rawBody || `Request failed: ${response.status}`
    );
  }
  return payload;
}

function setMessage(message = "", tone = "info") {
  if (!message) {
    elements.messageBanner.className = "message-banner hidden";
    elements.messageBanner.textContent = "";
    return;
  }
  elements.messageBanner.className = `message-banner glass ${tone}`;
  elements.messageBanner.textContent = message;
}

function formatNumber(value, maximumFractionDigits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "-";
  }
  return new Intl.NumberFormat(undefined, { maximumFractionDigits }).format(Number(value));
}

function updateModeFields() {
  const live = elements.modeSelect.value === "live";
  elements.pcapField.classList.toggle("hidden", live);
  elements.interfaceField.classList.toggle("hidden", !live);
}

function setStatus(status) {
  const normalized = status || "idle";
  elements.statusDot.className = `status-dot ${normalized}`;
  elements.statusText.textContent = normalized.charAt(0).toUpperCase() + normalized.slice(1);
  elements.startButton.disabled = normalized === "running";
}

function renderMetrics(results) {
  const metrics = results?.best_metrics || {};
  elements.metricFitness.textContent = formatNumber(results?.best_fitness, 4);
  elements.metricPackets.textContent = formatNumber(metrics.packet_count, 0);
  elements.metricFlows.textContent = formatNumber(metrics.flow_count, 0);
  elements.metricProtocols.textContent = formatNumber(metrics.protocol_diversity, 2);
  elements.metricEntropy.textContent = formatNumber(metrics.port_entropy, 3);
  elements.metricBytes.textContent = formatNumber(metrics.total_bytes, 0);
}

function renderStrategy(results) {
  const strategy = results?.best_strategy;
  const source = results?.source?.source_label;
  if (!strategy) {
    elements.strategyHeadline.textContent = "No completed strategy yet";
    elements.strategyProtocol.textContent = "-";
    elements.strategyPorts.textContent = "-";
    elements.strategySampling.textContent = "-";
    elements.strategySource.textContent = source || "-";
    return;
  }

  elements.strategyHeadline.textContent =
    `${strategy.protocol} capture across ${strategy.port_min}-${strategy.port_max}`;
  elements.strategyProtocol.textContent = strategy.protocol;
  elements.strategyPorts.textContent = `${strategy.port_min} - ${strategy.port_max}`;
  elements.strategySampling.textContent = `${formatNumber(strategy.sampling_rate * 100, 1)}%`;
  elements.strategySource.textContent = source || "-";
}

function linePath(points) {
  return points
    .map((point, index) => `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`)
    .join(" ");
}

function areaPath(points, baselineY) {
  if (!points.length) {
    return "";
  }
  const lastPoint = getLastItem(points);
  return `${linePath(points)} L ${lastPoint.x} ${baselineY} L ${points[0].x} ${baselineY} Z`;
}

function renderChart(history) {
  const svg = elements.chart;
  const tooltip = elements.chartTooltip;
  svg.innerHTML = "";
  tooltip.classList.add("hidden");

  if (!history?.length) {
    elements.chartLegend.textContent = "Waiting for data";
    return;
  }

  const width = 760;
  const height = 280;
  const padding = { top: 18, right: 18, bottom: 34, left: 42 };
  const values = history.map((item) => item.best_fitness);
  const maxValue = Math.max(...values);
  const minValue = Math.min(...values);
  const spread = Math.max(maxValue - minValue, 0.0001);

  const xStep = history.length > 1 ? (width - padding.left - padding.right) / (history.length - 1) : 0;
  const points = history.map((item, index) => {
    const x = padding.left + xStep * index;
    const ratio = (item.best_fitness - minValue) / spread;
    const y = height - padding.bottom - ratio * (height - padding.top - padding.bottom);
    return { ...item, x, y };
  });

  const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
  defs.innerHTML = `
    <linearGradient id="fitnessStroke" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#58d9ff"></stop>
      <stop offset="100%" stop-color="#4cffc6"></stop>
    </linearGradient>
    <linearGradient id="fitnessFill" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="rgba(88,217,255,0.38)"></stop>
      <stop offset="100%" stop-color="rgba(88,217,255,0.02)"></stop>
    </linearGradient>
  `;
  svg.appendChild(defs);

  const grid = document.createElementNS("http://www.w3.org/2000/svg", "g");
  grid.setAttribute("opacity", "0.25");
  for (let index = 0; index < 4; index += 1) {
    const y = padding.top + ((height - padding.top - padding.bottom) / 3) * index;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", String(padding.left));
    line.setAttribute("x2", String(width - padding.right));
    line.setAttribute("y1", String(y));
    line.setAttribute("y2", String(y));
    line.setAttribute("stroke", "#6fbbe0");
    line.setAttribute("stroke-dasharray", "4 8");
    grid.appendChild(line);
  }
  svg.appendChild(grid);

  const baselineY = height - padding.bottom;
  const area = document.createElementNS("http://www.w3.org/2000/svg", "path");
  area.setAttribute("d", areaPath(points, baselineY));
  area.setAttribute("fill", "url(#fitnessFill)");
  svg.appendChild(area);

  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", linePath(points));
  path.setAttribute("fill", "none");
  path.setAttribute("stroke", "url(#fitnessStroke)");
  path.setAttribute("stroke-width", "3");
  path.setAttribute("stroke-linecap", "round");
  svg.appendChild(path);

  const axisLabel = document.createElementNS("http://www.w3.org/2000/svg", "text");
  axisLabel.setAttribute("x", String(padding.left));
  axisLabel.setAttribute("y", String(height - 10));
  axisLabel.setAttribute("fill", "#9cb1bf");
  axisLabel.setAttribute("font-size", "12");
  axisLabel.textContent = `Gen 0 to Gen ${getLastItem(history).generation}`;
  svg.appendChild(axisLabel);

  points.forEach((point) => {
    const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    circle.setAttribute("cx", String(point.x));
    circle.setAttribute("cy", String(point.y));
    circle.setAttribute("r", "5");
    circle.setAttribute("fill", "#58d9ff");
    circle.setAttribute("stroke", "#031119");
    circle.setAttribute("stroke-width", "2");
    circle.style.cursor = "pointer";
    circle.addEventListener("mouseenter", () => {
      tooltip.classList.remove("hidden");
      tooltip.style.left = `${(point.x / width) * elements.chartContainer.clientWidth}px`;
      tooltip.style.top = `${(point.y / height) * elements.chartContainer.clientHeight}px`;
      tooltip.innerHTML =
        `Gen ${point.generation}<br/>Best: ${formatNumber(point.best_fitness, 4)}<br/>Avg: ${formatNumber(point.average_fitness, 4)}`;
    });
    circle.addEventListener("mouseleave", () => {
      tooltip.classList.add("hidden");
    });
    svg.appendChild(circle);
  });

  elements.chartLegend.textContent =
    `Peak fitness ${formatNumber(maxValue, 4)} | Improvement ${formatNumber(maxValue - minValue, 4)}`;
}

function renderHistory(history) {
  if (!history?.length) {
    elements.historySummary.textContent = "No generations yet";
    elements.historyTableBody.innerHTML = `
      <tr class="empty-row">
        <td colspan="6">Start an optimization run to populate the evolutionary timeline.</td>
      </tr>
    `;
    return;
  }

  elements.historySummary.textContent = `${history.length} generations recorded`;
  elements.historyTableBody.innerHTML = history
    .slice()
    .reverse()
    .map(
      (item) => `
        <tr>
          <td>${item.generation}</td>
          <td>${formatNumber(item.best_fitness, 4)}</td>
          <td>${formatNumber(item.average_fitness, 4)}</td>
          <td>${item.best_strategy.protocol}</td>
          <td>${item.best_strategy.port_min}-${item.best_strategy.port_max}</td>
          <td>${formatNumber(item.best_strategy.sampling_rate * 100, 1)}%</td>
        </tr>
      `
    )
    .join("");
}

function renderResults(results) {
  state.results = results;
  setStatus(results.status);
  renderMetrics(results);
  renderStrategy(results);

  if (results.status === "failed") {
    setMessage(results.error || "Optimization failed.", "error");
  } else if (results.status === "completed") {
    setMessage("Optimization completed successfully. Review the best chromosome and fitness trajectory.", "info");
  } else if (results.status === "running") {
    setMessage("Optimization is running. Fitness data will update as generations complete.", "info");
  } else {
    setMessage("");
  }
}

function renderFitness(fitness) {
  state.fitness = fitness;
  renderChart(fitness.history);
  renderHistory(fitness.history);
}

async function refresh() {
  try {
    const [results, fitness] = await Promise.all([request("/results"), request("/fitness")]);
    renderResults(results);
    renderFitness(fitness);

    if (results.status !== "running" && state.pollHandle) {
      clearInterval(state.pollHandle);
      state.pollHandle = null;
    }
  } catch (error) {
    setMessage(error.message, "error");
    setStatus("failed");
    if (state.pollHandle) {
      clearInterval(state.pollHandle);
      state.pollHandle = null;
    }
  }
}

function startPolling() {
  if (state.pollHandle) {
    clearInterval(state.pollHandle);
  }
  state.pollHandle = window.setInterval(refresh, 1800);
}

async function handleStart(event) {
  event?.preventDefault?.();
  const payload = {
    mode: elements.modeSelect.value,
    packet_limit: Number(elements.packetLimitInput.value),
    timeout: Number(elements.timeoutInput.value),
    generations: Number(elements.generationsInput.value),
    population_size: Number(elements.populationInput.value),
    elite_count: Number(elements.eliteInput.value),
    mutation_rate: Number(elements.mutationInput.value),
  };

  if (payload.mode === "offline" && elements.pcapPathInput.value.trim()) {
    payload.pcap_path = elements.pcapPathInput.value.trim();
  }
  if (payload.mode === "live" && elements.interfaceInput.value.trim()) {
    payload.interface = elements.interfaceInput.value.trim();
  }

  setMessage("Launching optimization run...", "info");
  setStatus("running");

  try {
    await request("/start", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    await refresh();
    startPolling();
  } catch (error) {
    setMessage(error.message, "error");
    setStatus("failed");
  }
}

function hydrateApiBase() {
  const stored = window.localStorage.getItem("ga-capture-api-base");
  if (stored) {
    elements.apiBaseInput.value = stored;
  }
  elements.apiBaseInput.addEventListener("change", () => {
    window.localStorage.setItem("ga-capture-api-base", elements.apiBaseInput.value.trim());
    refresh();
  });
}

function initialize() {
  hydrateApiBase();
  updateModeFields();
  elements.modeSelect.addEventListener("change", updateModeFields);
  elements.startForm.addEventListener("submit", handleStart);
  elements.startButton.addEventListener("click", handleStart);
  refresh();
}

initialize();
